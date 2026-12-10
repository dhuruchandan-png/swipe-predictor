"""Shared plumbing for the advanced layers.

  * llm_json   - one structured model call: cached in memory by sha256(model+prompt+input) (never on disk: scripts stay private),
                 validated in Python, retried once on a bad/invalid answer, then raises LayerError.
  * parallel   - run independent calls at once (ThreadPoolExecutor).
  * run_layer  - run a layer with a timeout; any failure is logged, recorded in `layers[name]` and the base result is kept.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import logging
import threading
import time
from collections.abc import Callable

from . import llm

log = logging.getLogger("swipe.layers")
_cache: dict[str, dict] = {}
_lock = threading.Lock()


class LayerError(RuntimeError):
    pass


def cache_key(provider: str, system: str, user: str, extra: str = "") -> str:
    model = {"claude": llm.config()["claude_model"], "claude_fast": llm.config()["claude_fast_model"],
             "gemini": llm.config()["gemini_model"]}.get(provider, provider)
    return hashlib.sha256("\x1f".join([model, system, user, extra]).encode("utf-8")).hexdigest()


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def cached(provider: str, system: str, user: str, extra: str, fn: Callable[[], dict]) -> dict:
    """Memory-only cache for any model call (judge runs, rewrites): key = sha256(model + prompt + input)."""
    key = cache_key(provider, system, user, extra)
    with _lock:
        if key in _cache:
            return _cache[key]
    out = fn()
    with _lock:
        _cache[key] = out
    return out


def llm_json(provider: str, system: str, user: str, schema: dict, validate: Callable[[dict], dict], name: str = "layer",
             temperature: float | None = 0.0, max_tokens: int = 6000) -> dict:
    """Structured call. `validate` returns the cleaned dict or raises ValueError. One retry, then LayerError."""
    key = cache_key(provider, system, user, f"{temperature}")
    with _lock:
        if key in _cache:
            return _cache[key]
    last = ""
    for attempt in range(2):
        try:
            raw = llm.call_json(provider, system, user + (f"\n\nYour previous answer was rejected: {last}. Return valid JSON only." if last else ""),
                                schema, name=name, max_tokens=max_tokens, temperature=temperature)
            out = validate(raw)
            with _lock:
                _cache[key] = out
            return out
        except Exception as e:  # noqa: BLE001 - logged, retried once, then surfaced
            last = str(e)[:200]
            log.warning("layer %s attempt %d failed: %s", name, attempt + 1, last)
    raise LayerError(f"{name}: {last}")


def parallel(fns: list[Callable[[], object]], workers: int = 8, timeout: float | None = None) -> list[object]:
    """Run callables concurrently; each result is the value or the Exception it raised (never silently dropped)."""
    out: list[object] = [None] * len(fns)
    with cf.ThreadPoolExecutor(max_workers=max(1, min(workers, len(fns) or 1))) as ex:
        futs = {ex.submit(f): i for i, f in enumerate(fns)}
        try:
            for fut in cf.as_completed(futs, timeout=timeout):
                i = futs[fut]
                try:
                    out[i] = fut.result()
                except Exception as e:  # noqa: BLE001
                    out[i] = e
        except cf.TimeoutError:
            for fut, i in futs.items():
                if not fut.done():
                    out[i] = TimeoutError("timed out")
    return out


def run_layer(layers: dict, name: str, fn: Callable[[], object], timeout: float = 45.0):
    """Run one layer. Records {ok, skipped, error, seconds} in layers[name]; returns the value or None. Never raises."""
    t0 = time.time()
    ex = cf.ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(fn)
    try:
        val = fut.result(timeout=timeout)
        layers[name] = {"ok": True, "skipped": False, "error": None, "seconds": round(time.time() - t0, 1)}
        if isinstance(val, dict) and val.get("_skipped"):
            layers[name].update(ok=False, skipped=True, error=val["_skipped"])
            return None
        return val
    except cf.TimeoutError:
        msg = f"timed out after {timeout:.0f}s"
    except Exception as e:  # noqa: BLE001
        msg = str(e)[:300]
    log.warning("layer %s unavailable: %s", name, msg)
    layers[name] = {"ok": False, "skipped": False, "error": msg, "seconds": round(time.time() - t0, 1)}
    return None
    # note: a timed-out worker thread is left to finish in the background; its result is discarded
