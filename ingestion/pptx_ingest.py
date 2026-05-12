from __future__ import annotations
import logging
from pathlib import Path
from typing import List, Optional
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from .base import Chunk, IngestionOptions, DEFAULT_OPTIONS, split_text
from .vision import analyze_image
logger = logging.getLogger(__name__)

def _iter_shape_text(shape) -> str:
    texts: List[str] = []
    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            line = "".join(run.text for run in para.runs)
            if line.strip(): texts.append(line)
    if shape.shape_type == MSO_SHAPE_TYPE.TABLE:
        try:
            for row in shape.table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                texts.append(" | ".join(cells))
        except Exception:
            pass
    return "\n".join(texts)

def _iter_shape_images(shape):
    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        try:
            yield shape.image.blob
        except Exception:
            pass
    elif shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for sub in shape.shapes:
            yield from _iter_shape_images(sub)

def ingest(path: str | Path, source_name: str, options: Optional[IngestionOptions] = None) -> List[Chunk]:
    options = options or DEFAULT_OPTIONS
    prs = Presentation(str(path))
    chunks: List[Chunk] = []
    total = len(prs.slides)
    logger.info("pptx_ingest: %s (%d slides, mode=%s)", source_name, total, options.mode)
    for slide_index, slide in enumerate(prs.slides, start=1):
        if slide_index == 1 or slide_index % 10 == 0:
            logger.info("pptx_ingest:   %s slide %d/%d", source_name, slide_index, total)
        slide_texts: List[str] = []
        pictures: List[bytes] = []
        for shape in slide.shapes:
            t = _iter_shape_text(shape)
            if t: slide_texts.append(t)
            for blob in _iter_shape_images(shape):
                pictures.append(blob)
        joined = "\n".join(slide_texts).strip()
        if joined:
            for sub in split_text(joined):
                chunks.append(Chunk(text=f"[SLIDE {slide_index}]\n{sub}", metadata={"source": source_name, "type": "pptx_text", "slide": slide_index},))
        if slide.has_notes_slide:
            notes = (slide.notes_slide.notes_text_frame.text or "").strip()
            if notes:
                for sub in split_text(notes):
                    chunks.append(Chunk(text=f"[SLIDE {slide_index} NOTES]\n{sub}", metadata={"source": source_name, "type": "pptx_notes", "slide": slide_index}))
        if options.process_embedded_images:
            for pi, blob in enumerate(pictures, start=1):
                try:
                    vision_text = analyze_image(blob, label=f"slide {slide_index} image {pi} of {source_name}", want_caption=options.captions_enabled, want_ocr=options.ocr_enabled)
                    if vision_text:
                        chunks.append(Chunk(
                            text=vision_text,
                            metadata={"source": source_name, "type": "pptx_image_vision", "slide": slide_index, "image_index": pi},))
                except Exception:
                    logger.exception("pptx_ingest: vision failed slide %d image %d", slide_index, pi)
    logger.info("pptx_ingest: %s → %d chunks", source_name, len(chunks))
    return chunks