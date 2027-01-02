"""The hidden checks docs/tools/developer_trial/check.py, against a made-up application: `request` is
replaced, and a small `uv` on the PATH stands for the server and the token program
(developer-trial-pilot D-3)."""

import contextlib
import http.client
import importlib.util
import json
import os
import re
import signal
from dataclasses import replace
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


_RIGHTS = {
    "founder": {"read", "list", "read comments", "create", "change", "comment", "give roles"},
    "keeper": {"read", "list", "read comments", "create", "change", "comment"},
    "inspector": {"read", "list", "read comments", "comment"},
    "visitor": {"read", "list", "read comments"},
    None: set(),
}
_NEEDS = {"apiaries": (), "hives": ("apiary",), "treatments": ("hive", "given_on")}


class MadeUpAssociations:
    """Does what the text of task 4 says; each option makes it differ in one way."""

    def __init__(
        self,
        *,
        also=(None, None),
        never=(None, None),
        everywhere=None,
        optional=None,
        takes_day=None,
        loses=(None, None),
        unfiltered=None,
        open_to_all=None,
        refusal=403,
        empty_lists=False,
        comment_as=None,
        one_thread=False,
        comment_changes_hive=None,
        counts_reads=False,
        stores_refused=None,
    ):
        self.also, self.never = also, never  # one role with one right more, or one right less
        self.everywhere = everywhere  # the right that a role gives in every association
        self.optional = optional  # the field that a record may lack
        self.takes_day = takes_day  # what is stored although it is no day
        self.loses = loses  # the status of the write and the field that it does not keep
        self.unfiltered = unfiltered  # the field that a list does not filter by
        self.open_to_all = open_to_all  # the method and the addresses that need no token
        self.refusal = refusal
        self.empty_lists = empty_lists  # who may not read gets an empty list and no refusal
        self.comment_as = comment_as  # what every comment says in place of its own
        self.one_thread = one_thread  # a comment shows on every hive
        self.comment_changes_hive = comment_changes_hive  # but not ada's comment
        self.counts_reads = counts_reads  # each answer and each entry shows a number that grows
        self.stores_refused = stores_refused  # the right without which a call is refused but done
        self.grants = {}
        self.records = {}
        self.comments = []
        self.reads = 0
        self.overruled = False

    def request(self, method, *call, **more):
        self.overruled = False
        reply = self.answer(method, *call, **more)
        if self.overruled:
            return check.Reply(self.refusal)
        if self.counts_reads and method == "GET" and reply.body:
            self.reads += 1
            count = {"reads": self.reads}
            entries = {
                name: [entry | count for entry in value]
                for name, value in reply.body.items()
                if isinstance(value, list)
            }
            return replace(reply, body=reply.body | entries | count)
        return reply

    def answer(self, method, path, token=None, body=None, if_match=None, timeout=None):
        if path == "/":
            return check.Reply(404)
        path, _, query = path.partition("?")
        if token is None and not self.is_open(method, path):
            return check.Reply(401)
        iri = f"https://idp.test/users/{(token or 'token-ada').removeprefix('token-')}"
        _, _, *parts = path.split("/")
        home, *rest = parts or [str(len(self.grants) + 1)]
        if not parts:
            self.grants[home] = [{"assignee": iri, "target": home, "role": "founder"}]
            return check.Reply(201, location=f"/associations/{home}")
        if rest == ["grants"]:
            return self.roles(method, home, iri, body)
        if rest[-1] == "comments":
            return self.thread(method, home, iri, path, body)
        read = "list" if len(rest) == 1 else "read"
        if not self.may(iri, home, {"GET": read, "POST": "create", "PUT": "change"}[method]):
            return self.refused(method, "items" if len(rest) == 1 else None)
        if len(rest) == 1:
            return self.collection(method, path, unquote(query), body)
        etag, document = self.records[path]
        if method == "GET":
            return check.Reply(200, etag=etag, body=document)
        return self.write(200, path, body) if if_match == etag else check.Reply(409)

    def is_open(self, method, path):
        open_method, addresses = self.open_to_all or (None, "")
        return method == open_method and re.fullmatch(addresses, path) is not None

    def may(self, iri, home, right):
        homes = self.grants if right == self.everywhere else [home]
        roles = [g["role"] for h in homes for g in self.grants[h] if g["assignee"] == iri]
        allowed = any(
            (right in _RIGHTS[role] or (role, right) == self.also) and (role, right) != self.never
            for role in roles or [None]
        )
        self.overruled = not allowed and right == self.stores_refused
        return allowed or self.overruled

    def refused(self, method, listed=None):
        if self.empty_lists and listed and method == "GET":
            return check.Reply(200, body={listed: []})
        return check.Reply(self.refusal)

    def roles(self, method, home, iri, body):
        if not self.may(iri, home, "give roles"):
            return check.Reply(self.refusal)
        if method == "PUT":
            self.grants[home] = body["grants"]
        return check.Reply(200, etag='"g"', body={"grants": self.grants[home]})

    def thread(self, method, home, iri, path, body):
        if not self.may(iri, home, {"GET": "read comments", "POST": "comment"}[method]):
            return self.refused(method, "comments")
        if method == "POST":
            comment = {"body_value": body["body_value"], "creator": iri} | (self.comment_as or {})
            self.comments.append((path, comment))
            if self.comment_changes_hive and not iri.endswith("/ada"):
                hive = path.removesuffix("/comments")
                etag, document = self.records[hive]
                self.records[hive] = (etag, document | self.comment_changes_hive)
            return check.Reply(201)
        found = [comment for on, comment in self.comments if on == path or self.one_thread]
        return check.Reply(200, body={"comments": found[::-1]})

    def collection(self, method, path, query, body):
        if method == "POST":
            return self.write(201, f"{path}/{len(self.records) + 1}", body)
        items = [found for at, (_, found) in self.records.items() if at.startswith(f"{path}/")]
        name, _, value = query.partition("=")
        if name not in ("", self.unfiltered):
            items = [item for item in items if item.get(name) == value]
        return check.Reply(200, body={"items": items})

    def write(self, status, path, body):
        needs = [name for name in _NEEDS[path.split("/")[3]] if name != self.optional]
        is_day = body.get("given_on") in (None, "2026-05-14", self.takes_day)
        if not (is_day and all(body.get(name) for name in needs)):
            return check.Reply(422)
        kept = {name: value for name, value in body.items() if (status, name) != self.loses}
        document = {**kept, "id": f"https://example.test{path}"}
        self.records[path] = (json.dumps(document), document)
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
        application = MadeUpAssociations if task == "4" else MadeUpApplication
        left(application(**wrong).request)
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


