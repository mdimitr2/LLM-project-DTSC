# LLM Collector → Structurer → Loader → UI

End-to-end mini-pipeline that:
1) **Collects** a text blob from a web page (requests + bs4) or PDF (pdfplumber) → `data/raw_blob.txt`
2) **Structures** it with an LLM (Chat Completions via provided proxy) into strict JSON → `data/structured.json`
3) **Loads** JSON into Supabase (upsert with `updated_at`)
4) **Displays** latest rows in a Streamlit app deployed on Modal, with quick charts.

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.sample .env  # fill in keys
export $(grep -v '^#' .env | xargs)

# 1) Collector (choose ONE)
python collector.py --url https://example.com/some-article
# or
python collector.py --pdf /path/to/file.pdf

# 2) Structurer (runs a pirate connectivity test first)
python structurer.py

# 3) Loader → Supabase
python loader.py

# 4) Local Streamlit (optional)
streamlit run app_streamlit.py
```

## Deploy Streamlit on Modal

- Create a Modal Secret named `supabase-secrets` containing `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
- Deploy:

```bash
modal deploy modal_app.py
modal serve modal_app.py  # for a dev URL
```

## Why an LLM?
- The raw blob is noisy and variable; the **LLM normalizes** into a consistent JSON schema with concise title/summary and correct ISO timestamps.
- The **schema validation** (Pydantic) ensures production-ready, parseable JSON for downstream loading.

## Prompt (concise)
- System: *You are a strict JSON formatter...*
- User: Instructs to return a small array of objects with the specified fields based on the blob (id from title, characters = len(blob), etc.).

## Notes
- Uses the assignment’s OpenAI proxy snippet. The pirate test prints a pirate-styled answer to confirm connectivity.
- `loader.py` performs **upserts** keyed on `id` and stamps `updated_at`.
- `app_streamlit.py` reads with the anonymous key and shows basic charts.