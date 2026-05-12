from __future__ import annotations
from pathlib import Path
from typing import List, Optional
import pandas as pd
from .base import Chunk, IngestionOptions, DEFAULT_OPTIONS

def _row_to_text(row: pd.Series, sheet: str | None = None) -> str:
    lines: List[str] = []
    if sheet:
        lines.append(f"[Sheet: {sheet}]")
    for col, val in row.items():
        if pd.isna(val): continue
        lines.append(f"{col}: {val}")
    return "\n".join(lines).strip()

def _ingest_dataframe(df: pd.DataFrame, source_name: str, sheet: str | None) -> List[Chunk]:
    chunks: List[Chunk] = []
    for orig_idx, row in df.iterrows():
        if row.dropna().empty: continue
        text = _row_to_text(row, sheet=sheet)
        if not text: continue
        meta = {"source": source_name, "type": "sheet_row", "row_number": int(orig_idx) + 2}
        if sheet: meta["sheet"] = sheet
        chunks.append(Chunk(text=text, metadata=meta))
    return chunks

def ingest(path: str | Path, source_name: str, options: Optional[IngestionOptions] = None) -> List[Chunk]:
    _ = options or DEFAULT_OPTIONS
    path = Path(path)
    suffix = path.suffix.lower()
    chunks: List[Chunk] = []
    if suffix == ".csv":
        df = pd.read_csv(path, dtype=object)
        chunks.extend(_ingest_dataframe(df, source_name, sheet=None))
    elif suffix in {".xlsx", ".xlsm", ".xls"}:
        xl = pd.ExcelFile(str(path))
        for sheet in xl.sheet_names:
            df = xl.parse(sheet, dtype=object)
            chunks.extend(_ingest_dataframe(df, source_name, sheet=sheet))
    else:
        raise ValueError(f"Unsupported spreadsheet extension: {suffix}")
    return chunks