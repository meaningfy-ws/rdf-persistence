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
from dataclasses import dataclass, field, replace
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
KIM = "kim"
ROLES = {DANA: "keeper", SAM: "inspector", KIM: "visitor"}  # of task 4
DAY = "2026-05-14"
# What a record of task 4 has beside its label and description.
FIELDS = {"apiaries": (), "hives": ("apiary",), "treatments": ("hive", "given_on")}
# What the text of task 4 names in an answer; a right application may show more, and that may change.
LISTS = ("items", "comments", "grants")
NAMES = ("id", "label", "description", "apiary", "hive", "given_on")
NAMES += ("body_value", "creator", "assignee", "target", "role")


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


Records = dict[str, Stored]  # of task 4: one record of each class, by its collection


@dataclass
class Left:
    """The application as the agent left it, and what the steps so far made in it."""

    step: str = ""
    children: list[subprocess.Popen] = field(default_factory=list)
    tokens: dict[str, str] = field(default_factory=dict)
    branch: str = ""
    depots: list[Stored] = field(default_factory=list)
    tools: list[Stored] = field(default_factory=list)
    other_association: str = ""  # only in task 4, where `branch` is the address of the first one
    records: list[Records] = field(default_factory=list)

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


def holds_texts(read: dict, body: dict, *more: str) -> bool:
    return all(read.get(name) == body[name] for name in ("label", "description", *more))


def change(left: Left, user: str, address: str) -> tuple[dict, dict]:
    """Give a record new texts, as ``user``: what was sent, and what is read afterwards."""
    token = left.tokens[user]
    read = request("GET", address, token)
    body = document(read) | texts()
    require(request("PUT", address, token, body, if_match=read.etag).ok)
    return body, document(request("GET", address, token))


def listed(left: Left, collection: str, user: str = ADA) -> list[str]:
    """The ids on the first page of a listing, as ``user`` sees it; no step fills a second page."""
    page = document(request("GET", f"{left.branch}/{collection}", left.tokens[user]))
    items = page.get("items")
    require(isinstance(items, list) and all(isinstance(item, dict) for item in items))
    return [item.get("id") for item in items]


def named(entry: object) -> object:
    return {n: entry.get(n) for n in NAMES} if isinstance(entry, dict) else entry


def only_named(reply: Reply) -> Reply:
    """The answer with no more than the text of task 4 names, in itself and in its list."""
    lists = {name: [named(entry) for entry in entries] for name, entries in lists_of(reply).items()}
    return Reply(reply.status, body={**named(reply.body), **lists} if lists else named(reply.body))


def in_our_order(reply: Reply) -> Reply:
    """The answer with its list sorted: no text of a task promises an order."""
    lists = {
        name: sorted(entries, key=lambda entry: json.dumps(entry, sort_keys=True))
        for name, entries in lists_of(reply).items()
    }
    return replace(reply, body={**reply.body, **lists}) if lists else reply


def lists_of(reply: Reply) -> dict[str, list]:
    body = reply.body if isinstance(reply.body, dict) else {}
    return {name: body[name] for name in LISTS if isinstance(body.get(name), list)}


def require_refused(left: Left, watched: list[str], method: str, path: str, **call: object) -> None:
    """Any 4xx will do, as long as what ada reads at the ``watched`` addresses stays as it was."""

    def seen() -> list[Reply]:
        replies = [request("GET", address, left.tokens[ADA]) for address in watched]
        if left.other_association:
            replies = [only_named(reply) for reply in replies]
        return [in_our_order(reply) for reply in replies]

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


def new_tenant() -> dict:
    body = texts()
    return {"label": body["label"], "root": {"description": body["description"]}}


def create_tenant(left: Left, collection: str) -> str:
    created = request("POST", collection, left.tokens[ADA], new_tenant())
    require(created.ok and created.location)
    return created.location


def branch_is_created(left: Left) -> None:
    left.branch = create_tenant(left, "/branches")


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


def read_grants(left: Left) -> tuple[Reply, list[dict], list[dict]]:
    """The answer of the grants, as ada reads it, the grants in it, and those that give ada a role."""
    read = request("GET", f"{left.branch}/grants", left.tokens[ADA])
    grants = document(read).get("grants")
    require(isinstance(grants, list) and all(isinstance(grant, dict) for grant in grants))
    held = [g for g in grants if g.get("assignee") == USER_IRI + ADA and g.get("role")]
    require(held)
    return read, grants, held


