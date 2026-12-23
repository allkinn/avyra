from __future__ import annotations

import json
import os
import re
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()


class LLMError(RuntimeError):
    pass


def llm_configured() -> bool:
    return bool(os.getenv("LLM_API_KEY") and os.getenv("LLM_MODEL"))


def chat_json(system_prompt: str, user_prompt: str, temperature: float = 0.1) -> dict[str, Any]:
    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    if not api_key or not model:
        raise LLMError("LLM_API_KEY dan LLM_MODEL belum dikonfigurasi.")

    payload = {
        "model": model,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    response = requests.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=120)
    # Some OpenAI-compatible providers do not implement JSON response_format.
    if response.status_code == 400 and "response_format" in response.text.lower():
        payload.pop("response_format", None)
        response = requests.post(f"{base_url}/chat/completions", headers=headers, json=payload, timeout=120)
    if not response.ok:
        raise LLMError(f"LLM endpoint error {response.status_code}: {response.text[:500]}")
    payload = response.json()
    content = payload["choices"][0]["message"]["content"]
    if not isinstance(content, str):
        raise LLMError("Respons LLM tidak berupa teks JSON.")
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.S)
        if not match:
            raise LLMError("Respons LLM tidak berisi JSON valid.")
        return json.loads(match.group(0))
