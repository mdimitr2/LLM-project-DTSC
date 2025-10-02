import json
import os
from datetime import datetime, timezone
from typing import List

import pandas as pd
from supabase import create_client, Client

TABLE = os.environ.get("SUPABASE_TABLE", "records")
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]  # service role needed for upsert

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def json_to_df(path: str) -> pd.DataFrame:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return pd.DataFrame(data)

def upsert_records(df: pd.DataFrame) -> None:
    df = df.copy()
    df["updated_at"] = datetime.now(timezone.utc).isoformat()

    payload: List[dict] = df.to_dict(orient="records")
    # Upsert on primary key 'id'
    res = supabase.table(TABLE).upsert(payload, on_conflict="id").execute()

    # supabase-py v2 returns an object with `.data` (no `.error`)
    inserted = res.data if hasattr(res, "data") else None
    n = len(inserted) if inserted is not None else len(payload)
    print(f"Upserted {n} row(s) → {TABLE}")

if __name__ == "__main__":
    df = json_to_df("data/structured.json")
    upsert_records(df)
