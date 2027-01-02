"""The gateway docs/tools/developer_trial/gateway.py between two local sockets: a made-up service
behind it and a client that may send anything before it (developer-trial-pilot D-5, INV-1, INV-5)."""

import http.client
import importlib.util
import json
import socket
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.unit.tooling.test_developer_trial_prove import trial as trial_script

_REQUIREMENT = ("rp-developer-trial", "No trial passes an approved limit")
pytestmark = pytest.mark.spec(*_REQUIREMENT)

_SPEC = importlib.util.spec_from_file_location(
    "developer_trial_gateway",
    Path(__file__).resolve().parents[3] / "docs/tools/developer_trial/gateway.py",
)
assert _SPEC, "the gateway script was found"
assert _SPEC.loader, "the gateway script has a loader"
gateway = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gateway)

_TOKEN = "sk-ant-oat01-made-up-of-a-test"
_LOGIN = {"Authorization": f"Bearer {_TOKEN}"}
_PATH = "/v1/messages?beta=true"
_BETAS = (
    "claude-code-20250219,interleaved-thinking-2025-05-14,context-management-2025-06-27,"
    "per-turn-control-2026-07-01,thinking-token-count-2026-05-13,effort-2025-11-24,"
    "thinking-display-updates-2026-08-18,oauth-2025-04-20,"
    "mid-conversation-tool-changes-2026-07-01"
)
_FIVE_MINUTES = {"type": "ephemeral"}
_ONE_HOUR = {"type": "ephemeral", "ttl": "1h"}

# The fields a session of the command line was seen to send (inputs/recheck.md, "The limits").
_REQUEST = {
    "model": "claude-sonnet-5-6",
    "messages": [
        {"role": "user", "content": "Héllo"},
        {
            "role": "assistant",
            "content": [
                {"type": "thinking", "thinking": "", "signature": "c2ln"},
                {"type": "redacted_thinking", "data": "c2ln"},
                {"type": "text", "text": "I look."},
                {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}},
                {"type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": "pwd"}},
            ],
        },
        {
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": "t1", "content": "app.py"},
                {
                    "type": "tool_result",
                    "tool_use_id": "t2",
                    "content": [{"type": "text", "text": "/work"}],
                    "cache_control": {"type": "ephemeral", "ttl": "5m"},
                },
            ],
        },
    ],
    "system": [{"type": "text", "text": "Be brief.", "cache_control": _FIVE_MINUTES}],
    "tools": [{"name": "Bash", "description": "Runs", "input_schema": {"type": "object"}}],
    "metadata": {"user_id": "u"},
    "max_tokens": 16000,
    "thinking": {"type": "adaptive"},
    "context_management": {"edits": [{"type": "clear_thinking_20251015", "keep": "all"}]},
    "output_config": {"effort": "medium"},
    "stream": True,
}

_TOKENS = {
    "input_tokens": 1_000,
    "cache_creation_input_tokens": 2_000,
    "cache_read_input_tokens": 10_000,
    "output_tokens": 500,
}
_COST = (1_000 * 2 + 2_000 * 2.5 + 10_000 * 0.1 + 500 * 10) / 1_000_000


def _event(kind, **more):
    return f"event: {kind}\ndata: {json.dumps({'type': kind, **more})}\n\n".encode()


_START = _event("message_start", message={"usage": {**_TOKENS, "output_tokens": 1}})
_TEXT = _event("content_block_delta", delta={"text": "Hello"})
_DELTA = _event("message_delta", usage={"output_tokens": 500})
_STOP = _event("message_stop")
_ANSWER = [_START, _TEXT, _DELTA, _STOP]


class _Service(BaseHTTPRequestHandler):
    """Stands for Anthropic: notes what arrives and sends the parts of `server.answer`."""

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.seen.append((self.path, dict(self.headers), body))
        if self.server.status is None:
            return
        self.send_response(self.server.status)
        self.send_header("Content-Type", "text/event-stream")
        for name, value in self.server.more.items():
            self.send_header(name, value)
        self.end_headers()
        for part in self.server.answer:
            if callable(part):
                part()
            else:
                self.wfile.write(part)

    def log_message(self, *_):
        pass