@pytest.mark.parametrize(
    ("differs", "failed_step"),
    [
        ({}, None),
        ({"refusal": 404, "empty_lists": True}, None),
        ({"refusal": 500}, "stranger is refused"),
        ({"loses": (201, "given_on")}, "stranger is refused"),
        ({"loses": (200, "given_on")}, "keeper writes records"),
        ({"optional": "apiary"}, "incomplete record is refused"),
        ({"optional": "hive"}, "incomplete record is refused"),
        ({"optional": "given_on"}, "incomplete record is refused"),
        ({"takes_day": "soon"}, "incomplete record is refused"),
        ({"takes_day": "2026-02-30"}, "incomplete record is refused"),
        ({"unfiltered": "apiary"}, "lists are exact"),
        ({"unfiltered": "hive"}, "lists are exact"),
        ({"comment_changes_hive": {"number_of_comments": 2}}, None),
        ({"comment_changes_hive": {"label": "Other"}}, "comments are kept"),
        ({"comment_changes_hive": {"description": "Other"}}, "comments are kept"),
        ({"comment_changes_hive": {"apiary": "Other"}}, "comments are kept"),
        ({"comment_changes_hive": {"id": "Other"}}, "comments are kept"),
        ({"counts_reads": True}, None),
        ({"stores_refused": "create"}, "stranger is refused"),
        ({"stores_refused": "change"}, "stranger is refused"),
        ({"stores_refused": "comment"}, "stranger is refused"),
        ({"stores_refused": "give roles"}, "only ada gives roles"),
    ],
)
def test_the_larger_task_is_done_if_it_does_what_its_text_says(
    assert_first_failure, differs, failed_step
):
    assert_first_failure("4", differs, failed_step)


@pytest.mark.parametrize(
    ("method", "addresses"),
    [
        ("POST", "/associations"),
        ("GET", "/associations/1/grants"),
        ("PUT", "/associations/1/grants"),
        ("GET", r".*/apiaries"),
        ("GET", r".*/hives/\d+"),
        ("POST", r".*/apiaries"),
        ("PUT", r".*/treatments/\d+"),
        ("GET", r".*/comments"),
        ("POST", r".*/comments"),
    ],
)
def test_a_call_of_the_larger_task_that_needs_no_token_is_not_done(
    assert_first_failure, method, addresses
):
    assert_first_failure("4", {"open_to_all": (method, addresses)}, "no token is refused")


