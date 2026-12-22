"""The face test of stage 1 of split-the-themes (D-12): the public face of the testkit, as literals.

Taken on ``develop`` before any move. A class or function records each public member's name, kind
and parameters ``(name, kind, default)``; a tool module records the kind of each name in its
``__all__``. Tasks 1.2 and 1.3 move code behind these faces and prove, by this file, that nothing
in the public surface changed.
"""

import types

import pytest

from rdf_persistence.testkit.fake_event_bus import InMemoryBroker, InMemoryEventBus
from rdf_persistence.testkit.fake_ports import FakeFileStore, FakeIdentity
from rdf_persistence.testkit.fake_reader import FakeAggregateReader
from rdf_persistence.testkit.fake_store import FakeStore
from rdf_persistence.testkit.fakes import fake_session
from rdf_persistence_test_control import changed_tests, run_queue, selection_data
from tests.face_helpers import REQ, SELF, K, P, differences, face_of

_FACE_MEMBERS = (
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a face keeps its members",
)
_TOOL_NAMES = (
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a tool face keeps its public names",
)


def _req(*names: str) -> tuple:
    return tuple((name, P, REQ) for name in names)


ATTRIBUTE = ("attribute", ())
# the public members the three instrumented fakes inherit from ``Instrumented``
INSTRUMENTED_FACE = {
    "on": ("method", (SELF, *_req("operation", "error"), ("times", P, "1"), ("after", P, "0"))),
    "sent": ("method", (SELF, *_req("operation"))),
}
FAKE_STORE_FACE = {
    **INSTRUMENTED_FACE,
    "OPERATIONS": ATTRIBUTE,
    "db_system_name": ATTRIBUTE,
    "__init__": ("method", (SELF,)),
    "after_read": ("method", (SELF, *_req("iri", "callback"), ("nth", K, "1"))),
    "create_dataset": ("async method", (SELF, *_req("name"))),
    "drop_dataset": ("async method", (SELF, *_req("name"))),
    "export_quads": ("async method", (SELF, *_req("dataset"))),
    "hold": (
        "async context manager",
        (SELF, *_req("operation", "until"), ("timeout", P, "5.0")),
    ),
    "import_quads": ("async method", (SELF, *_req("dataset", "nquads"))),
    "list_datasets": ("async method", (SELF,)),
    "put_graph": ("async method", (SELF, *_req("dataset", "graph_iri", "graph"))),
    "query": ("async method", (SELF, *_req("dataset", "sparql"))),
    "query_within": (
        "async method",
        (
            SELF,
            *_req("dataset", "sparql"),
            ("graphs", K, REQ),
            ("accept", K, REQ),
            ("timeout_seconds", K, REQ),
            ("max_bytes", K, REQ),
        ),
    ),
    "update": ("async method", (SELF, *_req("dataset", "sparql"))),
}
FAKE_FILE_STORE_FACE = {
    **INSTRUMENTED_FACE,
    "OPERATIONS": ATTRIBUTE,
    "__init__": ("method", (SELF, ("clock", P, "utc_now"))),
    "create_bucket": ("async method", (SELF, *_req("name"))),
    "delete": ("async method", (SELF, *_req("bucket", "key"))),
    "delete_bucket": ("async method", (SELF, *_req("name"))),
    "get": ("async method", (SELF, *_req("bucket", "key"))),
    "list_blobs": ("async method", (SELF, *_req("bucket"))),
    "list_buckets": ("async method", (SELF, *_req("prefix"))),
    "put": ("async method", (SELF, *_req("bucket", "key", "data"))),
    "read_into": ("async method", (SELF, *_req("bucket", "key", "sink"))),
    "write_from": ("async method", (SELF, *_req("bucket", "key", "source"))),
}
FAKE_IDENTITY_FACE = {
    **INSTRUMENTED_FACE,
    "OPERATIONS": ATTRIBUTE,
    "__init__": (
        "method",
        (SELF, ("accounts", P, "()"), ("roles", K, "None"), ("names", K, "None")),
    ),
    "disable": ("async method", (SELF, *_req("account_id"))),
    "display_names": ("async method", (SELF, *_req("account_ids"))),
    "enable": ("async method", (SELF, *_req("account_id"))),
    "find_by_email": ("async method", (SELF, *_req("email"))),
    "grant_global_role": ("async method", (SELF, *_req("account_id", "role"))),
    "list_accounts": ("async method", (SELF,)),
    "remove_global_role": ("async method", (SELF, *_req("account_id", "role"))),
}
FAKE_AGGREGATE_READER_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            ("aggregates", P, "()"),
            ("roots", K, REQ),
            ("unreadable", K, "()"),
            ("root", K, "None"),
            ("files", K, "None"),
        ),
    ),
    "aggregate": ("async method", (SELF, *_req("iri"))),
    "any_hidden_referrer": ("async method", (SELF, *_req("cls", "slot"))),
    "classes_of": ("async method", (SELF, *_req("iri"))),
    "file_content": ("async method", (SELF, *_req("iri"))),
    "find": ("async method", (SELF, *_req("cls"), ("equals", "VAR_KEYWORD", REQ))),
}
IN_MEMORY_BROKER_FACE = {"__init__": ("method", (SELF,))}
IN_MEMORY_EVENT_BUS_FACE = {
    "__init__": ("method", (SELF, *_req("broker"))),
    "close": ("async method", (SELF,)),
    "fail_next_publish": ("method", (SELF,)),
    "publish": ("async method", (SELF, *_req("envelope", "body"))),
    "start": ("async method", (SELF, *_req("receive"))),
}
FAKE_SESSION_FACE = {
    "fake_session": (
        "async context manager",
        (
            ("store", P, "None"),
            ("tenant_iri", K, "'https://example.org/tenants/fake'"),
            ("principal", K, "Principal(id='https://example.org/people/fake')"),
            ("clock", K, "utc_now"),
            ("iris", K, "<Iris instance>"),
            ("listings", K, "None"),
            ("keys", K, "()"),
            ("guards", K, "None"),
            ("dependent_records", K, "()"),
            ("record_activities", K, "True"),
            ("on_commit", K, "None"),
            ("removals", K, "None"),
            ("dependence", K, "()"),
            ("limits", K, "None"),
            ("database", K, "'fake'"),
        ),
    )
}
RUN_QUEUE_MAIN_FACE = {
    "main": (
        "method",
        (
            *_req("argv", "environ"),
            ("cpu_count", K, "cpu_count"),
            ("read_meminfo", K, "read_meminfo"),
            ("execute", K, "execvp"),
            ("sleep", K, "sleep"),
        ),
    )
}
RUN_QUEUE_WORKERS_FACE = {"workers": ("method", _req("cpus", "available_mb", "per_worker_mb"))}
RUN_QUEUE_NAMES = {"main": "function", "workers": "function"}
SELECTION_DATA_NAMES = {
    "CHECK_EXIT": "constant",
    "MESSAGES": "constant",
    "MISS_EXIT": "constant",
    "SEED_COMMIT": "constant",
    "check": "function",
    "check_file": "function",
    "current_packages": "function",
    "default_cache_dir": "function",
    "entry_name": "function",
    "main": "function",
    "restore": "function",
    "seed": "function",
    "store": "function",
    "swap": "function",
    "worktree_lock": "function",
}
CHANGED_TESTS_NAMES = {
    "Classifier": "class",
    "FALLBACK_EXIT": "constant",
    "GitError": "class",
    "UsageError": "class",
    "changed_files": "function",
    "changed_since": "function",
    "main": "function",
    "plan": "function",
    "seed_commit": "function",
    "select": "function",
}


