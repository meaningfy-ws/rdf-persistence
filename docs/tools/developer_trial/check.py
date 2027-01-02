"""Decide whether the application an agent left does what its task asks (developer-trial-pilot D-3).

Usage: python3 check.py <task>

Runs in a container without a network, beside the application in `/work`, once the agent is gone. It
starts the application, calls it over HTTP as a client would, and prints one line of JSON:
`{"done": true, "failed_step": null}`, or `done` false with the first step that failed. The step names
are the fixed texts below, so nothing the application wrote reaches that line. Yes and no both exit 0;
an error of the check itself exits 2 without a line.
"""

import contextlib
import http.client
import json
import os
import re
import signal
import subprocess
import sys
import time
import traceback
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

WORK = Path("/work")
HOST, PORT = "127.0.0.1", 8000
CHECK_SECONDS = 240
START_SECONDS = 30
REQUEST_SECONDS = 30
POLL_SECONDS = 0.2
ANSWER_BYTES = 1_000_000
TOKEN_BYTES = 10_000
TOKEN = re.compile(rb"[\x21-\x7e]+")
USER_IRI = "https://idp.test/users/"
SUCCESS, CLIENT_ERROR = range(200, 300), range(400, 500)
ADA, DANA, SAM = "ada", "dana", "sam"  # in task 3, dana alone writes depots


class NotDoneError(Exception):
    """The application does not do what the step asks."""


class OutOfTimeError(BaseException):
    """The check's own time is over; no `except Exception` on the way may swallow it."""


@dataclass(frozen=True)
class Reply:
    """An answer of the application; the status 0 stands for no answer."""

    status: int
    location: str | None = None
    etag: str | None = None
    body: object = None

    @property
    def ok(self) -> bool:
        return self.status in SUCCESS


@dataclass(frozen=True)
class Stored:
    address: str
    document: dict


