"""Streamlit interface for persisted research runs."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import streamlit as st

from execution import Store, execute
from runner import invoke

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
    left, right = st.columns([1.4, 1], gap='large')
    with left:
        st.subheader('Execution graph')
        st.caption('Select a stage to inspect its recorded input, output, and events.')
        for index, node in enumerate(nodes):
            if index:
                st.caption('│')
            duration = f" · {node['duration_ms'] / 1000:.1f}s" if node['duration_ms'] is not None else ''
            label = f"{node['name']}  ·  {node['status'].upper()}{duration}"
            if st.button(label, key=f"node_{run_id}_{node['stage']}", use_container_width=True):
                st.session_state.selected_node = node['stage']
            st.caption(node['description'])
        st.caption('The current workflow is sequential. The writer also consumes the search output directly.')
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
    writer = next((node for node in nodes if node['stage'] == 'writer' and node['output']), None)
    if writer:
        st.divider()
        st.subheader('Research report')
        st.markdown(writer['output'])
        st.download_button('Download Markdown', writer['output'], file_name='research-report.md', mime='text/markdown', key='report_' + run_id)
    st.download_button('Download execution trace', json.dumps(record, indent=2), file_name=f'research-{run_id}.json', mime='application/json', key='trace_' + run_id)

if st.session_state.selected_run:
    workspace(st.session_state.selected_run)
else:
    st.info('Start a research run or select one from the history.')
