from __future__ import annotations
import logging
import threading
from io import BytesIO
from pathlib import Path
from typing import Union
from PIL import Image

logger = logging.getLogger(__name__)
ImageLike = Union[str, Path, bytes, Image.Image]
_blip_lock = threading.Lock()
_blip_processor = None
_blip_model = None
_ocr_lock = threading.Lock()
_ocr_reader = None

def _get_blip():
    global _blip_processor, _blip_model
    if _blip_model is None:
        with _blip_lock:
            if _blip_model is None:
                from transformers import BlipProcessor, BlipForConditionalGeneration
                model_id = "Salesforce/blip-image-captioning-base"
                logger.info("vision: loading BLIP captioning model (%s)", model_id)
                _blip_processor = BlipProcessor.from_pretrained(model_id)
                _blip_model = BlipForConditionalGeneration.from_pretrained(model_id)
                _blip_model.eval()
                logger.info("vision: BLIP model ready")
    return _blip_processor, _blip_model

def _get_ocr():
    global _ocr_reader
    if _ocr_reader is None:
        with _ocr_lock:
            if _ocr_reader is None:
                import easyocr
                logger.info("vision: loading EasyOCR (en)")
                _ocr_reader = easyocr.Reader(["en"], gpu=False, verbose=False)
                logger.info("vision: EasyOCR ready")
    return _ocr_reader

def _to_pil(image: ImageLike) -> Image.Image:
    if isinstance(image, Image.Image):
        return image.convert("RGB")
    if isinstance(image, (str, Path)):
        return Image.open(image).convert("RGB")
    if isinstance(image, (bytes, bytearray)):
        return Image.open(BytesIO(image)).convert("RGB")
    raise TypeError(f"Unsupported image type: {type(image)!r}")

def describe_image(image: ImageLike, max_new_tokens: int = 60) -> str:
    try:
        processor, model = _get_blip()
        import torch
        pil = _to_pil(image)
        inputs = processor(pil, return_tensors="pt")
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=max_new_tokens)
        return processor.decode(out[0], skip_special_tokens=True).strip()
    except Exception:
        logger.exception("BLIP captioning failed")
        return ""

def ocr_image(image: ImageLike) -> str:
    try:
        reader = _get_ocr()
        import numpy as np
        arr = np.array(_to_pil(image))
        results = reader.readtext(arr, detail=0, paragraph=True)
        return "\n".join(r.strip() for r in results if r and r.strip())
    except Exception:
        logger.exception("OCR failed")
        return ""

def analyze_image(image: ImageLike, *, label: str = "", want_caption: bool = True, want_ocr: bool = True) -> str:
    if not (want_caption or want_ocr):
        return ""
    pil = _to_pil(image)
    caption = describe_image(pil) if want_caption else ""
    ocr = ocr_image(pil) if want_ocr else ""
    lines = [f"[IMAGE {label}]".strip()]
    if caption: lines.append(f"Caption: {caption}")
    if ocr:     lines.append(f"Text detected:\n{ocr}")
    if len(lines) == 1:
        return ""
    return "\n".join(lines)