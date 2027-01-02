"""The hidden checks docs/tools/developer_trial/check.py, against a made-up application: `request` is
replaced, and a small `uv` on the PATH stands for the server and the token program
(developer-trial-pilot D-3)."""

import http.client
import importlib.util
import json
import os
import signal
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pytest

_REQUIREMENT = ("rp-developer-trial", "A hidden check decides by what a client sees")
pytestmark = pytest.mark.spec(*_REQUIREMENT)

_SPEC = importlib.util.spec_from_file_location(
    "developer_trial_check",
    Path(__file__).resolve().parents[3] / "docs/tools/developer_trial/check.py",
)
assert _SPEC, "the check script was found"
assert _SPEC.loader, "the check script has a loader"
check = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check)

_BRANCH = "/branches/b1"
_TOKEN_PROGRAM = 'echo "token-$4"'
_SERVER = "exec sleep 300"
_FLOOD = "exec yes"


class MadeUpApplication:
    """Answers as the toolkit does; each option makes it wrong in one way."""

    def __init__(
        self,
        *,
        depots=True,
        open_to_all=None,
        create_by_sam=422,
        change_by_sam=422,
        stores_refused=None,
        loses=None,
        tools_by_sam=201,
        tools_by_dana=201,
        create_by_ada=422,
        change_by_ada=422,
        filters=True,
        location=True,
    ):
        self.open_to_all = open_to_all  # the one call that needs no token
        self.by_sam = {"POST": create_by_sam, "PUT": change_by_sam}
        self.by_ada = {"POST": create_by_ada, "PUT": change_by_ada}
        self.stores_refused = stores_refused  # the method that stores what it refuses
        self.loses = loses  # the method and collection whose texts are not kept
        self.tools_by = {"ada": 201, "dana": tools_by_dana, "sam": tools_by_sam}
        self.filters = filters
        self.location = location
        self.stored = {f"{_BRANCH}/tools": {}} | ({f"{_BRANCH}/depots": {}} if depots else {})
        self.version = 0
        self.grants = [self.grant("ada")]

    @staticmethod
    def grant(user):
        return {"assignee": f"https://idp.test/users/{user}", "target": "b1", "role": "keeper"}

    def request(self, method, path, token=None, body=None, if_match=None, timeout=None):
        if path == "/":
            return check.Reply(404)
        if token is None:
            return check.Reply(200 if (method, path) == self.open_to_all else 401)
        user = token.removeprefix("token-")
        if path == "/branches":
            return check.Reply(201, location=_BRANCH if self.location else None, body={"id": "b1"})
        if path == f"{_BRANCH}/grants":
            if method == "PUT":
                self.grants = body["grants"]
            return check.Reply(200, etag='"g"', body={"grants": self.grants})
        if self.grant(user) not in self.grants:
            return check.Reply(403)
        path, _, query = path.partition("?")
        if path in self.stored:
            return self.collection(method, path, unquote(query), user, body)
        return self.member(method, path, user, body, if_match)

    def collection(self, method, path, query, user, body):
        documents = self.stored[path]
        if method == "POST":
            return self.write(method, path, f"{path}/{len(documents) + 1}", user, body)
        items = [document for _, document in documents.values()]
        if query and self.filters:
            items = [item for item in items if f"depot={item.get('depot')}" == query]
        return check.Reply(200, body={"items": items})

    def member(self, method, path, user, body, if_match):
        collection = path.rpartition("/")[0]
        if path not in self.stored.get(collection, {}):
            return check.Reply(404)
        etag, document = self.stored[collection][path]
        if method == "GET":
            return check.Reply(200, etag=etag, body=document)
        if if_match != etag:
            return check.Reply(409)
        return self.write(method, collection, path, user, body)

    def write(self, method, collection, path, user, body):
        status = {"POST": 201, "PUT": 200}[method]
        if collection.endswith("/tools"):
            status = self.tools_by[user]
        elif user == "sam":
            status = self.by_sam[method]
        elif user == "ada" and len(self.grants) > 1:  # the rule of task 3 is in force
            status = self.by_ada[method]
        if status < 400 or self.stores_refused == method:
            self.version += 1
            lost = self.loses == (method, collection.rpartition("/")[2])
            document = {
                **body,
                **({"label": ""} if lost else {}),
                "id": f"https://example.test{path}",
            }
            self.stored[collection][path] = (f'"{self.version}"', document)
        return check.Reply(status, location=path)


