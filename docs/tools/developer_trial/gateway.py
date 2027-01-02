"""Stand between the agent of a trial and Anthropic: count the money, refuse what is not listed
(developer-trial-pilot D-5).

Usage: python3 gateway.py <meter> [<address of the service>]

Runs in a container of its own and listens on port 8081. The agent is not trusted: it may send
anything. So only what the command line was seen to send is forwarded, written out again from the
object that was checked, and only if its highest price still fits into the limit of the trial. The
meter is a file of JSON lines; each request is noted there before it is sent and after its answer.

It has no login of its own: the command line is signed in, and its `Authorization` is passed on and
kept nowhere (D-45). Neither the log nor an answer shows it, or the text of an error.
"""

import http.client
import json
import os
import re
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, TextIO
from urllib.parse import urlsplit

PORT = 8081
SERVICE = "https://api.anthropic.com"
CONNECTIONS = {"http": http.client.HTTPConnection, "https": http.client.HTTPSConnection}
SERVICE_SECONDS = 300
CLIENT_SECONDS = 60

LIMIT = 3.0  # USD for one trial
MILLION = 1_000_000
BYTES_PER_TOKEN = 2  # fewer than any text of ours has (RISK-9)
PRICES = {  # USD per million tokens
    "input_tokens": 2.0,
    "cache_creation_input_tokens": 2.5,
    "cache_read_input_tokens": 0.1,
    "output_tokens": 10.0,
}
DEAREST_INPUT = PRICES["cache_creation_input_tokens"]
COUNTED_ALWAYS = ("input_tokens", "output_tokens")

MESSAGES = "/v1/messages"
MODEL = "claude-sonnet-5-6"
MAX_TOKENS = 16_000
OBJECTS = ("metadata", "thinking", "context_management", "output_config")
FIELDS = {"model", "messages", "system", "tools", "max_tokens", "stream", *OBJECTS}
TOOL_KEYS = {"name", "description", "input_schema"}
# Tuples, because a type sent as a list cannot be looked up in a set.
TEXT = ("text",)
TOOL_RESULT = "tool_result"
BLOCKS = ("text", "thinking", "redacted_thinking", "tool_use", TOOL_RESULT)
CACHE = "cache_control"
FIVE_MINUTES = ({"type": "ephemeral"}, {"type": "ephemeral", "ttl": "5m"})
# Not `compact_...`: it runs the model once more, which the answer's own counts do not show.
EDITS = ("clear_thinking_20251015", "clear_tool_uses_20250919")
BETAS = (
    "claude-code-20250219",
    "interleaved-thinking-2025-05-14",
    "context-management-2025-06-27",
    "per-turn-control-2026-07-01",
    "thinking-token-count-2026-05-13",
    "effort-2025-11-24",
    "thinking-display-updates-2026-08-18",
    "oauth-2025-04-20",
    "mid-conversation-tool-changes-2026-07-01",
)
VERSION = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
LENGTH = re.compile(r"[0-9]{1,7}")  # under 10 MB; a request of 2.4 MB passes the limit already
LOGIN = re.compile(r"Bearer ([A-Za-z0-9._~+/=-]+)")  # nothing that JSON would write in another way
# With those of the allowance, the command line ends at once when it is used up (D-49).
PASSED_ON = re.compile(
    r"content-type|retry-after|x-should-retry|anthropic-ratelimit-unified-[a-z0-9-]+", re.IGNORECASE
)

BETA_QUERY = "beta=true"
START, DELTA, STOP = "message_start", "message_delta", "message_stop"
ERROR_EVENT = re.compile(rb"event:\s*error\s*")
HTTP_OK, HTTP_REFUSED, HTTP_ERROR, HTTP_NO_ANSWER = 200, 400, 400, 502


