import os
import re
import json
import pathlib
from datetime import datetime, timezone
from urllib.parse import urlparse


import requests


from bs4 import BeautifulSoup
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

try:
    import pdfplumber  # optional if using PDF route
except Exception:  # pragma: no cover
    pdfplumber = None

DATA_DIR = pathlib.Path("data")
DATA_DIR.mkdir(exist_ok=True)


def clean_text(txt: str) -> str:
    # Normalize whitespace
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def collect_from_web(url: str) -> dict:
    """Download a web page and extract main text into a single blob using bs4.
    Saves blob to data/raw_blob.txt and returns metadata dict.
    """
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Remove script/style/nav/footer junk
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside"]):
        tag.decompose()

    # Heuristic: join all <p> and <h*> text
    parts = []
    for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        parts.append(h.get_text(" "))
    for p in soup.find_all("p"):
        parts.append(p.get_text(" "))

    blob = clean_text("\n\n".join([t for t in parts if t and t.strip()]))

    (DATA_DIR / "raw_blob.txt").write_text(blob, encoding="utf-8")
    meta = {
        "source_type": "web",
        "source_url": url,
        "domain": urlparse(url).netloc,
        "characters": len(blob),
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "path": str(DATA_DIR / "raw_blob.txt"),
    }
    (DATA_DIR / "raw_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def collect_from_pdf(pdf_path: str) -> dict:
    if pdfplumber is None:
        raise RuntimeError("pdfplumber is not installed. Add it to requirements.txt and pip install.")

    texts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            texts.append(page.extract_text() or "")

    blob = clean_text("\n\n".join(texts))
    (DATA_DIR / "raw_blob.txt").write_text(blob, encoding="utf-8")

    meta = {
        "source_type": "pdf",
        "source_url": None,
        "pdf_path": pdf_path,
        "characters": len(blob),
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "path": str(DATA_DIR / "raw_blob.txt"),
    }
    (DATA_DIR / "raw_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Collect text blob from web or PDF.")
    mx = parser.add_mutually_exclusive_group(required=True)
    mx.add_argument("--url", help="Web URL to scrape")
    mx.add_argument("--pdf", help="Path to a PDF to extract")
    args = parser.parse_args()

    if args.url:
        meta = collect_from_web(args.url)
    else:
        meta = collect_from_pdf(args.pdf)

    print("Saved blob to:", meta["path"])  # noqa: T201