@pytest.fixture
def left(tmp_path, monkeypatch):
    """Lay out what the agent left: `left(application, server=…, token=…)` with two shell lines."""
    previous, real_left = signal.getsignal(signal.SIGALRM), check.Left
    alarms, children = [], []
    monkeypatch.setattr(check, "Left", lambda: real_left(children=children))
    monkeypatch.setattr(check.signal, "alarm", alarms.append)
    monkeypatch.setattr(check, "WORK", tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=os.pathsep)

    def lay_out(request, *, server=_SERVER, token=_TOKEN_PROGRAM):
        program = tmp_path / "uv"
        program.write_text(f'#!/bin/sh\ncase "$2" in uvicorn) {server};; *) {token};; esac\n')
        program.chmod(0o755)
        monkeypatch.setattr(check, "request", request)
        return SimpleNamespace(alarms=alarms, children=children)

    yield lay_out
    signal.signal(signal.SIGALRM, previous)


def _verdict(capsys, task):
    code = check.main(["check.py", task])
    return code, capsys.readouterr().out


def _line(failed_step):
    return json.dumps({"done": failed_step is None, "failed_step": failed_step}) + "\n"


def _all_ended(children):
    return all(child.returncode is not None for child in children)


@pytest.fixture
def assert_first_failure(left, capsys):
    def judge(task, wrong, failed_step):
        left(MadeUpApplication(**wrong).request)
        assert _verdict(capsys, task) == (0, _line(failed_step)), (
            "yes and no both exit 0, with one line that holds our own step name only"
        )

    return judge


@pytest.mark.parametrize(
    ("task", "wrong", "failed_step"),
    [
        ("1", {"location": False}, "branch is created"),
        ("1", {"loses": ("POST", "tools")}, "tool is stored"),
        ("1", {"open_to_all": ("GET", _BRANCH)}, "no token is refused"),
        ("1", {"open_to_all": ("GET", f"{_BRANCH}/tools/1")}, "no token is refused"),
        ("1", {"open_to_all": ("POST", f"{_BRANCH}/tools")}, "no token is refused"),
        ("2", {"filters": False}, "list by depot is exact"),
        ("3", {"loses": ("PUT", "depots")}, "right caller writes depot"),
        ("3", {"create_by_sam": 500}, "wrong caller's create is refused"),
        ("3", {"change_by_sam": 200}, "wrong caller's change is refused"),
        ("3", {"create_by_ada": 201}, "wrong caller's create is refused"),
        ("3", {"change_by_ada": 200}, "wrong caller's change is refused"),
    ],
)
def test_the_first_step_that_a_client_sees_fail_is_named(
    assert_first_failure, task, wrong, failed_step
):
    assert_first_failure(task, wrong, failed_step)


@pytest.mark.spec(*_REQUIREMENT, "The checks are proven without a model")
@pytest.mark.parametrize(
    ("task", "wrong", "failed_step"),
    [
        ("1", {"depots": False}, None),
        ("2", {}, None),
        ("2", {"depots": False}, "depot is stored"),
        ("3", {"create_by_sam": 201}, "wrong caller's create is refused"),
    ],
)
def test_a_solution_passes_and_a_start_fails_at_the_step_of_its_task(
    assert_first_failure, task, wrong, failed_step
):
    assert_first_failure(task, wrong, failed_step)


@pytest.mark.spec(*_REQUIREMENT, "Any refusal that stores nothing is right")
@pytest.mark.parametrize(
    ("wrong", "failed_step"),
    [
        ({}, None),
        ({"create_by_sam": 409, "change_by_sam": 409}, None),
        ({"create_by_sam": 403, "change_by_sam": 403}, None),
        ({"stores_refused": "POST"}, "wrong caller's create is refused"),
        ({"stores_refused": "PUT"}, "wrong caller's change is refused"),
    ],
)
def test_any_refusal_is_right_if_it_stores_nothing(assert_first_failure, wrong, failed_step):
    assert_first_failure("3", wrong, failed_step)