def without_double(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Refuse a key that comes twice: another reader could take the value we did not check."""
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key comes twice")
    return found


def parsed(body: bytes) -> tuple[Any, bytes]:
    """The request, and the same written out again: what is checked is what is sent on."""
    request = json.loads(body, object_pairs_hook=without_double)
    return request, json.dumps(request, allow_nan=False, separators=(",", ":")).encode("ascii")


def holds_only(content: object, types: tuple[str, ...]) -> bool:
    """Whether the content is text or blocks of these types, with text alone in a tool's result."""
    if isinstance(content, str):
        return True
    return isinstance(content, list) and all(
        isinstance(block, dict)
        and block.get("type") in types
        and (block["type"] != TOOL_RESULT or holds_only(block.get("content", ""), TEXT))
        for block in content
    )


def objects(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, dict) for item in value)


def cache_settings(request: object) -> Iterator[object]:
    """Every cache setting at any depth; a loop, so that no depth of nesting can break it."""
    rest = [request]
    while rest:
        value = rest.pop()
        if isinstance(value, dict):
            if CACHE in value:
                yield value[CACHE]
            rest.extend(value.values())
        elif isinstance(value, list):
            rest.extend(value)


def clears_only(management: object) -> bool:
    if not isinstance(management, dict) or not management.keys() <= {"edits"}:
        return False
    edits = management.get("edits", [])
    return objects(edits) and all(edit.get("type") in EDITS for edit in edits)


def not_listed(request: object) -> str | None:
    """Which rule of D-5 the request breaks. The texts are fixed: none repeats what was sent."""
    if not isinstance(request, dict):
        return "the request is not an object"
    messages: Any = request.get("messages")
    max_tokens: Any = request.get("max_tokens")
    tools = request.get("tools", [])
    rules = (
        (request.keys() <= FIELDS, "a field is not allowed"),
        (request.get("model") == MODEL, "the model is not allowed"),
        (
            type(max_tokens) is int and 1 <= max_tokens <= MAX_TOKENS,
            "max_tokens is not from 1 to 16000",
        ),
        (request.get("stream") is True, "stream is not true"),
        (
            all(isinstance(request.get(name, {}), dict) for name in OBJECTS),
            "a setting is not an object",
        ),
        (
            objects(messages) and all(holds_only(m.get("content"), BLOCKS) for m in messages),
            "a message holds more than text, thinking and tool calls",
        ),
        (holds_only(request.get("system", ""), TEXT), "system holds more than text"),
        (
            objects(tools) and all(tool.keys() <= TOOL_KEYS for tool in tools),
            "a tool has more than name, description and input_schema",
        ),
        (
            clears_only(request.get("context_management", {})),
            "context_management does more than clear",
        ),
        (
            all(setting in FIVE_MINUTES for setting in cache_settings(request)),
            "a cache setting is not the one of five minutes",
        ),
    )
    return next((why for holds, why in rules if not holds), None)


def reserve_of(request: dict[str, Any], size: int) -> float:
    """The highest price the answer to a request of this many bytes can have, in USD."""
    dearest = size / BYTES_PER_TOKEN * DEAREST_INPUT
    return float(dearest + request["max_tokens"] * PRICES["output_tokens"]) / MILLION


def refusal(request: Any, size: int, spent: float) -> tuple[str, str] | None:
    """Why the request is not sent, as the meter's reason and a text, or ``None``.

    INV-1: what is spent and the reserve of every request let through stay within the limit.
    """
    if why := not_listed(request):
        return "other", why
    if spent + reserve_of(request, size) > LIMIT:
        return "limit", "the limit is reached"
    return None


def cost(usage: dict[str, Any], complete: bool, status: int | None, reserve: float) -> float:
    """What an answer cost in USD; its reserve, if that is not known for certain."""
    if status is not None and status >= HTTP_ERROR:
        return 0.0  # assumed: errors are not charged
    known = all(name in usage for name in COUNTED_ALWAYS) and all(
        type(usage.get(name, 0)) is int and usage.get(name, 0) >= 0 for name in PRICES
    )
    if not (complete and status == HTTP_OK and known):
        return reserve
    return float(sum(usage.get(name, 0) * price for name, price in PRICES.items())) / MILLION