@pytest.fixture
def trial(tmp_path):
    """A gateway before a made-up service; `send` is one call, `meter` the lines noted so far."""
    service = HTTPServer(("127.0.0.1", 0), _Service)
    service.seen, service.status, service.answer = [], 200, _ANSWER
    service.more = {"Retry-After": "7"}
    path = tmp_path / "meter.jsonl"
    with path.open("a") as file:
        address = f"http://127.0.0.1:{service.server_port}"
        front = gateway.Gateway(("127.0.0.1", 0), gateway.Meter(file), address)
        for server in (service, front):
            threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

        def send(body=None, *, method="POST", path=_PATH, headers=None):
            body = json.dumps(_REQUEST if body is None else body) if not _raw(body) else body
            client = http.client.HTTPConnection("127.0.0.1", front.server_port, timeout=20)
            client.request(method, path, body, _LOGIN if headers is None else headers)
            answer = client.getresponse()
            read = SimpleNamespace(
                status=answer.status, headers=dict(answer.headers), body=answer.read()
            )
            client.close()
            return read

        yield SimpleNamespace(
            send=send,
            service=service,
            front=front,
            meter=lambda: [json.loads(line) for line in path.read_text().splitlines()],
        )
        for server in (front, service):
            server.shutdown()
            server.server_close()


def _raw(body):
    return isinstance(body, bytes)


def _result_with(block):
    return [{"role": "user", "content": [{"type": "tool_result", "content": [block]}]}]


def _says(*blocks):
    return [{"role": "user", "content": list(blocks)}]


def test_a_request_of_the_command_line_passes_with_the_listed_headers_only(trial):
    sent = {
        "x-api-key": "a-made-up-one",
        **_LOGIN,
        "anthropic-version": "2023-06-01",
        "anthropic-beta": f"{_BETAS},web-fetch-2025-09-10",
        "User-Agent": "the command line",
        "X-Other": "1",
    }
    answer = trial.send(path=f"{_PATH}&other=1", headers=sent)
    assert (answer.status, answer.body) == (200, b"".join(_ANSWER)), "the answer comes unchanged"

    [(path, headers, body)] = trial.service.seen
    assert path == _PATH, "only beta=true is left of the query string"
    assert json.loads(body) == _REQUEST, "the request itself is not changed"
    added_by_the_transport = {"Host", "Accept-Encoding", "Content-Length"}
    assert {name: headers[name] for name in headers if name not in added_by_the_transport} == {
        "content-type": "application/json",
        "anthropic-version": "2023-06-01",
        "anthropic-beta": _BETAS,
        "authorization": _LOGIN["Authorization"],
    }, "the login is the session's own, and nothing unlisted is passed on"

    asked, dropped, answered = trial.meter()
    assert dropped == {"kind": "dropped", "betas": 1}, "what was not passed on is counted, unnamed"
    reserve = (len(body) / 2 * 2.5 + 16_000 * 10) / 1_000_000
    assert asked == {"kind": "asked", "reserve": pytest.approx(reserve), "bytes": len(body)}, (
        "the reserve is measured on the bytes that were sent on"
    )
    assert answered == {
        "kind": "answered",
        "status": 200,
        "complete": True,
        "usd": pytest.approx(_COST),
        "tokens": _TOKENS,
    }, "the cost is read from the answer's own counts"


def test_a_request_with_listed_betas_only_drops_nothing(trial):
    trial.send(headers=_LOGIN | {"anthropic-beta": _BETAS.replace(",", ", ") + ","})

    assert [line["kind"] for line in trial.meter()] == ["asked", "answered"], "nothing is noted"


def test_the_files_agree_on_limit_model_and_end_by_time():
    options = dict(pairwise(trial_script.AGENT_OPTIONS))
    ledger = trial_script.ledger

    assert ledger.TRIAL_USD == gateway.LIMIT == float(options["--max-budget-usd"]) == 3, "3 USD"
    assert ledger.MODEL == gateway.MODEL == options["--model"] == "claude-sonnet-5-6", "the model"
    assert ledger.TIMED_OUT == trial_script.TIMED_OUT == 124, "what `timeout` exits with"


