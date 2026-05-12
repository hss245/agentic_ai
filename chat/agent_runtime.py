from __future__ import annotations
import logging
from typing import Any, Dict, List, Tuple
from agents.models import Agent, AgentUsage
from llm.agent_client import agent_chat
from llm.prompts import build_agent_system_prompt, build_session_system_prompt
from vectorstore.client import has_any, query_many
from .retrieval import expand_query

logger = logging.getLogger(__name__)

FALLBACK = "I don't have information on this in the indexed sources."

def _format_context(hits: List[Dict[str, Any]]) -> str:
    if not hits:
        return ""
    lines = []
    for i, h in enumerate(hits, start=1):
        md = h.get("metadata") or {}
        src = md.get("source", "unknown")
        loc_bits = []
        for k in ("page", "slide", "row_number", "sheet"):
            if k in md and md[k] not in (None, ""):
                loc_bits.append(f"{k}={md[k]}")
        loc = ", ".join(loc_bits)
        header = f"[{i}] source={src}" + (f"; {loc}" if loc else "")
        lines.append(f"{header}\n{h['text']}")
    return "\n\n---\n\n".join(lines)

def _citations_from_hits(hits):
    return [
        {
            "source": (h.get("metadata") or {}).get("source"),
            "page":   (h.get("metadata") or {}).get("page"),
            "slide":  (h.get("metadata") or {}).get("slide"),
            "row":    (h.get("metadata") or {}).get("row_number"),
            "type":   (h.get("metadata") or {}).get("type"),
            "score":  round(float(h.get("score", 0.0)), 3),
        }
        for h in hits
    ]

def _retrieve(collection_name: str, query_text: str) -> List[Dict[str, Any]]:
    if not collection_name or not has_any(collection_name):
        return []
    try:
        queries = expand_query(query_text)
    except Exception:
        logger.exception("query expansion failed; falling back to original only")
        queries = [query_text]
    if not queries:
        return []
    try:
        hits = query_many(collection_name, queries) or []
    except Exception:
        logger.exception("vectorstore multi-query failed")
        hits = []
    logger.info(
        "retrieval: coll=%s queries=%d hits=%d top_score=%.3f",
        collection_name, len(queries), len(hits),
        hits[0]["score"] if hits else 0.0,
    )
    return hits

def run_agent(agent: Agent, query_text: str, user=None, invocation_type: str = AgentUsage.INVOCATION_DIRECT) -> Tuple[str, List[Dict[str, Any]]]:
    AgentUsage.objects.create(agent=agent, user=user, invocation_type=invocation_type)
    hits = _retrieve(agent.collection_name, query_text)
    system = build_agent_system_prompt(agent_name=agent.name, admin_prompt=agent.system_prompt, context=_format_context(hits),)
    try:
        answer = agent_chat(prompt=query_text, system=system, temperature=0.2)
    except Exception:
        logger.exception("Agent %s LLM call failed", agent.name)
        return FALLBACK, []
    return answer, _citations_from_hits(hits)

def run_session(collection_name: str, query_text: str) -> Tuple[str, List[Dict[str, Any]]]:
    hits = _retrieve(collection_name, query_text)
    system = build_session_system_prompt(context=_format_context(hits))
    try:
        answer = agent_chat(prompt=query_text, system=system, temperature=0.2)
    except Exception:
        logger.exception("Session LLM call failed")
        return FALLBACK, []
    return answer, _citations_from_hits(hits)