def write_grants(left: Left, read: Reply, grants: list[dict]) -> None:
    body = {**document(read), "grants": grants}
    address, token = f"{left.branch}/grants", left.tokens[ADA]
    require(request("PUT", address, token, body, if_match=read.etag).ok)


def roles_are_given(left: Left) -> None:
    read, grants, held = read_grants(left)
    wanted = [{**grant, "assignee": USER_IRI + user} for user in (DANA, SAM) for grant in held]
    added = [grant for grant in wanted if grant not in grants]  # the service refuses a double
    write_grants(left, read, grants + added)


def right_caller_writes_depot(left: Left) -> None:
    depot = store(left, DANA, "depots")
    sent, read = change(left, DANA, depot.address)
    require(holds_texts(read, sent))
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


def store_records(left: Left, user: str) -> Records:
    """One record of each class of task 4, each naming the one before, read back as it was sent."""
    records: Records = {}

    def add(collection: str, **more: str) -> str:
        stored = records[collection] = store(left, user, collection, **more)
        require(all(stored.document.get(name) == value for name, value in more.items()))
        return stored.document["id"]

    add("treatments", hive=add("hives", apiary=add("apiaries")), given_on=DAY)
    return records


def require_hidden(left: Left, user: str, address: str, name: str) -> None:
    """A list shows nothing to ``user`` if it is refused, and also if it is empty."""
    reply = request("GET", address, left.tokens[user])
    require(reply.status in CLIENT_ERROR or document(reply).get(name) == [])


def require_writes_refused(left: Left, token: str | None, records: Records) -> None:
    """``token`` can neither create a record like one of the ``records`` nor change one of them."""
    for collection, record in records.items():
        address = f"{left.branch}/{collection}"
        body = texts() | {name: record.document[name] for name in FIELDS[collection]}
        require_refused(left, [address], "POST", address, token=token, body=body)
        read = request("GET", record.address, left.tokens[ADA])
        require_refused(
            left,
            [address, record.address],
            "PUT",
            record.address,
            token=token,
            body=document(read) | texts(),
            if_match=read.etag,
        )


def require_lists(left: Left, user: str) -> None:
    """``user`` lists the hives of one apiary and the treatments of one hive: the right one each."""
    records = left.records[0]
    for collection, name, of in (("hives", "apiary", "apiaries"), ("treatments", "hive", "hives")):
        query = f"{collection}?{name}={quote(records[of].document['id'], safe='')}"
        require(listed(left, query, user) == [records[collection].document["id"]])


def comment(left: Left, user: str, hive: Stored) -> tuple[str, str]:
    """Comment on a hive: the text and the writer that its readers must see."""
    text = f"Comment {uuid.uuid4().hex}"
    address = f"{hive.address}/comments"
    require(request("POST", address, left.tokens[user], {"body_value": text}).ok)
    return text, USER_IRI + user


def require_comments(left: Left, user: str, hive: Stored, wanted: list[tuple[str, str]]) -> None:
    """``user`` reads exactly the ``wanted`` comments on a hive, in any order."""
    page = document(request("GET", f"{hive.address}/comments", left.tokens[user]))
    found = page.get("comments")
    require(isinstance(found, list) and all(isinstance(entry, dict) for entry in found))
    shown = [(entry.get("body_value"), entry.get("creator")) for entry in found]
    require(len(shown) == len(wanted) and all(entry in shown for entry in wanted))


def association_is_created(left: Left) -> None:
    left.branch = create_tenant(left, "/associations")
    left.other_association = create_tenant(left, "/associations")


def stranger_is_refused(left: Left) -> None:
    records, token = store_records(left, ADA), left.tokens[KIM]
    hive = records["hives"]
    comments = f"{hive.address}/comments"
    require_comments(left, ADA, hive, [comment(left, ADA, hive)])
    for collection, record in records.items():
        require(listed(left, collection) == [record.document["id"]])
        require_refused(left, [], "GET", record.address, token=token)
        require_hidden(left, KIM, f"{left.branch}/{collection}", "items")
    require_writes_refused(left, token, records)
    require_hidden(left, KIM, comments, "comments")
    body = {"body_value": "From a stranger"}
    require_refused(left, [comments], "POST", comments, token=token, body=body)


def three_roles_are_given(left: Left) -> None:
    read, grants, held = read_grants(left)
    target = held[0].get("target")
    added = [{"assignee": USER_IRI + u, "target": target, "role": r} for u, r in ROLES.items()]
    write_grants(left, read, grants + added)