@pytest.mark.parametrize(
    "change",
    [
        {"model": "claude-opus-5-6"},
        {"max_tokens": 16_001},
        {"max_tokens": 0},
        {"max_tokens": True},
        {"max_tokens": "16000"},
        {"stream": False},
        {"stream": 1},
        {"speed": "fast"},
        {"messages": "Hello"},
        {"messages": ["Hello"]},
        {"messages": [{"role": "user", "content": {"type": "text"}}]},
        {"messages": _says("Hello")},
        {"messages": _says({"type": ["text"]})},
        {"messages": _says({"type": "image", "source": {"type": "url", "url": "https://a.test"}})},
        {"messages": _says({"type": "document", "source": {"type": "url"}})},
        {"messages": _result_with({"type": "image", "source": {"type": "base64"}})},
        {"messages": _result_with({"type": "tool_result", "content": []})},
        {"messages": _says({"type": "text", "text": "a", "cache_control": _ONE_HOUR})},
        {"messages": _result_with({"type": "text", "text": "a", "cache_control": _ONE_HOUR})},
        {"system": [{"type": "image"}]},
        {"system": [{"type": "text", "text": "a", "cache_control": _ONE_HOUR}]},
        {"tools": [{"type": "web_search_20260318", "name": "web_search"}]},
        {"tools": {"name": "Bash"}},
        {"tools": ["Bash"]},
        {"thinking": "adaptive"},
        {"context_management": {"edits": [{"type": "compact_20260112"}]}},
        {"context_management": {"edits": None}},
    ],
    ids=lambda change: json.dumps(change)[:70],
)
def test_what_is_not_listed_is_refused_before_it_is_sent(trial, change):
    _assert_refused(trial, trial.send({**_REQUEST, **change}), "other")


@pytest.mark.parametrize(
    "call",
    [
        {"path": "/v1/messages/count_tokens"},
        {"path": "/v1/messages/batches?beta=true"},
        {"method": "GET", "body": b""},
        {"body": b"[]"},
        {"body": b"{"},
        {"body": b"\xff\xfe\xfd"},
        {"body": b"[" * 200_000},
        {"body": json.dumps(_REQUEST)[:-1].encode() + b', "model": "claude-sonnet-5-6"}'},
        {"body": json.dumps({**_REQUEST, "metadata": {"n": float("inf")}}).encode()},
        {"body": json.dumps(_REQUEST)[:-1].encode() + b', "metadata": {"n": 1e999}}'},
        {"headers": _LOGIN | {"Content-Length": "-1"}},
        {"headers": _LOGIN | {"Content-Length": "9" * 5_000}},
        {"headers": _LOGIN | {"Content-Length": "10"}},
        {"headers": _LOGIN | {"Transfer-Encoding": "chunked", "Content-Length": "2"}},
        {"headers": {}},
        {"headers": {"x-api-key": "made-up"}},
        {"headers": {"Authorization": "Basic bWFkZTp1cA=="}},
        {"headers": {"Authorization": "Bearer made up"}},
        {"body": {**_REQUEST, "messages": _says({"type": "text", "text": f"it is {_TOKEN}."})}},
        {"body": json.dumps({**_REQUEST, "system": _TOKEN}).replace("sk-", "\\u0073k-").encode()},
    ],
    ids=[
        "another path",
        "a longer path",
        "another method",
        "no object",
        "no JSON",
        "no text",
        "nested too deep",
        "a key twice",
        "infinity by name",
        "a key twice, infinity by size",
        "a negative length",
        "a length too long",
        "a length too short",
        "two ways to tell the length",
        "no login",
        "a key in place of a login",
        "another kind of login",
        "a login of two words",
        "the login in a message",
        "the login written in another way",
    ],
)
def test_a_malformed_call_is_refused_and_the_next_one_passes(trial, call):
    _assert_refused(trial, trial.send(**call), "other")
    assert trial.send().status == 200, "the gateway goes on"


@pytest.mark.parametrize("length", ["", "Content-Length: 999999\r\n"], ids=["none", "too long"])
def test_a_body_without_its_true_length_is_refused(trial, length):
    with socket.create_connection(("127.0.0.1", trial.front.server_port), timeout=20) as client:
        client.sendall(f"POST {_PATH} HTTP/1.1\r\n{length}\r\n".encode())
        client.shutdown(socket.SHUT_WR)
        status = client.makefile("rb").readline().split()[1]
    _assert_refused(trial, SimpleNamespace(status=int(status)), "other")


@pytest.mark.spec(*_REQUIREMENT, "The limit of a trial is reached")
def test_a_request_that_could_pass_the_limit_is_refused_before_it_is_sent(trial):
    trial.front.meter.spent = 2.9
    _assert_refused(trial, trial.send(), "limit")
    [line] = trial.meter()
    assert line["why"] == "the limit is reached", "the agent does not read that it is on trial"


def _assert_refused(trial, answer, reason):
    assert answer.status == 400, "a refusal is a 400"
    [line] = trial.meter()
    assert (line["kind"], line["reason"]) == ("refused", reason), "the meter tells why"
    assert set(line) == {"kind", "reason", "why"}, "the line has its fixed fields only"
    assert trial.service.seen == [], "nothing was sent on"


