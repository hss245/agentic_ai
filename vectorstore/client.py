from __future__ import annotations
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
import chromadb
from .embeddings import embed_texts
logger = logging.getLogger(__name__)

CHROMA_PERSIST_DIR = os.environ.get("CHROMA_PERSIST_DIR", "./chroma_store")
RAG_TOP_K     = int(os.environ.get("RAG_TOP_K", "12"))
RAG_MIN_SCORE = float(os.environ.get("RAG_MIN_SCORE", "0.05"))

_client = None
_client_lock = threading.Lock()

def _get_client():
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                Path(CHROMA_PERSIST_DIR).mkdir(parents=True, exist_ok=True)
                _client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    return _client

def _collection(name: str):
    return _get_client().get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})

def _normalise_id(collection_name: str, idx: int) -> str:
    return f"{collection_name}-{idx}"

def add_chunks(collection_name: str, texts: List[str], metadatas: List[Dict[str, Any]], ids: Optional[List[str]] = None) -> int:
    if not texts:
        return 0
    coll = _collection(collection_name)
    start = coll.count()
    if ids is None:
        ids = [_normalise_id(collection_name, start + i) for i in range(len(texts))]
    embeddings = embed_texts(texts)
    coll.add(ids=ids, documents=texts, metadatas=metadatas, embeddings=embeddings)
    return len(texts)

def has_any(collection_name: str) -> bool:
    try:
        return _collection(collection_name).count() > 0
    except Exception:
        return False

def delete_collection(collection_name: str) -> None:
    try:
        _get_client().delete_collection(collection_name)
    except Exception:
        pass

def query(collection_name: str, query_text: str, top_k: int | None = None, min_score: float | None = None) -> List[Dict[str, Any]]:
    if not has_any(collection_name):
        return []
    top_k = top_k or RAG_TOP_K
    min_score = RAG_MIN_SCORE if min_score is None else min_score
    coll = _collection(collection_name)
    q_emb = embed_texts([query_text])
    res = coll.query(query_embeddings=q_emb, n_results=top_k)
    return _format_results(res, min_score)

def query_many(collection_name: str, query_texts: Iterable[str], top_k: int | None = None, min_score: float | None = None) -> List[Dict[str, Any]]:
    if not has_any(collection_name):
        return []
    top_k = top_k or RAG_TOP_K
    min_score = RAG_MIN_SCORE if min_score is None else min_score
    queries = [q for q in query_texts if q and q.strip()]
    if not queries:
        return []
    coll = _collection(collection_name)
    q_embs = embed_texts(queries)
    res = coll.query(query_embeddings=q_embs, n_results=top_k)
    merged: Dict[str, Dict[str, Any]] = {}
    docs_batch = res.get("documents") or []
    metas_batch = res.get("metadatas") or []
    dists_batch = res.get("distances") or []
    for docs, metas, dists in zip(docs_batch, metas_batch, dists_batch):
        for doc, md, dist in zip(docs or [], metas or [], dists or []):
            if doc is None:
                continue
            score = 1.0 - float(dist if dist is not None else 1.0)
            if score < min_score:
                continue
            prev = merged.get(doc)
            if prev is None or score > prev["score"]:
                merged[doc] = {"text": doc, "metadata": md or {}, "score": score}
    out = list(merged.values())
    out.sort(key=lambda h: h["score"], reverse=True)
    return out[:top_k]

def _format_results(res: Dict[str, Any], min_score: float) -> List[Dict[str, Any]]:
    docs  = (res.get("documents")  or [[]])[0]
    metas = (res.get("metadatas")  or [[]])[0]
    dists = (res.get("distances")  or [[]])[0]
    hits = []
    for doc, md, dist in zip(docs, metas, dists):
        score = 1.0 - float(dist if dist is not None else 1.0)
        if score < min_score:
            continue
        hits.append({"text": doc, "metadata": md or {}, "score": score})
    return hits