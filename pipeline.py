"""CLI for the same persisted workflow used by the Streamlit workspace."""
import argparse
from rich.console import Console
from execution import Store, execute
from runner import invoke

console = Console()


def run_research_pipeline(topic: str) -> dict[str, str]:
    store = Store()
    run_id = store.create(topic)
    execute(store, run_id, invoke)
    record = store.get(run_id)
    names = {'search': 'search_results', 'reader': 'scraped_content', 'writer': 'report', 'critic': 'feedback'}
    state = {}
    for node in record['nodes']:
        console.rule(f"{node['name']} — {node['status']}")
        if node['output'] is not None:
            state[names[node['stage']]] = node['output']
            console.print(node['output'])
        if node['error']:
            console.print(node['error'], style='red')
    if record['run']['status'] != 'completed':
        raise RuntimeError(f"Research run {run_id} did not complete; inspect its saved trace.")
    return state


def main():
    parser = argparse.ArgumentParser(description='Run the ResearchMind CLI pipeline.')
    parser.add_argument('topic', nargs='*', help='Research topic to investigate.')
    args = parser.parse_args()
    topic = ' '.join(args.topic).strip() or input('Enter a research topic: ').strip()
    run_research_pipeline(topic)


if __name__ == '__main__':
    main()