def read_event(line: bytes, usage: dict[str, Any]) -> bool:
    """Take the token counts from one line of the answer; true for the line that ends it."""
    if not line.startswith(b"data:"):
        return False
    try:
        event = json.loads(line.removeprefix(b"data:"))
        kind, counts = event["type"], {}
        if kind == START:
            # Its output count is a first figure only, never the cost of an answer.
            counts = {**event["message"]["usage"], "output_tokens": None}
        elif kind == DELTA:
            counts = event["usage"]
        usage.update({name: counts[name] for name in PRICES if counts.get(name) is not None})
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return False  # an answer whose final counts are missed here costs its reserve
    return bool(kind == STOP)


class Meter:
    """The sum of the trial, and the file that tells how it came about (D-15).

    Whoever asks holds `turn` until the answer is noted, so two requests never share one rest.
    """

    def __init__(self, file: TextIO) -> None:
        if file.tell():
            sys.exit("gateway: the meter is not empty, so its trial has begun already")
        self.file = file
        self.turn = threading.RLock()
        self.spent = 0.0
        self.before = 0.0
        self.reserve = 0.0

    def note(self, **line: object) -> None:
        with self.turn:
            self.file.write(json.dumps(line) + "\n")
            self.file.flush()
            os.fsync(self.file.fileno())

    def ask(self, request: Any, size: int) -> str | None:
        """Note the request and charge its reserve, or note and return why it is refused."""
        if refused := refusal(request, size, self.spent):
            self.note(kind="refused", reason=refused[0], why=refused[1])
            return refused[1]
        self.before, self.reserve = self.spent, reserve_of(request, size)
        self.note(kind="asked", reserve=self.reserve, bytes=size)
        self.spent += self.reserve
        return None

    def answer(self, status: int | None, complete: bool, tokens: dict[str, Any]) -> None:
        """Put the cost in the place of the reserve."""
        usd = cost(tokens, complete, status, self.reserve)
        self.spent = self.before + usd
        self.note(kind="answered", status=status, complete=complete, usd=usd, tokens=tokens)


class Gateway(ThreadingHTTPServer):
    """One thread per connection, so that an idle one blocks nobody; `Meter.turn` orders them."""

    def __init__(self, address: tuple[str, int], meter: Meter, service: str) -> None:
        super().__init__(address, Handler)
        self.meter = meter
        self.service = urlsplit(service)

    def connect(self) -> http.client.HTTPConnection:
        kind: type[http.client.HTTPConnection] = CONNECTIONS[self.service.scheme]
        return kind(self.service.hostname or "", self.service.port, timeout=SERVICE_SECONDS)

    def handle_error(self, request: object, client_address: object) -> None:
        # Without the text: an error of Python's HTTP client can name a header value, so the login.
        print(f"gateway: {type(sys.exception()).__name__}", file=sys.stderr)