@pytest.mark.parametrize(
    ("usage", "complete", "status", "expected"),
    [
        (_TOKENS, True, 200, _COST),
        ({"input_tokens": 1_000, "output_tokens": 500}, True, 200, 0.007),
        (_TOKENS, False, 200, 1.5),
        ({}, False, None, 1.5),
        ({"input_tokens": 1_000}, True, 200, 1.5),
        ({**_TOKENS, "output_tokens": -500}, True, 200, 1.5),
        ({**_TOKENS, "cache_read_input_tokens": "0"}, True, 200, 1.5),
        ({}, False, 529, 0),
    ],
    ids=[
        "every kind of token at its own price",
        "no cache used",
        "broken off",
        "no answer at all",
        "no output count",
        "a negative count",
        "a count of another type",
        "an error of the service",
    ],
)
def test_the_cost_is_the_counted_one_or_else_the_reserve(usage, complete, status, expected):
    assert gateway.cost(usage, complete, status, 1.5) == pytest.approx(expected), (
        "what is not known for certain is charged in full"
    )


@pytest.mark.parametrize(
    ("status", "answer", "noted"),
    [
        (200, [_START, _TEXT], (200, False, "reserve")),
        (200, [_START, _STOP], (200, False, "reserve")),
        (200, [_START, b"data: [1]\n\ndata: {\n\n", _DELTA, _STOP], (200, True, _COST)),
        (None, [], (None, False, "reserve")),
        (529, [b'{"type": "error"}'], (529, False, 0)),
    ],
    ids=["broken off", "no final count", "a strange line", "no answer", "overloaded"],
)
def test_the_meter_notes_how_each_answer_ended(trial, status, answer, noted):
    trial.service.status, trial.service.answer = status, answer
    received = trial.send()
    asked, answered = trial.meter()
    usd = asked["reserve"] if noted[2] == "reserve" else noted[2]
    assert answered["status"] == noted[0], "the status of the service is noted"
    assert answered["usd"] == pytest.approx(usd), "the cost follows the rules of `cost`"
    assert trial.front.meter.spent == pytest.approx(usd), "the sum holds the same cost"
    if status is None:
        assert received.status == 502, "the client is told that no answer came"
    else:
        assert (received.status, received.body) == (status, b"".join(answer)), "passed on as it is"
        assert received.headers["Retry-After"] == "7", "the command line learns when to try again"


_ERROR = _event("error", error={"type": "overloaded_error", "message": "Overloaded"})


@pytest.mark.parametrize(
    ("answer", "passed_on"),
    [([_START, _TEXT, _ERROR], [_START, _TEXT]), ([_ERROR], [_ERROR])],
    ids=["in the middle", "before the answer"],
)
def test_an_error_cuts_off_an_answer_that_has_begun(trial, answer, passed_on):
    trial.service.answer = answer
    received = trial.send()
    asked, answered = trial.meter()
    assert (received.status, received.body) == (200, b"".join(passed_on)), (
        "the command line sees what makes it repeat the request as a stream"
    )
    assert (answered["complete"], answered["usd"]) == (False, asked["reserve"]), (
        "what the cut answer cost is not known"
    )


def test_an_answer_about_the_allowance_reaches_the_command_line(trial):
    limits = {
        "anthropic-ratelimit-unified-status": "rejected",
        "anthropic-ratelimit-unified-5h-reset": "1798900000",
        "x-should-retry": "false",
    }
    trial.service.status, trial.service.answer = 429, [b'{"type": "error"}']
    trial.service.more = limits | {"request-id": "r1"}
    received = trial.send()

    assert received.status == 429, "the status is passed on"
    assert limits.items() <= received.headers.items(), (
        "without these the command line repeats the request for minutes"
    )
    assert "request-id" not in received.headers, "a header that is not listed is not passed on"


def _head(body):
    lines = (
        f"POST {_PATH} HTTP/1.1",
        f"Authorization: Bearer {_TOKEN}",
        f"Content-Length: {len(body)}",
    )
    return "\r\n".join((*lines, "", "")).encode()


def test_a_request_with_two_logins_is_refused(trial):
    body = json.dumps(_REQUEST).encode()
    head = _head(body).removesuffix(b"\r\n") + b"Authorization: Bearer another\r\n\r\n"
    with socket.create_connection(("127.0.0.1", trial.front.server_port), timeout=20) as client:
        client.sendall(head + body)
        status = client.makefile("rb").readline().split()[1]
    _assert_refused(trial, SimpleNamespace(status=int(status)), "other")


