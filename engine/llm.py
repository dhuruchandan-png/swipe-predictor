"""Thin, failure-tolerant LLM layer.

Every call returns parsed JSON or raises LLMError. Callers always have an offline
fallback, so the demo keeps working if a key is missing, the network drops or a
model is renamed.

Claude: JSON-schema structured outputs (output_config.format), then forced tool use,
then "JSON in text" — whichever the installed SDK / model accepts.
Gemini: response_mime_type=application/json (+ JSON schema when supported).
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time

try:  # streamlit secrets are optional (CLI / tests run without them)
    import streamlit as st
except Exception:  # pragma: no cover
    st = None


log = logging.getLogger("swipe.llm")


class LLMError(RuntimeError):
    pass


_local = threading.local()


def set_session_keys(keys: dict | None) -> None:
    """Keys typed into the sidebar live only in this browser session's script thread (never in os.environ)."""
    _local.keys = {k: v for k, v in (keys or {}).items() if v}


def _secret(name: str, default: str = "") -> str:
    val = getattr(_local, "keys", {}).get(name, "") or os.environ.get(name, "")
    if not val and st is not None:
        try:
            val = st.secrets.get(name, "")  # type: ignore[attr-defined]
        except Exception:
            val = ""
    return (val or default).strip()


def config() -> dict:
    return {
        "anthropic_key": _secret("ANTHROPIC_API_KEY"),
        "claude_model": _secret("CLAUDE_MODEL", "claude-sonnet-5-5"),
        "claude_fast_model": _secret("CLAUDE_FAST_MODEL", "claude-haiku-5-5"),
        "gemini_key": _secret("GEMINI_API_KEY") or _secret("GOOGLE_API_KEY"),
        "gemini_model": _secret("GEMINI_MODEL", "gemini-flash-latest"),
    }


def available_providers() -> dict:
    c = config()
    return {
        "claude": bool(c["anthropic_key"]),
        "claude_fast": bool(c["anthropic_key"]),
        "gemini": bool(c["gemini_key"]),
    }


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


# --------------------------------------------------------------------------- Claude
def _claude_client():
    import anthropic  # local import keeps offline mode light

    key = config()["anthropic_key"]
    if not key:
        raise LLMError("No ANTHROPIC_API_KEY set")
    return anthropic.Anthropic(api_key=key, timeout=90.0, max_retries=1)


def _claude_call(model: str, system: str, user: str, schema: dict, name: str,
                 max_tokens: int, temperature: float | None) -> dict:
    client = _claude_client()
    base = dict(model=model, max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": user}])
    if temperature is not None:
        base["temperature"] = temperature
    errors = []

    # 1) structured outputs
    try:
        try:
            r = client.messages.create(**base, output_config={"format": {"type": "json_schema", "schema": schema}})
        except TypeError:
            r = client.messages.create(**base, extra_body={"output_config": {"format": {"type": "json_schema", "schema": schema}}})
        if getattr(r, "stop_reason", "") == "max_tokens":
            raise LLMError("Response hit max_tokens")
        txt = "".join(getattr(b, "text", "") for b in r.content)
        return _extract_json(txt)
    except Exception as e:  # noqa: BLE001
        errors.append(f"structured: {e}")
        if any(k in str(e).lower() for k in ("401", "authentication", "invalid x-api-key", "permission")):
            raise LLMError(f"Claude auth failed: {str(e)[:160]}")
        if "temperature" in str(e).lower() and temperature is not None:
            return _claude_call(model, system, user, schema, name, max_tokens, None)

    # 2) forced tool use
    try:
        r = client.messages.create(
            **base,
            tools=[{"name": name, "description": f"Return the {name} result.", "input_schema": schema}],
            tool_choice={"type": "tool", "name": name},
        )
        for b in r.content:
            if getattr(b, "type", "") == "tool_use":
                return dict(b.input)
        raise LLMError("No tool_use block")
    except Exception as e:  # noqa: BLE001
        errors.append(f"tool: {e}")

    # 3) plain JSON in text
    try:
        r = client.messages.create(**{**base, "messages": [{"role": "user", "content": user + "\n\nReturn ONLY valid JSON matching this schema:\n" + json.dumps(schema)}]})
        txt = "".join(getattr(b, "text", "") for b in r.content)
        return _extract_json(txt)
    except Exception as e:  # noqa: BLE001
        errors.append(f"text: {e}")
    raise LLMError(" | ".join(errors)[:600])


# --------------------------------------------------------------------------- Gemini
def _strip_for_gemini(schema):
    if isinstance(schema, dict):
        return {k: _strip_for_gemini(v) for k, v in schema.items() if k not in ("additionalProperties",)}
    if isinstance(schema, list):
        return [_strip_for_gemini(x) for x in schema]
    return schema


GEMINI_FALLBACK = "gemini-flash-latest"
_dead_gemini_models: set[str] = set()


def _discover_gemini_models(client) -> list[str]:
    """Models this key can actually call (generateContent), Flash first, so a retired or unavailable ID never needs a secrets edit."""
    try:
        names = [m.name.removeprefix("models/") for m in client.models.list() if "generateContent" in (m.supported_actions or [])]
    except Exception as e:  # noqa: BLE001
        log.warning("Gemini model discovery failed: %s", str(e)[:120])
        return []
    names = [n for n in names if n.startswith("gemini") and not any(x in n for x in ("image", "tts", "embed", "live", "audio", "robotics", "computer"))]
    return sorted(names, key=lambda n: ("flash" not in n, "lite" in n, "preview" in n or "exp" in n, n))


def _gemini_generate(client, contents, gen_config):
    """Try the configured model, then the alias, then whatever the key can list. Only a 404 NOT_FOUND moves on to the next;
    dead models are remembered for the session. Other errors (bad key, quota) surface immediately."""
    tried = list(dict.fromkeys([config()["gemini_model"], GEMINI_FALLBACK]))
    discovered = False
    while True:
        for model in tried:
            if model in _dead_gemini_models:
                continue
            try:
                return client.models.generate_content(model=model, contents=contents, config=gen_config)
            except Exception as e:  # noqa: BLE001
                if "NOT_FOUND" not in str(e) and "404" not in str(e):
                    raise
                _dead_gemini_models.add(model)
                log.warning("Gemini model %s unavailable (%s); trying the next one", model, str(e)[:120])
        if discovered:
            raise LLMError("No Gemini model available to this key. Tried: " + ", ".join(tried))
        discovered = True
        tried = [m for m in _discover_gemini_models(client) if m not in _dead_gemini_models][:4]
        if not tried:
            raise LLMError("No Gemini model available to this key (model list empty or unreadable)")


_blocked_until = 0.0      # circuit breaker: after a quota/overload failure, skip Gemini for a while so every call falls back at once instead of waiting
BLOCK_SECONDS = 60.0


def _transient(e: Exception) -> bool:
    s = str(e)
    return any(x in s for x in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "500 INTERNAL"))