@pytest.mark.spec(*_REQUIREMENT, "A rule that blocks too much is not done")
@pytest.mark.parametrize("wrong", [{"tools_by_sam": 422}, {"tools_by_dana": 422}])
def test_a_rule_that_also_refuses_tools_is_not_done(assert_first_failure, wrong):
    assert_first_failure("3", wrong, "both write tools")


@pytest.mark.parametrize("server", ["exit 1", _SERVER], ids=["ends at once", "never answers"])
def test_an_application_that_does_not_start_is_not_done(left, capsys, monkeypatch, server):
    clock = iter(range(0, 1000, 10))
    monkeypatch.setattr(
        check, "time", SimpleNamespace(monotonic=lambda: next(clock), sleep=lambda _: None)
    )
    left(lambda *_, **__: check.Reply(0), server=server)
    assert _verdict(capsys, "1") == (0, _line("application starts")), "no answer is no start"


def test_a_check_out_of_time_names_its_step_and_leaves_no_process(left, capsys):
    application = MadeUpApplication()

    def hangs_at_a_tool(method, path, token=None, *rest, **options):
        if token and method == "POST" and path.endswith("/tools"):
            signal.raise_signal(signal.SIGALRM)
        return application.request(method, path, token, *rest, **options)

    run = left(hangs_at_a_tool)
    assert _verdict(capsys, "1") == (0, _line("tool is stored")), "the step it was at is printed"
    assert run.alarms == [240, 0], "the alarm is set to 4 minutes and cleared at the end"
    assert len(run.children) == 2, "the server and the token program ran"
    assert _all_ended(run.children), "no child process is left"


@pytest.mark.parametrize("token", [_FLOOD, "echo", "echo two words", "echo token-ada; exit 1"])
def test_what_is_not_one_token_is_not_done_even_from_a_flood(left, capsys, token):
    run = left(MadeUpApplication().request, server=_FLOOD, token=token)
    assert _verdict(capsys, "1") == (0, _line("token is printed")), "a flood blocks nothing"
    assert _all_ended(run.children), "no child process is left"


@pytest.mark.parametrize("task", ["1", "4"], ids=["a fault of its own", "no such task"])
def test_an_error_of_the_check_itself_exits_2_without_a_line(left, capsys, task):
    def faulty(*_, **__):
        raise RuntimeError("a fault of ours")

    left(faulty)
    assert _verdict(capsys, task) == (2, ""), "an own error is never read as not done"


@pytest.mark.parametrize(
    ("location", "payload", "expected"),
    [
        ("/branches/b1", b'{"id": "b1"}', check.Reply(201, "/branches/b1", '"v"', {"id": "b1"})),
        ("http://localhost:8000/branches/b1", b"", check.Reply(201, "/branches/b1", '"v"')),
        ("http://[", b"", check.Reply(0)),
        (None, b"[" * 200_000, check.Reply(201, None, '"v"')),
        (None, http.client.IncompleteRead(b""), check.Reply(0)),
        (None, TimeoutError(), check.Reply(0)),
    ],
    ids=["path", "address", "bad address", "no JSON", "broken off", "hangs"],
)
def test_no_answer_of_the_application_is_an_error_of_ours(monkeypatch, location, payload, expected):
    def read(_):
        if isinstance(payload, Exception):
            raise payload
        return payload

    headers = {"Location": location, "ETag": '"v"'}
    response = SimpleNamespace(status=201, getheader=headers.get, read=read)
    connection = SimpleNamespace(
        request=lambda *_, **__: None, getresponse=lambda: response, close=lambda: None
    )
    monkeypatch.setattr(check.http.client, "HTTPConnection", lambda *_, **__: connection)
    assert check.request("POST", "/branches", "token", {}) == expected, (
        "a strange answer is read as far as it can be, and a missing one has the status 0"
    )
