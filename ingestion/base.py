from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List

@dataclass
class Chunk:
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    def to_tuple(self):
        return self.text, self.metadata

@dataclass
class IngestionOptions:
    mode: str = "balanced"
    @property
    def captions_enabled(self) -> bool:
        return self.mode == "thorough"
    @property
    def ocr_enabled(self) -> bool:
        return self.mode in ("balanced", "thorough")
    @property
    def rasterise_pdf_pages(self) -> bool:
        return self.mode == "thorough"
    @property
    def process_embedded_images(self) -> bool:
        return self.mode in ("balanced", "thorough")

DEFAULT_OPTIONS = IngestionOptions(mode="balanced")

def split_text(text: str, max_chars: int = 1200, overlap: int = 150) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: List[str] = []
    buf = ""
    for p in paragraphs:
        if not buf:
            buf = p
        elif len(buf) + 2 + len(p) <= max_chars:
            buf = f"{buf}\n\n{p}"
        else:
            chunks.append(buf)
            tail = buf[-overlap:] if overlap and len(buf) > overlap else ""
            buf = (tail + "\n\n" + p).strip() if tail else p
    if buf:
        chunks.append(buf)
    final: List[str] = []
    for c in chunks:
        if len(c) <= max_chars:
            final.append(c); continue
        i = 0
        while i < len(c):
            final.append(c[i:i + max_chars])
            i += max_chars - overlap
    return final

def clean_metadata(md: Dict[str, Any]) -> Dict[str, Any]:
    clean = {}
    for k, v in (md or {}).items():
        if v is None: continue
        if isinstance(v, (str, int, float, bool)):
            clean[k] = v
        else:
            clean[k] = str(v)
    return clean