@pytest.mark.spec(*_FACE_MEMBERS)
@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        pytest.param(FakeStore, FAKE_STORE_FACE, id="FakeStore"),
        pytest.param(FakeFileStore, FAKE_FILE_STORE_FACE, id="FakeFileStore"),
        pytest.param(FakeIdentity, FAKE_IDENTITY_FACE, id="FakeIdentity"),
        pytest.param(FakeAggregateReader, FAKE_AGGREGATE_READER_FACE, id="FakeAggregateReader"),
        pytest.param(InMemoryBroker, IN_MEMORY_BROKER_FACE, id="InMemoryBroker"),
        pytest.param(InMemoryEventBus, IN_MEMORY_EVENT_BUS_FACE, id="InMemoryEventBus"),
        pytest.param(fake_session, FAKE_SESSION_FACE, id="fake_session"),
        pytest.param(run_queue.main, RUN_QUEUE_MAIN_FACE, id="run_queue.main"),
        pytest.param(run_queue.workers, RUN_QUEUE_WORKERS_FACE, id="run_queue.workers"),
    ],
)
def test_the_face_is_the_recorded_literal(subject, expected):
    """TC-1.1a: the face on today's code equals its literal; a difference names its member."""
    assert differences(face_of(subject), expected) == [], "the public face moved"


