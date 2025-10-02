import json
import os
import pathlib
from datetime import datetime, timezone
from typing import List, Union

from schema import Record
from openai import OpenAI

ENDPOINT = os.environ.get("OPENAI_BASE_URL", "https://cdong1--azure-proxy-web-app.modal.run")
API_KEY = os.environ.get("OPENAI_API_KEY", "supersecretkey")
DEPLOYMENT = os.environ.get("OPENAI_MODEL", "gpt-4o")

client = OpenAI(base_url=ENDPOINT, api_key=API_KEY)

DATA_DIR = pathlib.Path("data")

SYSTEM = {
    "role": "system",
    "content": (
        "You are a strict JSON extractor. Output ONLY valid JSON (array) matching this schema: "
        "[{id:str, title:str, summary:str, source_url:(str|null), extracted_at:str, domain:(str|null), characters:int}]. "
        "Do NOT wrap JSON in code fences. No prose. No explanations."
    ),
}

USER_TEMPLATE = (
    "You will receive raw text from a football club roster page (Crvena Zvezda first team).\n"
    "Extract ONE OBJECT PER PLAYER found in the text. Use this mapping:\n"
    "- id: kebab-case slug of the player's full name (e.g., 'aleksandar-katai').\n"
    "- title: player's full name as-is.\n"
    "- summary: short, single-line string like "
    "  'Position: <pos>; Jersey: <#>; Nationality: <country>; Notes: <any extra you can infer>'. "
    "If a field is missing, omit it from the summary rather than inventing.\n"
    "- source_url/domain: leave null if unknown; they will be filled from meta.\n"
    "- extracted_at: use current UTC ISO 8601 (e.g., 2025-09-26T20:15:00Z).\n"
    "- characters: total character length of the INPUT blob.\n"
    "\nRules:\n"
    "- Return an ARRAY of player objects (max 40).\n"
    "- Do not include coaches or staff unless they are clearly marked as players.\n"
    "- No markdown, no code fences, no extra keys.\n"
    "\nBLOB (between <blob></blob>):\n<blob>\n{blob}\n</blob>\n"
)

def to_slug(title: str) -> str:
    import re
    slug = title.lower()
    slug = re.sub(r"[^a-z0-9\s-]", "", slug)
    slug = re.sub(r"\s+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-") or f"rec-{int(datetime.now().timestamp())}"

def strip_code_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        if t.startswith("```json"):
            t = t[len("```json"):].strip()
        else:
            t = t[len("```"):].strip()
        if t.endswith("```"):
            t = t[:-3].strip()
    return t

def extract_json_payload(text: str) -> str:
    s = text
    starts = []
    try:
        starts.append(s.index("{"))
    except ValueError:
        pass
    try:
        starts.append(s.index("["))
    except ValueError:
        pass
    if not starts:
        raise ValueError("No JSON start found in model output.")
    start = min(starts)
    open_char = s[start]
    close_char = "}" if open_char == "{" else "]"
    depth = 0
    for i in range(start, len(s)):
        c = s[i]
        if c == open_char:
            depth += 1
        elif c == close_char:
            depth -= 1
            if depth == 0:
                return s[start:i+1]
    raise ValueError("Could not find matching JSON brackets in model output.")

def run_structurer():
    raw_path = DATA_DIR / "raw_blob.txt"
    meta_path = DATA_DIR / "raw_meta.json"
    if not raw_path.exists():
        raise FileNotFoundError("data/raw_blob.txt not found. Run collector first.")

    blob = raw_path.read_text(encoding="utf-8")
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    messages = [SYSTEM, {"role": "user", "content": USER_TEMPLATE.format(blob=blob[:20000])}]

    # Pirate connectivity smoke test
    pirate = client.chat.completions.create(
        model=DEPLOYMENT,
        messages=[
            {"role": "developer", "content": "Talk like a pirate."},
            {"role": "user", "content": "Are semicolons optional in JavaScript?"},
        ],
    )
    print("Pirate test:", pirate.choices[0].message.content)

    resp = client.chat.completions.create(model=DEPLOYMENT, messages=messages, temperature=0)
    txt = resp.choices[0].message.content or ""

    # Try direct JSON; if not, extract
    try:
        txt1 = strip_code_fences(txt)
        parsed: Union[List[dict], dict] = json.loads(txt1)
    except Exception:
        try:
            snippet = extract_json_payload(txt)
            parsed = json.loads(strip_code_fences(snippet))
        except Exception as e2:
            raise ValueError(f"LLM did not return parseable JSON. First 200 chars:\n{txt[:200]}") from e2

    items: List[dict] = parsed if isinstance(parsed, list) else [parsed]

    filled: List[dict] = []
    for it in items:
        it.setdefault("source_url", meta.get("source_url"))
        it.setdefault("domain", meta.get("domain"))
        it.setdefault("extracted_at", datetime.now(timezone.utc).isoformat())
        it.setdefault("characters", len(blob))
        if not it.get("id") and it.get("title"):
            it["id"] = to_slug(it["title"])
        # NOTE: use JSON mode so datetimes become ISO strings
        filled.append(Record(**it).model_dump(mode="json"))

    out_path = DATA_DIR / "structured.json"
    out_path.write_text(json.dumps(filled, indent=2), encoding="utf-8")
    print("Wrote:", out_path)

if __name__ == "__main__":
    run_structurer()