def test_an_answer_is_streamed_and_the_next_request_waits_for_its_cost(trial):
    second_sent = threading.Event()
    trial.service.answer = [_START, lambda: second_sent.wait(20), _DELTA, _STOP]
    body = json.dumps(_REQUEST).encode()
    call = _head(body) + body
    address = ("127.0.0.1", trial.front.server_port)
    with (
        socket.create_connection(address, timeout=20) as first,
        socket.create_connection(address, timeout=20) as second,
    ):
        first.sendall(call)
        reader = first.makefile("rb")
        while (line := reader.readline()) and not line.startswith(b"data:"):
            pass
        assert b"message_start" in line, "the first part arrives while the service still writes"
        second.sendall(call)
        second_sent.set()
        assert b"message_stop" in reader.read(), "the first answer ends"
        assert b"message_stop" in second.makefile("rb").read(), "the second is answered too"
    assert [line["kind"] for line in trial.meter()] == ["asked", "answered"] * 2, (
        "no request is decided while the cost of another is open"
    )


def test_a_client_that_leaves_does_not_lose_the_cost(trial):
    gone = threading.Event()
    trial.service.answer = [_START, lambda: gone.wait(20), *[_TEXT] * 200, _DELTA, _STOP]
    body = json.dumps(_REQUEST).encode()
    with socket.create_connection(("127.0.0.1", trial.front.server_port), timeout=20) as client:
        client.sendall(_head(body) + body)
        client.recv(1)
    gone.set()
    trial.send()  # waits for its turn, so the first cost is noted
    assert trial.meter()[1]["usd"] == pytest.approx(_COST), "the whole answer was read and counted"


def test_a_request_that_cannot_be_noted_is_not_sent(trial, monkeypatch, capfd):
    def full(_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(gateway.os, "fsync", full)
    with pytest.raises(http.client.HTTPException):
        trial.send()
    assert trial.service.seen == [], "what would not be counted is not sent"
    assert capfd.readouterr().err == "gateway: OSError\n", "the log names the kind of error only"


def test_the_login_is_in_no_answer_and_no_log(trial, capfd):
    trial.service.answer = [f'data: {{"echo": "{_TOKEN}"}}\n'.encode(), *_ANSWER]
    answers = [trial.send(), trial.send({**_REQUEST, "system": _TOKEN})]
    written = capfd.readouterr()
    shown = [f"{answer.headers}{answer.body!r}" for answer in answers]
    assert _TOKEN not in f"{shown}{written.out}{written.err}{trial.meter()}", (
        "neither an echo of the service, nor a refusal, nor the meter shows it"
    )


def test_a_used_meter_ends_the_gateway(tmp_path):
    used = tmp_path / "meter.jsonl"
    used.write_text("{}\n")
    with pytest.raises(SystemExit), used.open("a") as file:
        gateway.Meter(file)


_ENDINGS = st.one_of(
    st.just("never answered"),
    st.just("broken off"),
    st.just("error"),
    st.floats(0, 1),
)


@given(
    requests=st.lists(
        st.tuples(st.integers(2, 2_600_000), st.integers(1, 16_000), _ENDINGS), max_size=40
    )
)
def test_the_sum_never_passes_the_limit(requests):
    """INV-1, for any order of requests whose answers cost at most their reserve."""
    with tempfile.TemporaryFile("w+") as file:
        meter = gateway.Meter(file)
        for size, max_tokens, ending in requests:
            if meter.ask({**_REQUEST, "max_tokens": max_tokens}, size):
                continue
            if ending == "broken off":
                meter.answer(200, False, {})
            elif ending == "error":
                meter.answer(500, False, {})
            elif ending != "never answered":
                written = int(size / 2 * ending)
                output = int(max_tokens * ending)
                tokens = {"cache_creation_input_tokens": written, "output_tokens": output}
                meter.answer(200, True, {"input_tokens": 0, **tokens})
        file.seek(0)
        lines = [json.loads(line) for line in file]
    charged = 0.0
    for line, after in zip(lines, [*lines, {"kind": ""}][1:], strict=True):
        if line["kind"] == "answered":
            charged += line["usd"]
        elif line["kind"] == "asked" and after["kind"] != "answered":
            charged += line["reserve"]
    assert charged <= 3 + 1e-9, "the meter's sum stays within the limit of a trial"
    assert meter.spent == pytest.approx(charged), "the gateway and its meter agree"
