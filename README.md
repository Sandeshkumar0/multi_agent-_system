# ResearchMind

A multi-agent research workspace with a Streamlit interface and a CLI pipeline.

**Live app:** [Open ResearchMind on Streamlit](https://multiagent-system-mxzgilfgrgh8rqzgewmpug.streamlit.app/). The deployed version uses the `deploy/ollama-cloud` branch.

ResearchMind is a Streamlit app and CLI pipeline that uses LangChain agents to:

1. search the web with Tavily,
2. scrape a relevant source,
3. write a research report with OpenRouter,
4. critique the report.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set:

```text
OPENROUTER_API_KEY=...
TAVILY_API_KEY=...
OPENROUTER_MODEL=openrouter/free
```

Required variables:

- `OPENROUTER_API_KEY`: used to call OpenRouter through its OpenAI-compatible API.
- `TAVILY_API_KEY`: used by the Tavily search tool for web research.

Optional variable:

- `OPENROUTER_MODEL`: model used by the writer, critic, and agents. Defaults to `openrouter/free`, which selects an available free model; custom models must support tool calling and may incur charges.

For Streamlit Community Cloud, add these variables as root-level app secrets in the app settings. Keep API keys out of the repository.

## Research workspace (development branch)

The workspace stores research runs, stage inputs and outputs, statuses, durations, and transition events in SQLite. Select a run in the sidebar and a stage in the execution view to inspect it. Reports can be downloaded as Markdown or PDF, and run traces as JSON. The graph supports node selection, zoom, fit, a minimap and full-screen mode. Cancellation is cooperative: it takes effect after the current request returns. `RESEARCH_DB_PATH` selects the SQLite file; by default it is `researchmind.sqlite3` in the working directory. Treat the database as sensitive: it contains research queries and model outputs.

**Deployment limitations:** Local files on Streamlit Community Cloud are ephemeral and may be lost on restart or redeployment. SQLite history is shared by users of the same server, with no authentication or isolation. Do not deploy this version publicly with private research or shared paid API keys. Use authenticated access and an external persistent database for production.

The four-stage view reflects the current sequential workflow. Search and reader tool starts and outputs are recorded as tool callbacks occur. The source viewer links observed search and extraction outputs to their stages. Report links that exactly match recorded source URLs open the corresponding source record; this does not verify whether a source supports a claim. Inspector width can be adjusted. Detailed tool progress and estimated cost are not yet available; model token usage is shown only when the provider reports it. Model-generated citations are not verified. The SQLite record may show a run as running after a server restart; the server does not resume interrupted jobs. Page extraction uses Tavily rather than connecting directly to arbitrary sites.

### Architecture

```mermaid
flowchart LR
  UI[Streamlit workspace] --> Store[(SQLite run records)]
  UI --> Worker[Background worker]
  Worker --> S[Search agent]
  S --> R[Reader agent]
  S --> W[Writer]
  R --> W
  W --> C[Critic]
  S --> T[Tavily search]
  R --> E[Tavily extract]
  Worker --> Store
```

The execution event schema has `id`, `run_id`, optional `node_id`, `type`, UTC `timestamp`, and JSON `payload`. Events are `RUN_STARTED`, `AGENT_STARTED`, `AGENT_COMPLETED`, `AGENT_FAILED`, `TOOL_STARTED`, `TOOL_COMPLETED`, `TOOL_FAILED`, `RUN_COMPLETED`, `RUN_FAILED`, `RUN_CANCELLATION_REQUESTED`, `RUN_CANCELLED`, and `MODEL_USAGE`. SQLite tables are `runs` (query and lifecycle), `nodes` (stage input, output, dependency names, status and timings), and `events` (ordered transitions). There is no HTTP API in this Streamlit implementation; the Python entry points are `execution.Store` and `execution.execute`.

Run offline tests with `python -m unittest discover -s tests -v`. A full provider test requires valid OpenRouter and Tavily keys.

## Run the Streamlit App

```powershell
streamlit run app.py
```

## Run the CLI Pipeline

```powershell
python pipeline.py "LLM agents in 2026"
```

## Dependency Files

- `requirements.txt` is the primary install file.
- `requirements.clone.txt` is a cloned copy, kept in sync with `requirements.txt` as requested.
