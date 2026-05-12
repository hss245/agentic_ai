from __future__ import annotations
import logging
from pathlib import Path
from typing import List, Optional
import fitz
from .base import Chunk, IngestionOptions, DEFAULT_OPTIONS, split_text
from .vision import analyze_image
logger = logging.getLogger(__name__)
PAGE_RASTER_DPI = 110

def ingest(path: str | Path, source_name: str, options: Optional[IngestionOptions] = None) -> List[Chunk]:
    options = options or DEFAULT_OPTIONS
    path = str(path)
    chunks: List[Chunk] = []
    with fitz.open(path) as doc:
        total_pages = doc.page_count
        logger.info("pdf_ingest: %s (%d pages, mode=%s)", source_name, total_pages, options.mode)
        for page_index, page in enumerate(doc):
            page_number = page_index + 1
            if page_number == 1 or page_number % 10 == 0:
                logger.info("pdf_ingest:   %s page %d/%d", source_name, page_number, total_pages)
            try:
                text = page.get_text("text") or ""
            except Exception:
                text = ""
            for sub in split_text(text):
                chunks.append(Chunk(text=sub, metadata={"source": source_name, "type": "pdf_text", "page": page_number}))
            try:
                tables = page.find_tables()
                for ti, table in enumerate(tables.tables, start=1):
                    rows = table.extract() or []
                    if not rows: continue
                    rendered = "\n".join(" | ".join(("" if c is None else str(c)) for c in row) for row in rows)
                    chunks.append(Chunk(
                        text=f"[TABLE page {page_number} #{ti}]\n{rendered}",
                        metadata={"source": source_name, "type": "pdf_table", "page": page_number, "table_index": ti},))
            except Exception as exc:
                logger.debug("pdf_ingest: table extraction failed on p%d: %s", page_number, exc)
            if options.rasterise_pdf_pages:
                try:
                    pix = page.get_pixmap(dpi=PAGE_RASTER_DPI)
                    png_bytes = pix.tobytes("png")
                    vision_text = analyze_image(png_bytes, label=f"page {page_number} of {source_name}", want_caption=options.captions_enabled, want_ocr=options.ocr_enabled)
                    if vision_text:
                        chunks.append(Chunk(
                            text=vision_text,
                            metadata={"source": source_name, "type": "pdf_page_vision", "page": page_number}))
                except Exception:
                    logger.exception("pdf_ingest: vision failed p%d", page_number)
    logger.info("pdf_ingest: %s → %d chunks", source_name, len(chunks))
    return chunks