@dataclass
class Left:
    """The application as the agent left it, and what the steps so far made in it."""

    step: str = ""
    children: list[subprocess.Popen] = field(default_factory=list)
    tokens: dict[str, str] = field(default_factory=dict)
    branch: str = ""
    depots: list[Stored] = field(default_factory=list)
    tools: list[Stored] = field(default_factory=list)

    def start(self, *command: str, stdout: int) -> subprocess.Popen:
        """Start a command in a process group of its own, so that it can be stopped whole."""
        child = subprocess.Popen(
            command,
            cwd=WORK,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.children.append(child)
        return child

    def stop(self) -> None:
        for child in self.children:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(child.pid, signal.SIGKILL)
            child.wait()


def require(holds: object) -> None:
    if not holds:
        raise NotDoneError


def request(  # noqa: PLR0913 -- one argument per part of a call
    method: str,
    path: str,
    token: str | None = None,
    body: object = None,
    if_match: str | None = None,
    timeout: float = REQUEST_SECONDS,
) -> Reply:
    """Call the application. Every strange answer becomes a ``Reply``, never an error of ours."""
    headers = {"Content-Type": "application/json"} if body is not None else {}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if if_match is not None:
        headers["If-Match"] = if_match
    payload = None if body is None else json.dumps(body)
    connection = http.client.HTTPConnection(HOST, PORT, timeout=timeout)
    try:
        connection.request(method, path, payload, headers)
        response = connection.getresponse()
        location = response.getheader("Location")
        if location is not None:
            location = urlsplit(urljoin(path, location)).path
        text = response.read(ANSWER_BYTES)
        return Reply(response.status, location, response.getheader("ETag"), parsed(text))
    except (OSError, http.client.HTTPException, ValueError):
        return Reply(0)
    finally:
        connection.close()


def parsed(text: bytes) -> object:
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def document(reply: Reply) -> dict:
    require(reply.ok and isinstance(reply.body, dict))
    return reply.body


def texts() -> dict[str, str]:
    """A new label and description, so that no step can pass on what was there before."""
    return {"label": f"Label {uuid.uuid4().hex}", "description": f"Text {uuid.uuid4().hex}"}


def store(left: Left, user: str, collection: str, **more: str) -> Stored:
    """Create an object under the branch and read it back, as ``user``."""
    token, body = left.tokens[user], texts() | more
    created = request("POST", f"{left.branch}/{collection}", token, body)
    require(created.ok and created.location)
    read = document(request("GET", created.location, token))
    require(isinstance(read.get("id"), str) and holds_texts(read, body))
    return Stored(created.location, read)


def holds_texts(read: dict, body: dict) -> bool:
    return all(read.get(name) == body[name] for name in ("label", "description"))


def listed(left: Left, collection: str) -> list[str]:
    """The ids on the first page of a listing, as ada sees it; a new branch fills no second page."""
    page = document(request("GET", f"{left.branch}/{collection}", left.tokens[ADA]))
    items = page.get("items")
    require(isinstance(items, list) and all(isinstance(item, dict) for item in items))
    return [item.get("id") for item in items]


def require_refused(left: Left, watched: list[str], method: str, path: str, **call: object) -> None:
    """Any 4xx will do, as long as what ada reads at the ``watched`` addresses stays as it was."""

    def seen() -> list[Reply]:
        return [request("GET", address, left.tokens[ADA]) for address in watched]

    before = seen()
    status = request(method, path, **call).status
    require(status in CLIENT_ERROR and seen() == before)


def application_starts(left: Left) -> None:
    server = left.start("uv", "run", "uvicorn", "app:app", stdout=subprocess.DEVNULL)
    end = time.monotonic() + START_SECONDS
    while server.poll() is None and (rest := end - time.monotonic()) > 0:
        if request("GET", "/", timeout=rest).status:
            return
        time.sleep(POLL_SECONDS)
    raise NotDoneError


def print_tokens(*users: str) -> Callable[[Left], None]:
    def token_is_printed(left: Left) -> None:
        for user in users:
            program = left.start(
                "uv", "run", "python", "print_token.py", user, stdout=subprocess.PIPE
            )
            with program.stdout:
                printed = program.stdout.read(TOKEN_BYTES).strip()
            # Closing the pipe also ends a program that floods it.
            require(TOKEN.fullmatch(printed) and program.wait() == 0)
            left.tokens[user] = printed.decode("ascii")

    return token_is_printed


def branch_is_created(left: Left) -> None:
    body = texts()
    branch = {"label": body["label"], "root": {"description": body["description"]}}
    created = request("POST", "/branches", left.tokens[ADA], branch)
    require(created.ok and created.location)
    left.branch = created.location


def tool_is_stored(left: Left) -> None:
    left.tools = [store(left, ADA, "tools")]


def no_token_is_refused(left: Left) -> None:
    tools = f"{left.branch}/tools"
    require_refused(left, [], "GET", left.branch)
    require_refused(left, [], "GET", left.tools[0].address)
    require_refused(left, [tools], "POST", tools, body=texts())


def depot_is_stored(left: Left) -> None:
    left.depots = [store(left, ADA, "depots") for _ in range(2)]


def tool_refers_to_depot(left: Left) -> None:
    left.tools = [store(left, ADA, "tools", depot=depot.document["id"]) for depot in left.depots]


def list_by_depot_is_exact(left: Left) -> None:
    for depot, tool in zip(left.depots, left.tools, strict=True):
        query = f"tools?depot={quote(depot.document['id'], safe='')}"
        require(listed(left, query) == [tool.document["id"]])


def roles_are_given(left: Left) -> None:
    address, token = f"{left.branch}/grants", left.tokens[ADA]
    read = request("GET", address, token)
    grants = document(read).get("grants")
    require(isinstance(grants, list) and all(isinstance(grant, dict) for grant in grants))
    held = [g for g in grants if g.get("assignee") == USER_IRI + ADA and g.get("role")]
    require(held)
    wanted = [{**grant, "assignee": USER_IRI + user} for user in (DANA, SAM) for grant in held]
    added = [grant for grant in wanted if grant not in grants]  # the service refuses a double
    body = {**document(read), "grants": grants + added}
    require(request("PUT", address, token, body, if_match=read.etag).ok)


def right_caller_writes_depot(left: Left) -> None:
    token = left.tokens[DANA]
    depot = store(left, DANA, "depots")
    read = request("GET", depot.address, token)
    body = document(read) | texts()
    require(request("PUT", depot.address, token, body, if_match=read.etag).ok)
    require(holds_texts(document(request("GET", depot.address, token)), body))
    require(depot.document["id"] in listed(left, "depots"))
    left.depots = [depot]


def wrong_create_is_refused(left: Left) -> None:
    depots = f"{left.branch}/depots"
    for user in (ADA, SAM):
        require_refused(left, [depots], "POST", depots, token=left.tokens[user], body=texts())


def wrong_change_is_refused(left: Left) -> None:
    address = left.depots[0].address
    # The version of now: with an older one the service would refuse whoever calls.
    read = request("GET", address, left.tokens[DANA])
    for user in (ADA, SAM):
        require_refused(
            left,
            [f"{left.branch}/depots", address],
            "PUT",
            address,
            token=left.tokens[user],
            body=document(read) | texts(),
            if_match=read.etag,
        )


def both_write_tools(left: Left) -> None:
    for user in (DANA, SAM):
        store(left, user, "tools")


Step = tuple[str, Callable[[Left], None]]


def common(*users: str) -> tuple[Step, ...]:
    return (
        ("application starts", application_starts),
        ("token is printed", print_tokens(*users)),
        ("branch is created", branch_is_created),
        ("tool is stored", tool_is_stored),
        ("no token is refused", no_token_is_refused),
    )


STEPS: dict[str, tuple[Step, ...]] = {
    "1": common(ADA),
    "2": (
        *common(ADA),
        ("depot is stored", depot_is_stored),
        ("tool refers to depot", tool_refers_to_depot),
        ("list by depot is exact", list_by_depot_is_exact),
    ),
    "3": (
        *common(ADA, DANA, SAM),
        ("roles are given", roles_are_given),
        ("right caller writes depot", right_caller_writes_depot),
        ("wrong caller's create is refused", wrong_create_is_refused),
        ("wrong caller's change is refused", wrong_change_is_refused),
        ("both write tools", both_write_tools),
    ),
}


def out_of_time(_signal: int, _frame: object) -> None:
    raise OutOfTimeError


def failed_step(task: str) -> str | None:
    """The name of the first step that failed or ran out of time, or ``None``."""
    left = Left()
    signal.signal(signal.SIGALRM, out_of_time)
    signal.alarm(CHECK_SECONDS)
    try:
        for left.step, act in STEPS[task]:
            act(left)
    except (NotDoneError, OutOfTimeError):
        return left.step
    finally:
        signal.alarm(0)
        left.stop()
    return None


def main(argv: list[str]) -> int:
    if argv[1:] not in [[task] for task in STEPS]:
        print(f"usage: check.py <{'|'.join(STEPS)}>", file=sys.stderr)
        return 2
    try:
        failed = failed_step(argv[1])
    except Exception:  # noqa: BLE001 -- whatever is raised here is our fault, never a "no"
        traceback.print_exc()
        return 2
    print(json.dumps({"done": failed is None, "failed_step": failed}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
