# ResearchMind - Multi-agent Research System

ResearchMind is a Streamlit app and CLI pipeline that uses LangChain agents to:

1. search the web with Tavily,
2. scrape a relevant source,
3. write a research report with Ollama Cloud,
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
OLLAMA_API_KEY=...
TAVILY_API_KEY=...
OLLAMA_MODEL=gemma4:31b
```

Required variables:

- `OLLAMA_API_KEY`: used to call Ollama Cloud through its OpenAI-compatible API.
- `TAVILY_API_KEY`: used by the Tavily search tool for web research.

Optional variable:

- `OLLAMA_MODEL`: Ollama Cloud model used by the writer, critic, and agents. Defaults to `gemma4:31b`; the model must support tool calling.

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
