import json

import pytest

from factory import llm


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setenv("FACTORY_RUNS", str(tmp_path))
    monkeypatch.delenv("FACTORY_OFFLINE", raising=False)
    monkeypatch.delenv("FACTORY_PAIR_BUDGET_USD", raising=False)
    class Fake(list):
        reply = "hello"

    calls = Fake()

    def _call(prompt, model):
        calls.append(prompt)
        return calls.reply, 1000, 1000

    monkeypatch.setattr(llm, "_call", _call)
    return calls


def test_cache_hit_offline(fake, monkeypatch):
    assert llm.llm("p", role="seed") == "hello"
    monkeypatch.setenv("FACTORY_OFFLINE", "1")
    assert llm.llm("p", role="seed") == "hello"
    assert len(fake) == 1


def test_cache_miss_offline_raises(fake, monkeypatch):
    monkeypatch.setenv("FACTORY_OFFLINE", "1")
    with pytest.raises(llm.OfflineCacheMiss, match="seed"):
        llm.llm("never seen", role="seed", pair_id="p1")
    assert fake == []


def test_costs_logged(fake, tmp_path):
    llm.llm("p", role="seed", pair_id="p1")
    lines = (tmp_path / "costs.jsonl").read_text().splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert set(row) == {"ts", "role", "model", "pair_id", "in_tokens", "out_tokens", "usd"}
    assert row["pair_id"] == "p1" and row["usd"] > 0


def test_budget(fake, monkeypatch):
    monkeypatch.setenv("FACTORY_PAIR_BUDGET_USD", "0.0001")
    llm.llm("first", role="seed", pair_id="p1")
    with pytest.raises(llm.BudgetExceeded):
        llm.llm("second", role="seed", pair_id="p1")
    assert len(fake) == 1


def test_llm_json_fenced(fake):
    fake.reply = "```json\n{\"a\":1}\n```"
    assert llm.llm_json("p", role="seed") == {"a": 1}


def test_llm_json_retries_once(fake, monkeypatch):
    replies = iter(["not json", "[1, 2]"])
    monkeypatch.setattr(llm, "_call", lambda prompt, model: (next(replies), 1, 1))
    assert llm.llm_json("p", role="seed") == [1, 2]


def test_load_prompt(tmp_path, monkeypatch):
    (tmp_path / "prompts" / "propose").mkdir(parents=True)
    (tmp_path / "prompts" / "propose" / "seed.md").write_text("Family: {family}")
    monkeypatch.setattr(llm, "PROMPTS", tmp_path / "prompts")
    assert llm.load_prompt("propose", "seed", family="conflict") == "Family: conflict"


@pytest.mark.llm
def test_live_smoke(tmp_path, monkeypatch):
    monkeypatch.setenv("FACTORY_RUNS", str(tmp_path))
    assert "4" in llm.llm("What is 2+2? Reply with the digit only.", role="smoke")


class _Resp:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, *a):
        return json.dumps(self.body).encode()



