# ResearchMind - Multi-agent Research System

**Live app:** [Open ResearchMind on Streamlit](https://multiagent-system-mxzgilfgrgh8rqzgewmpug.streamlit.app/). The deployed version uses the `deploy/ollama-cloud` branch.

ResearchMind is a Streamlit app and CLI pipeline that uses LangChain agents to:

1. search the web with Tavily,
2. scrape a relevant source,
3. write a research report with OpenAI,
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
OPENAI_API_KEY=...
TAVILY_API_KEY=...
OPENAI_MODEL=gpt-4o-mini
```

Required variables:

- `OPENAI_API_KEY`: used by `langchain-openai` to call the OpenAI chat model.
- `TAVILY_API_KEY`: used by the Tavily search tool for web research.

Optional variable:

- `OPENAI_MODEL`: model name for the writer, critic, and agents. Defaults to `gpt-4o-mini`.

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
