from pydantic import BaseModel, HttpUrl, Field
from typing import Optional
from datetime import datetime

class Record(BaseModel):
    id: str
    title: str
    summary: str
    source_url: Optional[HttpUrl] = None
    extracted_at: datetime
    domain: Optional[str] = None
    characters: int = Field(ge=0)