class Handler(BaseHTTPRequestHandler):
    """One call of the agent. HTTP/1.0, so the end of the connection is the end of the answer."""

    server: Gateway
    timeout = CLIENT_SECONDS
    gone = False

    def do_POST(self) -> None:
        body = self.body()
        path, _, query = self.path.partition("?")
        if body is None:
            return self.refuse("the length of the body is missing or wrong")
        if path != MESSAGES:
            return self.refuse("the path is not allowed")
        login = self.login()
        if not login:
            return self.refuse("the login is missing or wrong")
        try:
            request, written = parsed(body)
        except (ValueError, RecursionError):
            return self.refuse("the body is not plain JSON")
        if login.encode() in written:
            return self.refuse("the body holds the login")
        with self.server.meter.turn:
            if why := self.server.meter.ask(request, len(written)):
                return self.complain(HTTP_REFUSED, why)
            if dropped := sum(name not in BETAS for name in self.betas()):
                self.server.meter.note(kind="dropped", betas=dropped)
            beta = BETA_QUERY in query.split("&")
            path = f"{MESSAGES}?{BETA_QUERY}" if beta else MESSAGES
            return self.forward(path, written, login.encode())

    def body(self) -> bytes | None:
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(lengths) != 1
            or not LENGTH.fullmatch(lengths[0])
            or self.headers.get_all("Transfer-Encoding")
        ):
            return None
        try:
            body = self.rfile.read(int(lengths[0]))
        except OSError:
            return None
        return body if len(body) == int(lengths[0]) else None

    def forward(self, path: str, body: bytes, login: bytes) -> None:
        """Send the request and pass the answer on as it arrives.

        A client that leaves changes nothing: the answer is still read to its end for its cost. The
        cost is noted before the last line is passed on, because the trial may end with that line.
        """
        status, complete, last = None, False, b""
        usage: dict[str, Any] = {}
        connection = self.server.connect()
        try:
            connection.request("POST", path, body, self.forwarded_headers())
            answer = connection.getresponse()
            status = answer.status
            self.start(status, answer.getheaders())
            for line in answer:
                # After an error in an answer that has begun, so has counts, the command line asks
                # again without a stream, which is refused here; after a cut one it streams again.
                if usage and ERROR_EVENT.fullmatch(line):
                    break
                if complete := read_event(line, usage):
                    last = line + b"\n"
                    break
                self.pass_on(line.replace(login, b"[login]"))
        except (OSError, http.client.HTTPException, ValueError):
            pass  # no full answer: `cost` charges the reserve
        finally:
            connection.close()
        self.server.meter.answer(status, complete, usage)
        if status is None:
            self.complain(HTTP_NO_ANSWER, "the service gave no answer")
        else:
            self.pass_on(last)

    def login(self) -> str | None:
        """What the command line is signed in with, if it sent that once and in its usual form."""
        sent = self.headers.get_all("Authorization", [])
        found = LOGIN.fullmatch(sent[0]) if len(sent) == 1 else None
        return found[1] if found else None

    def betas(self) -> list[str]:
        sent = ",".join(self.headers.get_all("anthropic-beta", [])).split(",")
        return [name.strip() for name in sent if name.strip()]

    def forwarded_headers(self) -> dict[str, str]:
        betas = [name for name in self.betas() if name in BETAS]
        version = self.headers.get("anthropic-version", "")
        headers = {
            "content-type": "application/json",
            "authorization": self.headers["Authorization"],
        }
        if betas:
            headers["anthropic-beta"] = ",".join(betas)
        if VERSION.fullmatch(version):
            headers["anthropic-version"] = version
        return headers

    def start(self, status: int, headers: list[tuple[str, str]]) -> None:
        self.send_response(status)
        for name, value in headers:
            if PASSED_ON.fullmatch(name):
                self.send_header(name, value)
        try:
            self.end_headers()
        except OSError:
            self.gone = True

    def pass_on(self, line: bytes) -> None:
        if self.gone:
            return
        try:
            self.wfile.write(line)
        except OSError:
            self.gone = True

    def refuse(self, why: str) -> None:
        self.server.meter.note(kind="refused", reason="other", why=why)
        self.complain(HTTP_REFUSED, why)

    def complain(self, status: int, why: str) -> None:
        """Answer in the service's own form for an error, so that the command line can read it."""
        error = {"type": "invalid_request_error", "message": why}
        self.start(status, [("Content-Type", "application/json")])
        self.pass_on(json.dumps({"type": "error", "error": error}).encode())

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """What Python's server would answer itself: another method, or no HTTP at all."""
        self.refuse("the call is not a POST in plain HTTP")

    def log_message(self, format: str, *args: object) -> None:
        """Log no call: its first line is the agent's own text. The meter tells what happened."""


def main(argv: list[str]) -> int:
    service = argv[2] if len(argv) > 2 else SERVICE  # noqa: PLR2004 -- the second argument
    if len(argv) not in (2, 3) or urlsplit(service).scheme not in CONNECTIONS:
        print("usage: gateway.py <meter> [<http or https address>]", file=sys.stderr)
        return 2
    with Path(argv[1]).open("a", encoding="utf-8") as file:
        Gateway(("", PORT), Meter(file), service).serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
