"""
utils/llm.py — Unified LLM caller.
Tries Claude API first; falls back to local Ollama if unavailable.
"""
import json
import re
import config


def call_llm(system_prompt: str, user_prompt: str, max_tokens: int = 1000) -> str:
    """
    Call an LLM. Returns the raw text response.
    Priority: Claude API → Ollama → raises RuntimeError
    """
    if config.ANTHROPIC_API_KEY and not config.USE_OLLAMA:
        return _call_claude(system_prompt, user_prompt, max_tokens)
    elif config.USE_OLLAMA:
        return _call_ollama(system_prompt, user_prompt)
    else:
        raise RuntimeError(
            "No LLM configured. Set ANTHROPIC_API_KEY or USE_OLLAMA=1 in your .env file."
        )


def call_llm_json(system_prompt: str, user_prompt: str, max_tokens: int = 2000) -> dict:
    """
    Call LLM and parse response as JSON.
    Strips markdown code fences automatically.
    """
    raw = call_llm(system_prompt, user_prompt, max_tokens)
    return _parse_json(raw)


def _call_claude(system_prompt: str, user_prompt: str, max_tokens: int) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    message = client.messages.create(
        model="claude-haiku-4-5",   # cheapest + fastest
        max_tokens=max_tokens,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}]
    )
    return message.content[0].text


def _call_ollama(system_prompt: str, user_prompt: str) -> str:
    import requests
    full_prompt = f"SYSTEM:\n{system_prompt}\n\nUSER:\n{user_prompt}"
    resp = requests.post(
        f"{config.OLLAMA_BASE_URL}/api/generate",
        json={"model": config.OLLAMA_MODEL, "prompt": full_prompt, "stream": False},
        timeout=120
    )
    resp.raise_for_status()
    return resp.json()["response"]


def _parse_json(raw: str) -> dict:
    """Strip markdown fences and parse JSON."""
    text = raw.strip()
    # Remove ```json ... ``` or ``` ... ```
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        # Try to find a JSON object/array within the response
        match = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
        if match:
            return json.loads(match.group(1))
        raise ValueError(f"Could not parse LLM response as JSON.\nRaw: {raw[:300]}\nError: {e}")
