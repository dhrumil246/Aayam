"""The only door to a model. Owner: Dhrumil.

Every call is cached (for offline replay), costed (runs/costs.jsonl) and
capped per pair (FACTORY_PAIR_BUDGET_USD). FACTORY_OFFLINE=1 serves from the
cache only and never reaches a provider.
"""
from __future__ import annotations

import hashlib
import json
import os
import contextvars
import re
import ssl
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
    "anthropic/claude-haiku-5.5": (0.106, 0.53),  # OpenRouter incl. its 5.5% card fee, checked 30 Nov 2026
}

# Second providers for chosen roles: roles listed in FACTORY_ROLES_<NAME> go to that
# provider with FACTORY_<NAME>_API_KEY / FACTORY_<NAME>_MODEL; every other role uses
# FACTORY_PROVIDER. Groq takes small ticket-only prompts; OpenRouter (paid credits) only
# the patch-writing roles the free models fail at.
ROUTES = {"groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
          "openrouter": ("https://openrouter.ai/api/v1", "anthropic/claude-haiku-5.5")}

# Set by llm_json around its llm() call. A flag rather than an argument, so tests
# that replace llm() with a fake of the old signature keep working.
_JSON_MODE = contextvars.ContextVar("json_mode", default=False)

# Providers spoken to over the OpenAI-compatible chat API with stdlib HTTP (no SDK).
# FACTORY_BASE_URL overrides the URL, e.g. Gemini's
# https://generativelanguage.googleapis.com/v1beta/openai for "openai-compatible".
OPENAI_COMPATIBLE = {"groq": ROUTES["groq"][0], "openai-compatible": None}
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


def _route(role: str) -> str | None:
    for name in ROUTES:
        if role in {r.strip() for r in os.environ.get(f"FACTORY_ROLES_{name.upper()}", "").split(",")}:
            return name
    return None


