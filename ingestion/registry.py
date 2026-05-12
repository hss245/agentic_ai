from __future__ import annotations
from pathlib import Path
from typing import Callable, Dict, List, Optional
from . import pdf_ingest, pptx_ingest, docx_ingest, image_ingest, text_ingest, spreadsheet_ingest
from .base import Chunk, IngestionOptions, DEFAULT_OPTIONS, clean_metadata
IngesterFn = Callable[..., List[Chunk]]

EXTENSION_MAP: Dict[str, IngesterFn] = {
    ".pdf" : pdf_ingest.ingest,
    ".pptx" : pptx_ingest.ingest,
    ".docx" : docx_ingest.ingest,
    ".txt" : text_ingest.ingest,
    ".md" : text_ingest.ingest,
    ".csv" : spreadsheet_ingest.ingest,
    ".xlsx" : spreadsheet_ingest.ingest,
    ".xlsm" : spreadsheet_ingest.ingest,
    ".xls" : spreadsheet_ingest.ingest,
    ".png" : image_ingest.ingest,
    ".jpg" : image_ingest.ingest,
    ".jpeg" : image_ingest.ingest,
    ".bmp" : image_ingest.ingest,
    ".gif" : image_ingest.ingest,
    ".webp" : image_ingest.ingest,
    ".tiff" : image_ingest.ingest,
}

SUPPORTED_EXTENSIONS = sorted(EXTENSION_MAP.keys())

def ingest_file(path: str, source_name: Optional[str] = None, options: Optional[IngestionOptions] = None) -> List[Chunk]:
    options = options or DEFAULT_OPTIONS
    p = Path(path)
    ext = p.suffix.lower()
    if ext not in EXTENSION_MAP:
        raise ValueError(f"Unsupported file type: {ext}. Supported: {SUPPORTED_EXTENSIONS}")
    source_name = source_name or p.name
    fn = EXTENSION_MAP[ext]
    try:
        chunks = fn(str(p), source_name, options=options)
    except TypeError:
        chunks = fn(str(p), source_name)
    for c in chunks:
        c.metadata = clean_metadata(c.metadata)
    return chunks