from __future__ import annotations
import logging
import re
from typing import List
from llm.agent_client import agent_chat
logger = logging.getLogger(__name__)

_EXPANSION_SYSTEM = (
    "You rewrite a short user query into 2 alternative phrasings that mean "
    "the same thing but use different, domain-appropriate vocabulary. "
    "Output ONLY the two rewrites as two separate lines, no numbering, no "
    "quotes, no commentary. Each rewrite must be a complete query on its own.")

def _is_trivial(query_text: str) -> bool:
    q = query_text.strip().lower()
    if len(q) <= 3:
        return True
    if q in {"hi", "hii", "hello", "hey", "hola", "yo", "ok", "okay", "thanks", "thank you", "bye", "goodbye", "sup", "good morning", "good evening", "good afternoon", "who are you", "what can you do",}:
        return True
    if not re.search(r"[a-zA-Z]", q):
        return True
    return False

def expand_query(query_text: str, max_rewrites: int = 2) -> List[str]:
    original = (query_text or "").strip()
    if not original or _is_trivial(original):
        return [original] if original else []
    try:
        raw = agent_chat(prompt=original, system=_EXPANSION_SYSTEM, temperature=0.3)
    except Exception:
        logger.exception("query expansion LLM call failed")
        return [original]
    rewrites: List[str] = []
    for line in (raw or "").splitlines():
        s = line.strip()
        if not s:
            continue
        s = re.sub(r"^(?:\d+\.\s*|-\s*|\*\s*|•\s*)", "", s).strip()
        s = s.strip('"\u201c\u201d\'')
        if s and s.lower() != original.lower():
            rewrites.append(s)
        if len(rewrites) >= max_rewrites:
            break
    return [original] + rewrites