def _call(prompt: str, model: str, route: str | None = None) -> tuple[str, int, int]:
    """Provider call. Returns (text, input_tokens, output_tokens).
    Inside llm_json, OpenAI-compatible providers are asked for guaranteed-valid JSON."""
    json_mode = _JSON_MODE.get()
    if route:
        return _call_openai_compatible(prompt, model, ROUTES[route][0],
                                       os.environ.get(f"FACTORY_{route.upper()}_API_KEY", ""), json_mode)
    provider = os.environ.get("FACTORY_PROVIDER", "anthropic")
    if provider in OPENAI_COMPATIBLE:
        return _call_openai_compatible(prompt, model, os.environ.get("FACTORY_BASE_URL") or OPENAI_COMPATIBLE[provider],
                                       json_mode=json_mode, effort=os.environ.get("FACTORY_REASONING_EFFORT"))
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
                            api_key: str | None = None, json_mode: bool = False,
                            effort: str | None = None) -> tuple[str, int, int]:
    """POST /chat/completions; on HTTP 429/503 or a hung connection, wait (Retry-After, else backoff) and retry.
    `effort` is passed for the default provider only: on a routed, possibly paid, model it could turn on billed thinking."""
    if not base:
        raise RuntimeError("set FACTORY_BASE_URL for FACTORY_PROVIDER=openai-compatible")
    body: dict = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if effort:  # e.g. "low": reasoning models can think forever
        body["reasoning_effort"] = effort
    if json_mode:  # the provider escapes code inside JSON strings for us
        body["response_format"] = {"type": "json_object"}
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
            if e.code == 400 and json_mode:  # some models refuse JSON mode; ask again without it
                return _call_openai_compatible(prompt, model, base, api_key, False, effort)
            if e.code not in (429, 503) or attempt == RATE_LIMIT_RETRIES:  # rate limit or overloaded
                raise RuntimeError(f"{base} returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}") from e
            time.sleep(float(e.headers.get("retry-after") or 5 * 2 ** attempt))
        # Hung or dropped connection, incl. http.client.RemoteDisconnected (a ConnectionError): transient.
        except (TimeoutError, ConnectionError, urllib.error.URLError) as e:
            if isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):  # permanent: don't wait
                raise RuntimeError(f"{base}: certificate check failed ({e.reason}). On macOS with python.org "
                                   "Python, run 'Install Certificates.command' once.") from e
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
    An explicit `model` is never routed (the solver and sensitivity compare named models)."""
    route = _route(role) if model is None else None
    if route:
        model = os.environ.get(f"FACTORY_{route.upper()}_MODEL") or ROUTES[route][1]
    model = model or os.environ.get("FACTORY_MODEL_DEFAULT", DEFAULT_MODEL)
    json_mode = _JSON_MODE.get()
    # JSON-mode replies get their own cache entries, so an invalid plain reply is never served again.
    key = hashlib.sha256(f"{model}\n{temperature}\n{'json' if json_mode else ''}{prompt}".encode()).hexdigest()
    cached = _runs() / "llm_cache" / f"{key}.json"
    if cached.exists():
        return json.loads(cached.read_text())["text"]
    if os.environ.get("FACTORY_OFFLINE") == "1":
        raise OfflineCacheMiss(f"no cached response for role={role!r} pair={pair_id!r} model={model!r}")

    budget = float(os.environ.get("FACTORY_PAIR_BUDGET_USD", "5"))
    if pair_id is not None and _spent(pair_id) >= budget:
        raise BudgetExceeded(f"pair {pair_id!r} reached ${budget:.2f}")

    text, tin, tout = _call(prompt, model, route) if route else _call(prompt, model)
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_text(json.dumps({"model": model, "role": role, "text": text}))
    with (_runs() / "costs.jsonl").open("a") as f:
        f.write(json.dumps({"ts": time.time(), "role": role, "model": model, "pair_id": pair_id,
                            "in_tokens": tin, "out_tokens": tout, "usd": _usd(model, tin, tout)}) + "\n")
    return text


def _parse_json(text: str):
    m = re.search(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    s = (m.group(1) if m else text).strip()
    # strict=False: models sometimes put raw newlines/tabs inside code strings, meaning "\n"/"\t".
    try:
        return json.loads(s, strict=False)
    except json.JSONDecodeError as first:
        # Small models also add junk after the JSON or leave trailing commas. Forgive both,
        # but only after the strict parse failed, and never inside strings.
        dec = json.JSONDecoder(strict=False)
        for candidate in (s, _drop_trailing_commas(s)):
            try:
                return dec.raw_decode(candidate)[0]
            except json.JSONDecodeError:
                pass
        raise first


def _drop_trailing_commas(s: str) -> str:
    out, in_str, esc = [], False, False
    for i, ch in enumerate(s):
        if in_str:
            esc, in_str = (not esc and ch == "\\"), in_str and not (ch == '"' and not esc)
        elif ch == '"':
            in_str = True
        elif ch == "," and s[i + 1:].lstrip()[:1] in ("}", "]"):
            continue
        out.append(ch)
    return "".join(out)


def llm_json(prompt: str, *, role: str, model: str | None = None, pair_id: str | None = None):
    # JSON mode only allows a top-level object; for a list the model returns just one item.
    # ponytail: keyword check on the prompt; add an explicit argument if a list prompt is worded differently.
    token = _JSON_MODE.set(not re.search(r"JSON (list|array)", prompt, re.I))
    try:
        text = llm(prompt, role=role, model=model, pair_id=pair_id)
        try:
            return _parse_json(text)
        except json.JSONDecodeError as e:
            retry = f"{prompt}\n\nYour previous reply was not valid JSON ({e}). Reply with JSON only."
            return _parse_json(llm(retry, role=role, model=model, pair_id=pair_id))
    finally:
        _JSON_MODE.reset(token)


def load_prompt(area: str, name: str, **vars) -> str:
    return (PROMPTS / area / f"{name}.md").read_text().format_map(vars)