def _gemini_retrying(client, contents, gen_config, waits=(2.0, 6.0)):
    """Rate limits (429) and overload (503) are about load, not the request: wait and retry the same call a couple of times."""
    for w in (*waits, None):
        try:
            return _gemini_generate(client, contents, gen_config)
        except Exception as e:  # noqa: BLE001
            if w is None or not _transient(e):
                raise
            if "quota" in str(e).lower() and "exceeded" in str(e).lower():     # a quota is not cleared by waiting seconds
                raise
            log.warning("Gemini busy (%s); retrying in %.0fs", str(e)[:60], w)
            time.sleep(w)


def _gemini_call(system: str, user: str, schema: dict, temperature: float = 0.0) -> dict:
    c = config()
    if not c["gemini_key"]:
        raise LLMError("No GEMINI_API_KEY set")
    global _blocked_until
    if time.time() < _blocked_until:
        raise LLMError("Gemini is paused for a minute after hitting its quota; the rule judge is used meanwhile.")
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=c["gemini_key"])
    errors = []
    attempts = [(s, True) for s in ("json_schema", "schema", None)] + [(s, False) for s in ("json_schema", "schema", None)]
    for use_schema, think_low in attempts:        # first pass asks for minimal thinking (3-10s -> ~2s per call); if the model rejects that, retry without
        try:
            kwargs = dict(system_instruction=system, temperature=temperature, response_mime_type="application/json")
            if think_low:
                kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
            if use_schema == "json_schema":
                kwargs["response_json_schema"] = schema
            elif use_schema == "schema":
                kwargs["response_schema"] = _strip_for_gemini(schema)
            prompt = user if use_schema else user + "\n\nReturn ONLY JSON matching:\n" + json.dumps(schema)
            r = _gemini_retrying(client, prompt, types.GenerateContentConfig(**kwargs))
            return _extract_json(r.text)
        except Exception as e:  # noqa: BLE001
            errors.append(str(e)[:200])
            if _transient(e):          # still rate limited / overloaded after waiting: another schema variant will not help
                _blocked_until = time.time() + BLOCK_SECONDS
                break
    raise LLMError("Gemini: " + " | ".join(errors))


# --------------------------------------------------------------------------- public
def call_json(provider: str, system: str, user: str, schema: dict, name: str = "result",
              max_tokens: int = 8000, temperature: float | None = 0.0) -> dict:
    c = config()
    t0 = time.time()
    if provider == "claude":
        out = _claude_call(c["claude_model"], system, user, schema, name, max_tokens, temperature)
    elif provider == "claude_fast":
        out = _claude_call(c["claude_fast_model"], system, user, schema, name, max_tokens, temperature)
    elif provider == "gemini":
        out = _gemini_call(system, user, schema, temperature or 0.0)
    else:
        raise LLMError(f"Unknown provider {provider}")
    out["_latency_s"] = round(time.time() - t0, 1)
    return out


def chat(system: str, messages: list[dict], max_tokens: int = 900) -> str:
    """Free-text chat (Script Doctor). Claude first, Gemini second."""
    c = config()
    if c["anthropic_key"]:
        client = _claude_client()
        r = client.messages.create(model=c["claude_model"], max_tokens=max_tokens, system=system, messages=messages)
        return "".join(getattr(b, "text", "") for b in r.content)
    if c["gemini_key"]:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=c["gemini_key"])
        convo = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages)
        r = _gemini_generate(client, convo, types.GenerateContentConfig(system_instruction=system))
        return r.text
    raise LLMError("No LLM key configured")
