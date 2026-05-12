from __future__ import annotations
from pathlib import Path
from typing import List, Optional
from .base import Chunk, IngestionOptions, DEFAULT_OPTIONS, split_text

def ingest(path: str | Path, source_name: str, options: Optional[IngestionOptions] = None) -> List[Chunk]:
    _ = options or DEFAULT_OPTIONS
    with open(str(path), "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    return [Chunk(text=sub, metadata={"source": source_name, "type": "text"}) for sub in split_text(text)]