def test_groq_openai_compatible_call(monkeypatch):
    import urllib.error
    monkeypatch.setenv("FACTORY_PROVIDER", "groq")
    monkeypatch.setenv("FACTORY_API_KEY", "k")
    monkeypatch.delenv("FACTORY_BASE_URL", raising=False)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    seen = []

    def urlopen(req, timeout):
        seen.append(req)
        if len(seen) == 1:  # first try is rate-limited
            raise urllib.error.HTTPError(req.full_url, 429, "slow down", {"retry-after": "1"}, None)
        return _Resp({"choices": [{"message": {"content": "hi"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 1}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    assert llm._call("p", "some-model") == ("hi", 3, 1)
    req = seen[-1]
    assert req.full_url == "https://api.groq.com/openai/v1/chat/completions"
    assert req.get_header("Authorization") == "Bearer k"
    assert json.loads(req.data) == {"model": "some-model", "messages": [{"role": "user", "content": "p"}]}
    assert llm._usd("some-model", 10**6, 10**6) == 0.0  # unknown non-Anthropic models are free-tier


def test_openai_compatible_needs_base_url(monkeypatch):
    monkeypatch.setenv("FACTORY_PROVIDER", "openai-compatible")
    monkeypatch.delenv("FACTORY_BASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="FACTORY_BASE_URL"):
        llm._call("p", "m")


def test_openai_compatible_retries_a_hung_connection(monkeypatch):
    monkeypatch.setenv("FACTORY_PROVIDER", "groq")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def urlopen(req, timeout):
        calls.append(timeout)
        if len(calls) == 1:
            raise TimeoutError("The read operation timed out")
        return _Resp({"choices": [{"message": {"content": "ok"}}], "usage": {}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    assert llm._call("p", "m") == ("ok", 0, 0) and len(calls) == 2


def test_dotenv_fills_unset_variables_only(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# comment\nFACTORY_X_ONE="from file"\nFACTORY_X_TWO=from file\n\nnot a pair\n')
    monkeypatch.delenv("FACTORY_X_ONE", raising=False)
    monkeypatch.setenv("FACTORY_X_TWO", "from shell")
    llm._load_dotenv(env)
    import os
    assert os.environ["FACTORY_X_ONE"] == "from file" and os.environ["FACTORY_X_TWO"] == "from shell"
    monkeypatch.delenv("FACTORY_X_ONE")


def test_reasoning_effort_sent_and_empty_reply_raises(monkeypatch):
    monkeypatch.setenv("FACTORY_PROVIDER", "groq")
    monkeypatch.setenv("FACTORY_REASONING_EFFORT", "low")
    bodies = []

    def urlopen(req, timeout):
        bodies.append(json.loads(req.data))
        return _Resp({"choices": [{"message": {"content": ""}, "finish_reason": "stop"}], "usage": {}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    with pytest.raises(RuntimeError, match="empty reply"):
        llm._call("p", "m")
    assert bodies[0]["reasoning_effort"] == "low"


def _route_env(monkeypatch, tmp_path, reply="ok"):
    monkeypatch.setenv("FACTORY_RUNS", str(tmp_path))
    monkeypatch.delenv("FACTORY_OFFLINE", raising=False)
    monkeypatch.setenv("FACTORY_PROVIDER", "openai-compatible")
    monkeypatch.setenv("FACTORY_BASE_URL", "https://gemini.example/v1")
    monkeypatch.setenv("FACTORY_API_KEY", "gemini-key")
    monkeypatch.setenv("FACTORY_MODEL_DEFAULT", "gemini-x")
    monkeypatch.setenv("FACTORY_ROLES_GROQ", "expect, classify")
    monkeypatch.setenv("FACTORY_GROQ_API_KEY", "groq-key")
    monkeypatch.delenv("FACTORY_GROQ_MODEL", raising=False)
    monkeypatch.setenv("FACTORY_ROLES_OPENROUTER", "reference")
    monkeypatch.setenv("FACTORY_OPENROUTER_API_KEY", "or-key")
    monkeypatch.delenv("FACTORY_OPENROUTER_MODEL", raising=False)
    seen = []

    def urlopen(req, timeout):
        seen.append(req)
        return _Resp({"choices": [{"message": {"content": reply}}], "usage": {}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    return seen


def test_routed_roles_go_to_their_provider(monkeypatch, tmp_path):
    seen = _route_env(monkeypatch, tmp_path)
    monkeypatch.setenv("FACTORY_REASONING_EFFORT", "low")
    llm.llm("small", role="expect")
    llm.llm("big", role="contracts")
    llm.llm("patch", role="reference")
    groq, default, paid = seen
    assert groq.full_url == "https://api.groq.com/openai/v1/chat/completions"
    assert groq.get_header("Authorization") == "Bearer groq-key"
    assert json.loads(groq.data)["model"] == "openai/gpt-oss-120b"
    assert default.full_url == "https://gemini.example/v1/chat/completions"
    assert default.get_header("Authorization") == "Bearer gemini-key"
    assert json.loads(default.data)["model"] == "gemini-x"
    assert paid.full_url == "https://openrouter.ai/api/v1/chat/completions"
    assert paid.get_header("Authorization") == "Bearer or-key"
    assert json.loads(paid.data)["model"] == "anthropic/claude-haiku-5.5"
    # reasoning effort is for the default model only, never routed (possibly paid) ones
    assert [("reasoning_effort" in json.loads(r.data)) for r in seen] == [False, True, False]


def test_explicit_model_is_never_routed(monkeypatch, tmp_path):
    seen = _route_env(monkeypatch, tmp_path)
    llm.llm("p", role="expect", model="gemini-y")  # e.g. the solver comparing models
    assert seen[0].full_url == "https://gemini.example/v1/chat/completions"
    assert json.loads(seen[0].data)["model"] == "gemini-y"


def test_llm_json_asks_for_json_mode(monkeypatch, tmp_path):
    seen = _route_env(monkeypatch, tmp_path, reply='{"a": 1}')
    monkeypatch.setenv("FACTORY_ROLES_GROQ", "")
    llm.llm_json('reply {"a": 1}', role="seed")
    assert json.loads(seen[0].data)["response_format"] == {"type": "json_object"}
    llm.llm("plain", role="seed")
    assert "response_format" not in json.loads(seen[1].data)


def test_certificate_errors_are_not_retried(monkeypatch):
    import ssl
    import urllib.error
    monkeypatch.setenv("FACTORY_PROVIDER", "groq")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    tries = []

    def urlopen(req, timeout):
        tries.append(1)
        raise urllib.error.URLError(ssl.SSLCertVerificationError("unable to get local issuer certificate"))

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    with pytest.raises(RuntimeError, match="certificate"):
        llm._call("p", "m")
    assert len(tries) == 1


def test_parse_json_accepts_raw_newlines_in_strings():
    """Models sometimes put literal newlines inside code strings; they mean '\\n'."""
    assert llm._parse_json('{"old": "def f(\n    x)"}') == {"old": "def f(\n    x)"}


def test_parse_json_ignores_trailing_junk_and_commas():
    assert llm._parse_json('{"a": "x"}\n]}</script>') == {"a": "x"}
    assert llm._parse_json('{"edits": [{"old": "a", "new": "b",}, ]}') == {"edits": [{"old": "a", "new": "b"}]}


def test_parse_json_keeps_commas_inside_strings():
    assert llm._parse_json('{"new": "xs = [1, 2,]"}') == {"new": "xs = [1, 2,]"}


def test_list_prompts_skip_json_mode(monkeypatch, tmp_path):
    """JSON mode only allows a top-level object, so a prompt asking for a list would lose items."""
    seen = _route_env(monkeypatch, tmp_path, reply='[{"a": 1}, {"a": 2}]')
    monkeypatch.setenv("FACTORY_ROLES_GROQ", "")
    assert llm.llm_json("Reply with a JSON list of objects.", role="seed") == [{"a": 1}, {"a": 2}]
    assert "response_format" not in json.loads(seen[0].data)


def test_json_mode_refused_is_retried_without_it(monkeypatch, tmp_path):
    import urllib.error
    _route_env(monkeypatch, tmp_path)
    bodies = []

    def urlopen(req, timeout):
        bodies.append(json.loads(req.data))
        if "response_format" in bodies[-1]:
            raise urllib.error.HTTPError(req.full_url, 400, "JSON mode is not enabled", {}, None)
        return _Resp({"choices": [{"message": {"content": '{"a": 1}'}}], "usage": {}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    assert llm.llm_json("p", role="contracts") == {"a": 1}
    assert len(bodies) == 2 and "response_format" not in bodies[1]



def test_openai_compatible_retries_a_closed_connection(monkeypatch):
    """A real run died on http.client.RemoteDisconnected, which isn't a URLError."""
    import http.client
    monkeypatch.setenv("FACTORY_PROVIDER", "groq")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def urlopen(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise http.client.RemoteDisconnected("Remote end closed connection without response")
        return _Resp({"choices": [{"message": {"content": "ok"}}], "usage": {}})

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    assert llm._call("p", "m") == ("ok", 0, 0) and len(calls) == 2
