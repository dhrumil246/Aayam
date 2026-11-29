"""The only door to a model. Owner: Dhrumil.

Every call is cached (for offline replay), costed (runs/costs.jsonl) and
capped per pair (FACTORY_PAIR_BUDGET_USD). FACTORY_OFFLINE=1 serves from the
cache only and never reaches a provider.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def _load_dotenv(path: Path = PROMPTS.parent / ".env") -> None:
    """KEY=VALUE lines from the repo's .env (gitignored); variables already set in the shell win."""
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() and not key.lstrip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


if "pytest" not in sys.modules:  # unit tests stay independent of a developer's local .env
    _load_dotenv()
DEFAULT_MODEL = "claude-opus-5-5"

# USD per 1M tokens (input, output). Unknown models are priced as the default
# (the most expensive listed) so the budget cap errs on the safe side.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "openai/gpt-oss-120b": (0.15, 0.60),  # Groq, checked 29 Nov 2026
    "openai/gpt-oss-20b": (0.075, 0.30),
}

# Roles listed in FACTORY_ROLES_GROQ (small, ticket-only prompts) go to Groq with
# FACTORY_GROQ_API_KEY / FACTORY_GROQ_MODEL; every other role uses FACTORY_PROVIDER.
GROQ_MODEL = "openai/gpt-oss-120b"

# Providers spoken to over the OpenAI-compatible chat API with stdlib HTTP (no SDK).
# FACTORY_BASE_URL overrides the URL, e.g. Gemini's
# https://generativelanguage.googleapis.com/v1beta/openai for "openai-compatible".
OPENAI_COMPATIBLE = {"groq": "https://api.groq.com/openai/v1", "openai-compatible": None}
RATE_LIMIT_RETRIES = 5


