from __future__ import annotations
import json
import logging
import re
from typing import Any, Dict, List, Tuple
from agents.models import Agent, AgentUsage
from llm.agent_client import agent_chat
from llm.prompts import (ORCHESTRATOR_ROUTER_PROMPT, ORCHESTRATOR_SYNTHESIS_PROMPT, ORCHESTRATOR_VALIDATION_PROMPT
from vectorstore.client import has_any, query as vs_query
from .agent_runtime import FALLBACK, _format_context, run_agent
logger = logging.getLogger(__name__)
FALLBACK_MESSAGE = FALLBACK

def _is_fallback(text: str) -> bool:
    if not text:
        return True
    stripped = text.strip().lower()
    if not stripped:
        return True
    if stripped.rstrip(".") == "none":
        return True
    return "i don't have information on this in the indexed sources" in stripped

def _assigned_agents(user) -> List[Agent]:
    return list(Agent.objects.filter(assignments__user=user).distinct())

def _agent_catalog(agents: List[Agent]) -> str:
    if not agents:
        return "(no specialists available)"
    blocks = []
    for a in agents:
        role = (a.system_prompt or "").strip() or "(no role description provided)"
        blocks.append(
            f"Name: {a.name}\n"
            f"Product owner: {a.product_owner}\n"
            f"Role:\n{role}\n"
            "---"
        )
    return "\n".join(blocks)

def _safe_json_extract(raw: str) -> Dict[str, Any]:
    try:
        return json.loads(raw)
    except Exception:
        pass
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return {}

def _route(query_text: str, agents: List[Agent]) -> Dict[str, Any]:
    if not agents:
        return {"agents": [], "validator": None, "rationale": "no specialists"}
    prompt = ORCHESTRATOR_ROUTER_PROMPT.format(agent_catalog=_agent_catalog(agents), query=query_text)
    try:
        raw = agent_chat(prompt=prompt, system="You are a routing function. You output only strict JSON.", temperature=0.0)
    except Exception:
        logger.exception("Orchestrator routing failed")
        return {"agents": [a.name for a in agents], "validator": None}
    parsed = _safe_json_extract(raw)
    return {"agents" : parsed.get("agents") or [], "validator" : parsed.get("validator") if parsed.get("validator") else None, "rationale" : parsed.get("rationale", "")}

def _resolve(names, agents: List[Agent]) -> List[Agent]:
    by_name = {a.name.lower(): a for a in agents}
    out = []
    for n in names or []:
        if not n:
            continue
        a = by_name.get(str(n).strip().lower())
        if a and a not in out:
            out.append(a)
    return out

def _synthesise(query_text: str, results: List[Tuple[str, str]]) -> str:
    rendered = "\n\n".join(f"### {name}\n{ans}" for name, ans in results)
    prompt = ORCHESTRATOR_SYNTHESIS_PROMPT.format(query=query_text, specialist_answers=rendered)
    try:
        return agent_chat(prompt=prompt, system="", temperature=0.2)
    except Exception:
        logger.exception("Synthesis failed")
        kept = [f"**{n}**: {a}" for n, a in results if a and not _is_fallback(a)]
        return "\n\n".join(kept) if kept else FALLBACK_MESSAGE

def _validate(validator: Agent, query_text: str, candidate: str, user) -> str:
    AgentUsage.objects.create(agent=validator, user=user, invocation_type=AgentUsage.INVOCATION_VALIDATOR)
    if not has_any(validator.collection_name):
        return FALLBACK_MESSAGE
    hits = vs_query(validator.collection_name, query_text)
    if not hits:
        return FALLBACK_MESSAGE
    prompt = ORCHESTRATOR_VALIDATION_PROMPT.format(validator_name=validator.name, query=query_text, candidate=candidate, context=_format_context(hits))
    try:
        return agent_chat(prompt=prompt, system="", temperature=0.0)
    except Exception:
        logger.exception("Validator %s failed", validator.name)
        return FALLBACK_MESSAGE

def run_general(user, query_text: str) -> Dict[str, Any]:
    agents = _assigned_agents(user)
    routing = _route(query_text, agents)
    chosen = _resolve(routing["agents"], agents)
    specialist_records = []
    results: List[Tuple[str, str]] = []
    for agent in chosen:
        answer, citations = run_agent(agent, query_text, user=user, invocation_type=AgentUsage.INVOCATION_ORCHESTRATED)
        specialist_records.append({"agent": agent.name, "answer": answer, "citations": citations})
        results.append((agent.name, answer))
    if not results or all(_is_fallback(a) for _, a in results):
        return {"answer": FALLBACK_MESSAGE, "routing": routing, "specialists": specialist_records, "validator": None}
    combined = _synthesise(query_text, results)
    if _is_fallback(combined):
        combined = FALLBACK_MESSAGE
    validator_record = None
    validator_agent = _resolve([routing.get("validator")], agents)
    if validator_agent:
        v = validator_agent[0]
        v_answer = _validate(v, query_text, combined, user)
        validator_record = {"agent": v.name, "answer": v_answer}
        if not _is_fallback(v_answer):
            combined = v_answer
    return {"answer": combined, "routing": routing, "specialists": specialist_records, "validator": validator_record}