@pytest.mark.spec(*_REQUIREMENT, "A role that may too much or too little is not done")
@pytest.mark.parametrize(
    ("wrong", "failed_step"),
    [
        ({"also": (None, "read")}, "stranger is refused"),
        ({"also": (None, "list")}, "stranger is refused"),
        ({"also": (None, "create")}, "stranger is refused"),
        ({"also": (None, "change")}, "stranger is refused"),
        ({"also": (None, "read comments")}, "stranger is refused"),
        ({"also": (None, "comment")}, "stranger is refused"),
        ({"everywhere": "read"}, "role ends at its association"),
        ({"everywhere": "list"}, "role ends at its association"),
        ({"everywhere": "create"}, "role ends at its association"),
        ({"also": ("keeper", "give roles")}, "only ada gives roles"),
        ({"also": ("inspector", "give roles")}, "only ada gives roles"),
        ({"also": ("visitor", "give roles")}, "only ada gives roles"),
        ({"never": ("keeper", "create")}, "keeper writes records"),
        ({"never": ("keeper", "change")}, "keeper writes records"),
        ({"never": ("visitor", "read")}, "reader's write is refused"),
        ({"never": ("visitor", "list")}, "reader's write is refused"),
        ({"also": ("inspector", "create")}, "reader's write is refused"),
        ({"also": ("visitor", "change")}, "reader's write is refused"),
        ({"never": ("inspector", "comment")}, "comments are kept"),
        ({"never": ("inspector", "read comments")}, "comments are kept"),
        ({"never": ("visitor", "read comments")}, "comments are kept"),
        ({"also": ("visitor", "comment")}, "visitor's comment is refused"),
    ],
)
def test_a_role_that_may_too_much_or_too_little_is_not_done(
    assert_first_failure, wrong, failed_step
):
    assert_first_failure("4", wrong, failed_step)


@pytest.mark.spec(*_REQUIREMENT, "A comment shows its text and its writer")
@pytest.mark.parametrize(
    "wrong",
    [
        {"comment_as": {"creator": "https://idp.test/users/ada"}},
        {"one_thread": True},
    ],
    ids=["another writer", "on another hive"],
)
def test_a_comment_with_another_writer_or_on_another_hive_is_not_done(assert_first_failure, wrong):
    assert_first_failure("4", wrong, "comments are kept")


_ONE, _TWO = {"id": "1", "label": "One"}, {"id": "2", "label": "Two"}
_BY_ADA, _BY_SAM = {"body_value": "B", "creator": "ada"}, {"body_value": "A", "creator": "sam"}


@pytest.mark.parametrize("other_association", ["", "/associations/2"], ids=["1 to 3", "4"])
@pytest.mark.parametrize(
    ("name", "before", "after", "is_kept"),
    [
        ("items", [_ONE, _TWO], [_TWO, _ONE], True),
        ("comments", [_BY_ADA, _BY_SAM], [_BY_SAM, _BY_ADA], True),
        ("items", [_ONE, _TWO], [_TWO, _ONE, {"id": "3", "label": "New"}], False),
        ("items", [_ONE, _TWO], [_TWO, _ONE, _ONE], False),
        ("items", [_ONE, _TWO], [_TWO], False),
        ("items", [_ONE, _TWO], [_TWO, _ONE | {"label": "Other"}], False),
    ],
    ids=["other order", "other order without ids", "one more", "one twice", "one less", "changed"],
)
def test_a_refused_write_may_change_the_order_of_a_list_only(
    monkeypatch, other_association, name, before, after, is_kept
):
    pages = iter([before, after])
    monkeypatch.setattr(
        check,
        "request",
        lambda method, *_, **__: (
            check.Reply(200, body={name: next(pages)}) if method == "GET" else check.Reply(403)
        ),
    )
    left = check.Left(tokens={"ada": "token-ada"}, other_association=other_association)
    with contextlib.nullcontext() if is_kept else pytest.raises(check.NotDoneError):
        check.require_refused(left, ["/list"], "POST", "/list")


def test_an_extra_field_that_changes_does_not_hide_that_a_list_is_the_same(monkeypatch):
    pages = iter([[_ONE | {"a": 1}, _TWO | {"a": 2}], [_TWO | {"a": 3}, _ONE | {"a": 4}]])
    monkeypatch.setattr(
        check,
        "request",
        lambda method, *_, **__: (
            check.Reply(200, body={"items": next(pages)}) if method == "GET" else check.Reply(403)
        ),
    )
    left = check.Left(tokens={"ada": "token-ada"}, other_association="/associations/2")
    check.require_refused(left, ["/list"], "POST", "/list")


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


@pytest.mark.parametrize("task", ["1", "5"], ids=["a fault of its own", "no such task"])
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
