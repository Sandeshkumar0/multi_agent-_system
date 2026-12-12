"""Streamlit interface for persisted research runs."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

from execution import Store, execute
from runner import invoke
from sources import collect_sources
from exports import pdf_report
from citations import link_recorded_citations

graph_component = components.declare_component('research_graph', path=str(Path(__file__).parent / 'graph_component'))

st.set_page_config(page_title='ResearchMind', page_icon='R', layout='wide', initial_sidebar_state='expanded')

st.markdown('''<style>
.block-container {padding: 1.3rem 2rem 3rem; max-width: 1600px;}
h1 {font-size: 1.6rem !important;} h2 {font-size: 1.15rem !important;}
[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.25);}
[data-testid="stButton"] button {border-radius: 7px;}
[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,.25); border-radius: 7px; padding: 10px;}
</style>''', unsafe_allow_html=True)

@st.cache_resource
def resources():
    return Store(), ThreadPoolExecutor(max_workers=2, thread_name_prefix='research')

store, executor = resources()
if 'selected_run' not in st.session_state:
    st.session_state.selected_run = None
if 'selected_node' not in st.session_state:
    st.session_state.selected_node = 'search'
requested_run = st.query_params.get('run')
requested_source = st.query_params.get('source')
link_request = (requested_run, requested_source)
if requested_run and link_request != st.session_state.get('last_citation_link'):
    try:
        store.get(requested_run)
    except KeyError:
        pass
    else:
        st.session_state.selected_run = requested_run
        st.session_state.last_citation_link = link_request

@st.fragment(run_every='3s')
def history_panel():
    search = st.text_input('Search research history', label_visibility='collapsed', placeholder='Search history')
    history = store.list_runs(search)
    for run in history:
        label = f"{run['status'].upper()}  ·  {run['query'][:55]}"
        if st.button(label, key='run_' + run['id'], use_container_width=True):
            st.session_state.selected_run = run['id']
            st.rerun()
    if not history:
        st.caption('No matching research sessions.')

with st.sidebar:
    st.subheader('ResearchMind')
    if st.button('＋  New research', use_container_width=True):
        st.session_state.selected_run = None
        st.rerun()
    st.caption('RESEARCH HISTORY')
    history_panel()
    with st.expander('Settings'):
        st.caption('Use Streamlit’s menu → Settings to change the light or dark theme.')
        st.caption('History is stored on this server. Streamlit Community Cloud may erase local history when it restarts.')

st.title('Research workspace')
st.caption('Search, inspect, and trace a research run.')
with st.form('new_research', clear_on_submit=False):
    topic = st.text_input('Research query', placeholder='What would you like to investigate?', max_chars=2000)
    submit = st.form_submit_button('Start research', type='primary')
if submit:
    try:
        run_id = store.create(topic)
    except ValueError as error:
        st.error(str(error))
    else:
        st.session_state.selected_run = run_id
        st.session_state.selected_node = 'search'
        executor.submit(execute, store, run_id, invoke)
        st.rerun()

@st.fragment(run_every='3s')
def workspace(run_id):
    record = store.get(run_id)
    run, nodes = record['run'], record['nodes']
    completed = sum(node['status'] == 'completed' for node in nodes)
    current = next((node['name'] for node in nodes if node['status'] == 'running'), None)
    st.divider()
    st.subheader(run['query'])
    a, b, c = st.columns(3)
    a.metric('Status', run['status'].capitalize())
    b.metric('Completed stages', f'{completed} / {len(nodes)}')
    end = datetime.fromisoformat(run['completed_at']) if run['completed_at'] else datetime.now(timezone.utc)
    start = datetime.fromisoformat(run['started_at'])
    c.metric('Elapsed', f'{max(0, int((end - start).total_seconds()))}s')
    st.progress(completed / len(nodes), text=f"Current: {current or 'No stage running'}")
    inspector_width = st.slider('Inspector width (%)', 30, 60, 40, key='inspector_width_' + run_id)
    left, right = st.columns([100 - inspector_width, inspector_width], gap='large')
    with left:
        st.subheader('Execution graph')
        st.caption('Select a stage to inspect its recorded input, output, and events.')
        source_records = collect_sources(record)
        graph_nodes = [{key: node[key] for key in ('stage', 'name', 'description', 'dependencies', 'status', 'duration_ms', 'error')} | {'preview': (node['output'] or '')[:120], 'source_count': sum(node['stage'] in source['discovered_by'] or node['stage'] in source['extracted_by'] for source in source_records)} for node in nodes]
        selected = graph_component(nodes=graph_nodes, key='graph_' + run_id, default=None)
        selection_key = 'graph_selection_' + run_id
        if selected and selected != st.session_state.get(selection_key) and selected in {node['stage'] for node in nodes}:
            st.session_state.selected_node = selected
            st.session_state[selection_key] = selected
        with st.expander('Accessible stage list'):
            for node in nodes:
                if st.button(f"{node['name']} · {node['status'].upper()}", key=f"node_{run_id}_{node['stage']}", use_container_width=True):
                    st.session_state.selected_node = node['stage']
        st.caption('Graph connections are derived from the recorded stage dependencies.')
    with right:
        node = next((n for n in nodes if n['stage'] == st.session_state.selected_node), nodes[0])
        st.subheader(node['name'])
        overview, inputs, outputs, sources, logs, metadata = st.tabs(['Overview', 'Input', 'Output', 'Sources', 'Events', 'Metadata'])
        with overview:
            st.write(node['description'])
            st.write('Status:', node['status'])
            st.write('Depends on:', ', '.join(node['dependencies']) or 'None')
            if node['error']:
                st.error(node['error'])
            if node['output']:
                st.text(node['output'][:400])
        with inputs:
            st.json(node['input'] or {})
        with outputs:
            if node['output']:
                st.text(node['output'])
            else:
                st.caption('No output recorded.')
        with sources:
            observations = [event['payload'] for event in record['events'] if event['node_id'] == node['id'] and event['type'] == 'TOOL_COMPLETED']
            if not observations:
                st.caption('No source tool output was recorded for this stage.')
            for observation in observations:
                st.write(observation['tool'])
                st.json(observation['input'])
                st.text(observation['output'])
        with logs:
            relevant = [event for event in record['events'] if event['node_id'] == node['id']]
            st.json(relevant)
        with metadata:
            st.json({key: node[key] for key in ('id', 'stage', 'status', 'started_at', 'completed_at', 'duration_ms')})
    if run['status'] == 'running':
        if st.button('Stop execution', key='stop_' + run_id):
            store.request_cancel(run_id)
            st.rerun()
        st.caption('Stop takes effect after the current provider request returns.')
    elif run['status'] == 'cancelling':
        st.info('Stopping after the current stage returns.')
    all_sources = collect_sources(record)
    writer = next((node for node in nodes if node['stage'] == 'writer' and node['output']), None)
    if writer:
        st.divider()
        st.subheader('Research report')
        st.markdown(link_recorded_citations(writer['output'], run_id, all_sources))
        st.caption('Model-generated citations have not been independently verified against the recorded sources.')
        md_col, pdf_col = st.columns(2)
        md_col.download_button('Download Markdown', writer['output'], file_name='research-report.md', mime='text/markdown', key='report_' + run_id)
        pdf_col.download_button('Download PDF', pdf_report(run['query'], writer['output']), file_name='research-report.pdf', mime='application/pdf', key='pdf_' + run_id)
    if writer and all_sources:
        cited = [source for source in all_sources if source['url'] in writer['output']]
        st.caption(f'{len(cited)} recorded source URL(s) appear in the report. This checks URL presence, not whether claims are supported.')
    with st.expander(f'Sources ({len(all_sources)})', expanded=bool(requested_source and requested_run == run_id)):
        source_filter = st.text_input('Filter sources', key='source_filter_' + run_id)
        visible_sources = [source for source in all_sources if source_filter.lower() in (source['url'] + ' ' + source['title'] + ' ' + source['extracted_content']).lower()]
        for source in visible_sources:
            if requested_source == source['id'] and requested_run == run_id:
                st.info('Source selected from the report citation.')
            st.text(source['title'] or source['website'])
            st.link_button('Open original', source['url'])
            st.caption(f"{source['website']} · {source['extraction_status']} · ID {source['id']}")
            if source['query']:
                st.caption('Search query: ' + source['query'])
            if source['snippet']:
                st.write(source['snippet'])
            if source['extracted_content']:
                st.text_area('Extracted text', source['extracted_content'], height=160, key='source_' + source['id'], disabled=True)
            if source.get('extraction_error'):
                st.warning(source['extraction_error'])
            st.caption('Discovered by: ' + (', '.join(source['discovered_by']) or 'not recorded') + ' · Extracted by: ' + (', '.join(source['extracted_by']) or 'not recorded'))
            for stage in source['discovered_by'] + source['extracted_by']:
                if st.button('Inspect ' + stage + ' stage', key='source_node_' + source['id'] + stage):
                    st.session_state.selected_node = stage
                    st.rerun()
        if not visible_sources:
            st.caption('No recorded sources match this filter.')
    with st.expander('Run diagnostics'):
        usage_records = [event['payload']['usage'] for event in record['events'] if event['type'] == 'MODEL_USAGE' and 'usage' in event['payload']]
        if usage_records:
            st.caption('Reported model usage: ' + str(sum(item.get('total_tokens', 0) for item in usage_records)) + ' tokens across ' + str(len(usage_records)) + ' responses. Some providers may omit usage.')
        else:
            st.caption('Provider token usage was not reported for this run.')
        st.caption('Timings are measured locally. API costs are not estimated.')
        for item in nodes:
            if item['started_at']:
                duration = f"{item['duration_ms']} ms" if item['duration_ms'] is not None else 'in progress'
                st.write(f"{item['name']} · {item['status']} · {duration}")
        attempted = [source for source in all_sources if source['extraction_status'] in ('completed', 'failed')]
        if attempted:
            successful = sum(source['extraction_status'] == 'completed' for source in attempted)
            st.write(f'Observed extractions: {successful} successful / {len(attempted)} attempted')
        st.json(record)
    other_runs = [r for r in store.list_runs() if r['id'] != run_id]
    if other_runs:
        with st.expander('Compare research runs'):
            other_id = st.selectbox('Compare with', [r['id'] for r in other_runs], format_func=lambda key: next(r['query'][:70] + ' · ' + r['status'] for r in other_runs if r['id'] == key), key='compare_' + run_id)
            previous = store.get(other_id)
            c1, c2 = st.columns(2)
            for col, item in ((c1, record), (c2, previous)):
                col.write(item['run']['query'])
                col.caption(item['run']['status'] + ' · ' + item['run']['started_at'])
                for stage in item['nodes']:
                    col.write(stage['name'] + ': ' + stage['status'])
    st.download_button('Download execution trace', json.dumps(record, indent=2), file_name=f'research-{run_id}.json', mime='application/json', key='trace_' + run_id)

if st.session_state.selected_run:
    workspace(st.session_state.selected_run)
else:
    st.info('Start a research run or select one from the history.')
