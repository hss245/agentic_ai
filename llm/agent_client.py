from __future__ import annotations
from typing import List, Optional, Dict
import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)

def agent_chat(prompt: str, system: str = "", temperature: float = 0.0, messages: Optional[List[Dict[str, str]]] = None, model: Optional[str] = None, timeout: int = 180) -> str:
    api_key = settings.AGENT_API_KEY
    api_url = settings.AGENT_API_URL
    if not api_key:
        raise RuntimeError("AGENT_API_KEY not configured.")
    if messages is None:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {"messages": messages, "temperature": temperature}
    try:
        resp = requests.post(api_url, headers=headers, json=payload, timeout=timeout)
    except requests.RequestException as exc:
        raise RuntimeError("Agent request failed (network)") from exc
    if resp.status_code != 200:
        raise RuntimeError(f"Agent API error {resp.status_code}: {resp.text}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise RuntimeError(f"Non-JSON response from provider: {resp.text}") from exc
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected response schema: {data}") from exc