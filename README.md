# ResearchMind - Multi-agent Research System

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
