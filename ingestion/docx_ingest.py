from __future__ import annotations
import logging
from pathlib import Path
from typing import List, Optional
import docx
from .base import Chunk, IngestionOptions, DEFAULT_OPTIONS, split_text
from .vision import analyze_image
logger = logging.getLogger(__name__)

def _extract_images(document) -> List[bytes]:
    blobs: List[bytes] = []
    rels = document.part._rels if hasattr(document.part, "_rels") else document.part.rels
    for rel in rels.values():
        if "image" in rel.reltype:
            try: blobs.append(rel.target_part.blob)
            except Exception: continue
    return blobs

def ingest(path: str | Path, source_name: str, options: Optional[IngestionOptions] = None) -> List[Chunk]:
    options = options or DEFAULT_OPTIONS
    doc = docx.Document(str(path))
    chunks: List[Chunk] = []
    logger.info("docx_ingest: %s (mode=%s)", source_name, options.mode)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    body = "\n\n".join(paragraphs)
    if body:
        for sub in split_text(body):
            chunks.append(Chunk(text=sub, metadata={"source": source_name, "type": "docx_text"}))
    for ti, table in enumerate(doc.tables, start=1):
        try:
            rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows]
            if rows:
                chunks.append(Chunk(text=f"[TABLE #{ti}]\n" + "\n".join(rows), metadata={"source": source_name, "type": "docx_table", "table_index": ti}))
        except Exception as exc:
            logger.debug("docx_ingest: table %d skipped: %s", ti, exc)
    if options.process_embedded_images:
        for ii, blob in enumerate(_extract_images(doc), start=1):
            try:
                vision_text = analyze_image(blob, label=f"image {ii} of {source_name}", want_caption=options.captions_enabled, want_ocr=options.ocr_enabled)
                if vision_text:
                    chunks.append(Chunk(text=vision_text, metadata={"source": source_name, "type": "docx_image_vision", "image_index": ii}))
            except Exception:
                logger.exception("docx_ingest: vision failed image %d", ii)
    logger.info("docx_ingest: %s → %d chunks", source_name, len(chunks))
    return chunks