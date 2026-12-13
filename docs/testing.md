# Testing

Run with Python 3.11 or newer and dependencies installed:

```sh
python -m unittest discover -s tests -v
```

The suite uses simulated model and Tavily responses to cover persistence, success and failure transitions, cooperative cancellation, safe URL validation, real LangChain agent/tool wiring, source deduplication, PDF generation, citation navigation, and a Streamlit workspace test. It does not exercise live providers or verify factual correctness of model reports.

The interactive component is a local Streamlit component. Test it by opening a completed run, selecting nodes, checking the inspector, zooming and fitting the graph, and testing keyboard navigation. The graph and minimap are generated from the recorded stage dependencies; the current backend is sequential and does not claim parallel or conditional steps.

Production storage remains outside scope for local-only use: SQLite history is not user-isolated and Streamlit Community Cloud can erase its filesystem. Neither API key should be stored in a repository, report, or trace.
