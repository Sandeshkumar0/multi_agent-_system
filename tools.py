import os
from typing import Any

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from langchain_core.tools import tool
from tavily import TavilyClient

load_dotenv()


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"{name} is not configured. Copy .env.example to .env and set {name}."
        )
    return value


def _tavily_client() -> TavilyClient:
    return TavilyClient(api_key=_required_env("TAVILY_API_KEY"))


@tool
def web_search(query: str) -> str:
    """Search the web for recent, reliable information and return titles, URLs, and snippets."""
    if not query.strip():
        return "No query was provided."

    results: dict[str, Any] = _tavily_client().search(query=query, max_results=5)
    items = results.get("results", [])
    if not items:
        return "No search results were returned."

    formatted = []
    for item in items:
        title = item.get("title", "Untitled")
        url = item.get("url", "")
        content = item.get("content", "")
        formatted.append(
            f"Title: {title}\nURL: {url}\nSnippet: {content[:300]}"
        )

    return "\n----\n".join(formatted)


@tool
def scrape_url(url: str) -> str:
    """Scrape readable text from a URL for deeper research."""
    if not url.strip():
        return "No URL was provided."

    try:
        response = requests.get(
            url,
            timeout=12,
            headers={"User-Agent": "ResearchMind/1.0 (+https://streamlit.io)"},
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        return f"Could not fetch URL: {exc}"

    soup = BeautifulSoup(response.text, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator=" ", strip=True)
    return text[:4000] if text else "No readable page text was found."
