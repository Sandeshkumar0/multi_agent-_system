# Research workspace implementation plan

## Audit

The production branch runs four sequential stages: a LangChain search agent calls Tavily, a reader agent calls a URL scraper, then writer and critic chains invoke an OpenRouter chat model. The Streamlit and CLI pipelines duplicate orchestration. Intermediate results currently exist only in Streamlit session state, and model requests can be slow without a bounded timeout. Search and scrape outputs are plain strings, so source lineage, per-tool timestamps and verified report citations are not currently available. Arbitrary URL scraping presents server-side request forgery risk. External pages are untrusted input, and public deployment shares API quota among visitors.

## Plan

1. Preserve the existing Streamlit and agent stack. Move stage orchestration into a shared backend with an explicit workflow contract, SQLite run, node and event records, and trace exports.
2. Record stage input, output, status, timing, errors and dependencies at real transitions. Preserve partial results on failure and show honest limitations on provider metrics and source lineage.
3. Replace the hero view with a compact Streamlit workspace: searchable run history, live stage graph, selected-stage inspector, report and trace downloads, and light/dark controls where supported.
4. Validate with offline tests using deterministic fake agents and app smoke tests. Document persistence and deployment limitations.

Streamlit Community Cloud's local filesystem is ephemeral; SQLite alone does not provide durable storage across restarts or instances. Production durability requires an external database or persistent volume. Streamlit reruns and synchronous model calls also limit interactive stop controls and fine-grained streaming. A React/FastAPI migration could address these limitations, but requires user approval and is not part of this implementation.