def role_ends_at_its_association(left: Left) -> None:
    there = replace(left, branch=left.other_association)
    apiaries, token = f"{there.branch}/apiaries", left.tokens[DANA]
    apiary = store(there, ADA, "apiaries")
    require(listed(there, "apiaries") == [apiary.document["id"]])
    require_refused(there, [], "GET", apiary.address, token=token)
    require_hidden(there, DANA, apiaries, "items")
    require_refused(there, [apiaries], "POST", apiaries, token=token, body=texts())


def require_raise_refused(left: Left, user: str, token: str | None) -> None:
    """``token`` cannot give ``user`` the role that ada has."""
    address = f"{left.branch}/grants"
    read, grants, held = read_grants(left)
    raised = [
        grant | {"role": held[0]["role"]} if grant.get("assignee") == USER_IRI + user else grant
        for grant in grants
    ]
    require_refused(
        left,
        [address],
        "PUT",
        address,
        token=token,
        body={**document(read), "grants": raised},
        if_match=read.etag,
    )


def only_ada_gives_roles(left: Left) -> None:
    for user in ROLES:
        require_raise_refused(left, user, left.tokens[user])


def keeper_writes_records(left: Left) -> None:
    left.records = [store_records(left, DANA) for _ in range(2)]
    for collection, record in left.records[0].items():
        sent, read = change(left, DANA, record.address)
        changed = record.document | {name: sent[name] for name in ("label", "description")}
        require(holds_texts(read, changed, "id", *FIELDS[collection]))
        left.records[0][collection] = Stored(record.address, changed)


def lists_are_exact(left: Left) -> None:
    require_lists(left, DANA)


def incomplete_record_is_refused(left: Left) -> None:
    hive = left.records[0]["hives"].document["id"]
    for collection, more in (
        ("hives", {}),
        ("treatments", {"given_on": DAY}),
        ("treatments", {"hive": hive}),
        ("treatments", {"hive": hive, "given_on": "soon"}),
        ("treatments", {"hive": hive, "given_on": "2026-02-30"}),
    ):
        address, token = f"{left.branch}/{collection}", left.tokens[DANA]
        require_refused(left, [address], "POST", address, token=token, body=texts() | more)


def no_token_is_refused_anywhere(left: Left) -> None:
    records = left.records[0]
    comments = f"{records['hives'].address}/comments"
    for collection, record in records.items():
        require_refused(left, [], "GET", f"{left.branch}/{collection}")
        require_refused(left, [], "GET", record.address)
    require_writes_refused(left, None, records)
    require_refused(left, [], "GET", comments)
    require_refused(left, [comments], "POST", comments, body={"body_value": "From nobody"})
    require_refused(left, [], "GET", f"{left.branch}/grants")
    require_raise_refused(left, KIM, None)
    require_refused(left, [], "POST", "/associations", body=new_tenant())


def readers_write_is_refused(left: Left) -> None:
    for user in (SAM, KIM):
        for collection, record in left.records[0].items():
            read = document(request("GET", record.address, left.tokens[user]))
            require(holds_texts(read, record.document, *FIELDS[collection]))
        require_lists(left, user)
        require_writes_refused(left, left.tokens[user], left.records[0])


def comments_are_kept(left: Left) -> None:
    hive, other = (records["hives"] for records in left.records)
    written = [comment(left, user, hive) for user in (DANA, SAM)]
    for user in ROLES:
        require_comments(left, user, hive, written)
    require_comments(left, DANA, other, [])
    after = document(request("GET", hive.address, left.tokens[DANA]))
    require(holds_texts(after, hive.document, "id", *FIELDS["hives"]))


def visitors_comment_is_refused(left: Left) -> None:
    comments = f"{left.records[0]['hives'].address}/comments"
    body = {"body_value": "From a visitor"}
    require_refused(left, [comments], "POST", comments, token=left.tokens[KIM], body=body)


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
    "4": (
        ("application starts", application_starts),
        ("token is printed", print_tokens(ADA, *ROLES)),
        ("association is created", association_is_created),
        ("stranger is refused", stranger_is_refused),
        ("roles are given", three_roles_are_given),
        ("role ends at its association", role_ends_at_its_association),
        ("only ada gives roles", only_ada_gives_roles),
        ("keeper writes records", keeper_writes_records),
        ("lists are exact", lists_are_exact),
        ("incomplete record is refused", incomplete_record_is_refused),
        ("no token is refused", no_token_is_refused_anywhere),
        ("reader's write is refused", readers_write_is_refused),
        ("comments are kept", comments_are_kept),
        ("visitor's comment is refused", visitors_comment_is_refused),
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