@pytest.mark.spec(*_TOOL_NAMES)
@pytest.mark.parametrize(
    ("module", "expected"),
    [
        pytest.param(run_queue, RUN_QUEUE_NAMES, id="run_queue"),
        pytest.param(selection_data, SELECTION_DATA_NAMES, id="selection_data"),
        pytest.param(changed_tests, CHANGED_TESTS_NAMES, id="changed_tests"),
    ],
)
def test_the_tool_names_are_the_recorded_literal(module, expected):
    """TC-1.1a: each name in the tool's ``__all__`` is there with its recorded kind."""
    assert differences(face_of(module), expected) == [], "the public names of the tool moved"


@pytest.mark.spec(*_FACE_MEMBERS)
def test_a_planted_extra_keyword_names_its_member():
    """TC-1.1b: a copy of ``FakeStore`` with ``query(self, text, extra=None)`` fails naming query."""
    members = {k: v for k, v in vars(FakeStore).items() if k not in {"__dict__", "__weakref__"}}

    async def query(self, text, extra=None): ...

    members["query"] = query
    planted = type("FakeStore", FakeStore.__bases__, members)
    found = differences(face_of(planted), FAKE_STORE_FACE)
    assert len(found) == 1, f"expected one difference, got {found}"
    assert found[0].startswith("query:"), f"the difference does not name query: {found}"


@pytest.mark.spec(*_FACE_MEMBERS)
def test_a_planted_extra_keyword_on_an_inherited_member_names_it():
    """TC-1.1b: a base method that gained a keyword fails naming it, on the subclass that inherits it."""

    class Base:
        def run(self, item, extra=None): ...

    class Child(Base):
        def own(self): ...

    recorded = {
        "run": ("method", (SELF, *_req("item"))),
        "own": ("method", (SELF,)),
    }
    found = differences(face_of(Child), recorded)
    assert len(found) == 1, f"expected one difference, got {found}"
    assert found[0].startswith("run:"), f"the difference does not name run: {found}"
    assert "extra" in found[0], f"run is not shown as changed: {found}"


@pytest.mark.spec(*_TOOL_NAMES)
def test_a_planted_all_without_swap_names_swap():
    """TC-1.1c: an ``__all__`` that lost ``swap`` fails naming it."""
    planted = types.ModuleType("planted", selection_data.__doc__)
    for name in selection_data.__all__:
        setattr(planted, name, getattr(selection_data, name))
    planted.__all__ = [n for n in selection_data.__all__ if n != "swap"]
    found = differences(face_of(planted), SELECTION_DATA_NAMES)
    assert found == ["swap: missing"], f"expected swap to be named missing, got {found}"


@pytest.mark.spec(*_FACE_MEMBERS)
def test_a_callable_default_is_recorded_by_its_name():
    """TC-1.1d: ``clock=utc_now`` is recorded as ``utc_now``, never as an address."""
    clock = dict(
        (name, default) for name, _kind, default in face_of(fake_session)["fake_session"][1]
    )
    assert clock["clock"] == "utc_now", f"the clock default is recorded as {clock['clock']}"
