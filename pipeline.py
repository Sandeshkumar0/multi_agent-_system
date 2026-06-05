import argparse

from rich.console import Console

from agents import (
    build_critic_chain,
    build_reader_agent,
    build_search_agent,
    build_writer_chain,
)

console = Console()


def _last_message_content(agent_result: dict) -> str:
    messages = agent_result.get("messages", [])
    if not messages:
        return ""
    return getattr(messages[-1], "content", str(messages[-1]))


def run_research_pipeline(topic: str) -> dict[str, str]:
    topic = topic.strip()
    if not topic:
        raise ValueError("A research topic is required.")

    state: dict[str, str] = {}

    console.rule("[bold orange1]Step 1 - Search agent")
    search_agent = build_search_agent()
    search_result = search_agent.invoke(
        {"messages": [("user", f"Find recent, reliable, detailed information about: {topic}")]}
    )
    state["search_results"] = _last_message_content(search_result)
    console.print(state["search_results"])

    console.rule("[bold orange1]Step 2 - Reader agent")
    reader_agent = build_reader_agent()
    reader_result = reader_agent.invoke(
        {
            "messages": [
                (
                    "user",
                    f"Based on the following search results about '{topic}', pick the most "
                    "relevant URL and scrape it for deeper content.\n\n"
                    f"Search Results:\n{state['search_results'][:1200]}",
                )
            ]
        }
    )
    state["scraped_content"] = _last_message_content(reader_result)
    console.print(state["scraped_content"])

    console.rule("[bold orange1]Step 3 - Writer")
    research_combined = (
        f"SEARCH RESULTS:\n{state['search_results']}\n\n"
        f"DETAILED SCRAPED CONTENT:\n{state['scraped_content']}"
    )
    state["report"] = build_writer_chain().invoke(
        {"topic": topic, "research": research_combined}
    )
    console.print(state["report"])

    console.rule("[bold orange1]Step 4 - Critic")
    state["feedback"] = build_critic_chain().invoke({"report": state["report"]})
    console.print(state["feedback"])

    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the ResearchMind CLI pipeline.")
    parser.add_argument("topic", nargs="*", help="Research topic to investigate.")
    args = parser.parse_args()

    topic = " ".join(args.topic).strip() or input("Enter a research topic: ").strip()
    run_research_pipeline(topic)


if __name__ == "__main__":
    main()