class OfflineCacheMiss(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


def _runs() -> Path:
    return Path(os.environ.get("FACTORY_RUNS", "runs"))


def _usd(model: str, in_tokens: int, out_tokens: int) -> float:
    # Unknown Anthropic models are priced as the default; other providers' unknown
    # models are free-tier by assumption and cost 0.
    is_anthropic = os.environ.get("FACTORY_PROVIDER", "anthropic") == "anthropic"
    pin, pout = PRICES.get(model) or (PRICES[DEFAULT_MODEL] if is_anthropic else (0.0, 0.0))
    return (in_tokens * pin + out_tokens * pout) / 1_000_000


def _spent(pair_id: str) -> float:
    path = _runs() / "costs.jsonl"
    if not path.exists():
        return 0.0
    rows = (json.loads(line) for line in path.read_text().splitlines() if line)
    return sum(r["usd"] for r in rows if r["pair_id"] == pair_id)


def _groq_roles() -> set[str]:
    return {r.strip() for r in os.environ.get("FACTORY_ROLES_GROQ", "").split(",") if r.strip()}


def _call(prompt: str, model: str, groq: bool = False) -> tuple[str, int, int]:
    """Provider call. Returns (text, input_tokens, output_tokens)."""
    if groq:
        return _call_openai_compatible(prompt, model, OPENAI_COMPATIBLE["groq"],
                                       os.environ.get("FACTORY_GROQ_API_KEY", ""))
    provider = os.environ.get("FACTORY_PROVIDER", "anthropic")
    if provider in OPENAI_COMPATIBLE:
        return _call_openai_compatible(prompt, model, os.environ.get("FACTORY_BASE_URL") or OPENAI_COMPATIBLE[provider])
    if provider != "anthropic":
        raise NotImplementedError(f"provider {provider!r} not wired yet; add it here only")
    import anthropic

    client = anthropic.Anthropic(api_key=os.environ.get("FACTORY_API_KEY") or None)
    # Current models reject temperature/top_p, so none are sent. Server-side
    # fallback re-runs a refused request on a fallback model in the same call.
    resp = client.beta.messages.create(
        model=model,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"model refused: {getattr(resp.stop_details, 'category', None)}")
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, resp.usage.input_tokens, resp.usage.output_tokens


def _call_openai_compatible(prompt: str, model: str, base: str | None,
                            api_key: str | None = None) -> tuple[str, int, int]:
    """POST /chat/completions; on HTTP 429/503 or a hung connection, wait (Retry-After, else backoff) and retry."""
    if not base:
        raise RuntimeError("set FACTORY_BASE_URL for FACTORY_PROVIDER=openai-compatible")
    body: dict = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if effort := os.environ.get("FACTORY_REASONING_EFFORT"):  # e.g. "low": reasoning models can think forever
        body["reasoning_effort"] = effort
    req = urllib.request.Request(
        f"{base.rstrip('/')}/chat/completions", method="POST",
        data=json.dumps(body).encode(),
        # A non-default User-Agent: some providers' CDNs block urllib's.
        headers={"Authorization": f"Bearer {api_key if api_key is not None else os.environ.get('FACTORY_API_KEY', '')}",
                 "Content-Type": "application/json", "User-Agent": "aayam-factory"})
    for attempt in range(RATE_LIMIT_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or attempt == RATE_LIMIT_RETRIES:  # rate limit or overloaded
                raise RuntimeError(f"{base} returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}") from e
            time.sleep(float(e.headers.get("retry-after") or 5 * 2 ** attempt))
        except (TimeoutError, urllib.error.URLError) as e:  # hung or dropped connection: transient
            if attempt == RATE_LIMIT_RETRIES:
                raise RuntimeError(f"{base} did not answer after {attempt + 1} tries: {e}") from e
            time.sleep(5 * 2 ** attempt)
    choice, usage = data["choices"][0], data.get("usage") or {}
    text = choice["message"].get("content") or ""
    if not text.strip():  # raised, not returned, so an empty reply is never cached as an answer
        raise RuntimeError(f"{model} returned an empty reply (finish_reason={choice.get('finish_reason')!r}); "
                           "for reasoning models try FACTORY_REASONING_EFFORT=low")
    return text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)


def llm(prompt: str, *, role: str, model: str | None = None, pair_id: str | None = None,
        temperature: float = 0.0) -> str:
    """`temperature` only separates cache entries; it is never sent to the provider.
    An explicit `model` is never routed to Groq (the solver and sensitivity compare named models)."""
    groq = model is None and role in _groq_roles()
    if groq:
        model = os.environ.get("FACTORY_GROQ_MODEL", GROQ_MODEL)
    model = model or os.environ.get("FACTORY_MODEL_DEFAULT", DEFAULT_MODEL)
    key = hashlib.sha256(f"{model}\n{temperature}\n{prompt}".encode()).hexdigest()
    cached = _runs() / "llm_cache" / f"{key}.json"
    if cached.exists():
        return json.loads(cached.read_text())["text"]
    if os.environ.get("FACTORY_OFFLINE") == "1":
        raise OfflineCacheMiss(f"no cached response for role={role!r} pair={pair_id!r} model={model!r}")

    budget = float(os.environ.get("FACTORY_PAIR_BUDGET_USD", "5"))
    if pair_id is not None and _spent(pair_id) >= budget:
        raise BudgetExceeded(f"pair {pair_id!r} reached ${budget:.2f}")

    text, tin, tout = _call(prompt, model, groq=True) if groq else _call(prompt, model)
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps({"model": model, "role": role, "text": text}))
    with (_runs() / "costs.jsonl").open("a") as f:
        f.write(json.dumps({"ts": time.time(), "role": role, "model": model, "pair_id": pair_id,
                            "in_tokens": tin, "out_tokens": tout, "usd": _usd(model, tin, tout)}) + "\n")
    return text


def _parse_json(text: str):
    m = re.search(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    return json.loads(m.group(1) if m else text)


def llm_json(prompt: str, *, role: str, model: str | None = None, pair_id: str | None = None):
    text = llm(prompt, role=role, model=model, pair_id=pair_id)
    try:
        return _parse_json(text)
    except json.JSONDecodeError as e:
        retry = f"{prompt}\n\nYour previous reply was not valid JSON ({e}). Reply with JSON only."
        return _parse_json(llm(retry, role=role, model=model, pair_id=pair_id))


def load_prompt(area: str, name: str, **vars) -> str:
    return (PROMPTS / area / f"{name}.md").read_text().format_map(vars)
