from __future__ import annotations
import logging
from pathlib import Path
from typing import List, Optional
from .base import Chunk, IngestionOptions, DEFAULT_OPTIONS
from .vision import analyze_image
logger = logging.getLogger(__name__)

def ingest(path: str | Path, source_name: str, options: Optional[IngestionOptions] = None) -> List[Chunk]:
    options = options or DEFAULT_OPTIONS
    want_caption = options.captions_enabled
    want_ocr = options.ocr_enabled or options.mode == "fast"
    try:
        vision_text = analyze_image(str(path), label=source_name, want_caption=want_caption, want_ocr=want_ocr)
    except Exception:
        logger.exception("image_ingest failed: %s", source_name)
        return []
    if not vision_text:
        return []
    return [Chunk(text=vision_text, metadata={"source": source_name, "type": "image_vision"})]