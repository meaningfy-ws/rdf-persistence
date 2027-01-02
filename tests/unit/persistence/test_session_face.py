"""The face test (split-the-session D-8): the public face of the session, as literals.

Every public member of ``Session`` and ``Transaction``, and ``open_session``, is recorded with its
name, its kind and, for a callable, its parameters as ``(name, kind, default)``. Annotations and
module paths are not recorded: a type that moves changes its path, not the face. Taken on
``develop`` at the start of stage 1; stage 2 changes it once, by the ``catalogue`` parameter.
"""

import inspect

import pytest

import rdf_persistence
from rdf_persistence.persistence.services import session as session_module
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.transaction import Transaction

pytestmark = pytest.mark.spec(
    "rp-package-boundaries",
    "A session's concerns live in their own modules behind one face",
    "the face keeps its members",
)

REQ = "<required>"
P = "POSITIONAL_OR_KEYWORD"
K = "KEYWORD_ONLY"
PO = "POSITIONAL_ONLY"
VK = "VAR_KEYWORD"
SELF = ("self", P, REQ)


def _default(value: object) -> str:
    if value is inspect.Parameter.empty:
        return REQ
    if callable(value) and hasattr(value, "__qualname__"):
        return value.__qualname__
    text = repr(value)
    # an instance default prints its address, which changes per run: record its type instead
    return f"<{type(value).__qualname__} instance>" if " at 0x" in text else text


def _parameters(function) -> tuple:
    return tuple(
        (p.name, p.kind.name, _default(p.default))
        for p in inspect.signature(function).parameters.values()
    )


def _kind(function) -> str:
    inner = getattr(function, "__wrapped__", None)
    if inner is not None and inspect.isasyncgenfunction(inner):
        return "async context manager"
    if inspect.isasyncgenfunction(function):
        return "async generator"
    if inspect.iscoroutinefunction(function):
        return "async method"
    return "method"


def face_of(obj) -> dict:
    """Name -> (kind, parameters) for a class's public members (and ``__init__``), or a function."""
    if not inspect.isclass(obj):
        return {obj.__name__: (_kind(obj), _parameters(obj))}
    face = {}
    for name, raw in vars(obj).items():
        if name.startswith("_") and name != "__init__":
            continue
        if isinstance(raw, property):
            face[name] = ("property", ())
        elif callable(raw):
            face[name] = (_kind(raw), _parameters(raw))
        else:
            face[name] = ("attribute", ())
    return face


def differences(actual: dict, expected: dict) -> list[str]:
    """One line per member that differs, each naming the member."""
    lines = [f"{n}: missing" for n in expected if n not in actual]
    lines += [f"{n}: unexpected member" for n in actual if n not in expected]
    lines += [
        f"{n}: {actual[n]} != {expected[n]}"
        for n in expected
        if n in actual and actual[n] != expected[n]
    ]
    return lines


SESSION_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            ("store", P, REQ),
            ("database", K, REQ),
            ("tenant_iri", K, REQ),
            ("principal", K, REQ),
            ("clock", K, REQ),
            ("iris", K, "<Iris instance>"),
            ("listings", K, "None"),
            ("keys", K, "()"),
            ("guards", K, "None"),
            ("dependent_records", K, "()"),
            ("refused_types", K, "frozenset()"),
            ("allowed_types", K, "None"),
            ("record_activities", K, "True"),
            ("on_commit", K, "None"),
            ("removals", K, "None"),
            ("may_read", K, "None"),
            ("dependence", K, "()"),
            ("limits", K, "None"),
            ("guard", K, "None"),
            ("catalogue", K, "None"),
            ("comment_classes", K, "()"),
        ),
    ),
    "add_graph": (
        "async method",
        (
            SELF,
            ("iri", P, REQ),
            ("triples", P, REQ),
            ("loaded_graphs", P, "()"),
            ("served", P, "None"),
        ),
    ),
    "assignees": ("async method", (SELF, ("root", P, REQ))),
    "catalogue": ("property", ()),
    "completed": ("async method", (SELF, ("iri", P, REQ), ("body", P, REQ), ("stored", K, "None"))),
    "database": ("property", ()),  # file-routes-per-class D-9: also names the tenant's file bucket
    "dependence": ("property", ()),
    "find": ("async method", (SELF, ("cls", P, REQ), ("equals", VK, REQ))),
    "find_graphs": (
        "async generator",
        (("self", PO, REQ), ("cls", PO, REQ), ("hidden", PO, REQ), ("equals", VK, REQ)),
    ),
    "get_graph": ("async method", (SELF, ("iri", P, REQ))),
    "get_graphs": ("async method", (SELF, ("iris", P, REQ))),
    "graphs_with": ("async method", (SELF, ("predicate", P, REQ), ("obj", P, "None"))),
    "guard": ("property", ()),
    "head_graph": ("async method", (SELF, ("iri", P, REQ), ("sample", K, REQ))),
    "heads": ("async method", (SELF, ("iris", P, REQ))),
    "key_duplicates": ("async method", (SELF,)),
    "load_graph": (
        "async method",
        (SELF, ("iri", P, REQ), ("data", P, REQ), ("rdf_format", K, REQ)),
    ),
    "loaded_graph": ("async method", (SELF, ("iri", P, REQ), ("graph_iri", P, REQ))),
    "loaded_graphs": ("async method", (SELF, ("iri", P, REQ))),
    "matches": (
        "async method",
        (SELF, ("iri", P, REQ), ("class_iri", P, REQ), ("conditions", P, REQ)),
    ),
    "max_roots": ("property", ()),
    "may_read": ("property", ()),
    "named_file_keys": ("async method", (SELF, ("keys", P, REQ))),
    "not_aggregates": ("method", (SELF, ("iris", P, REQ))),
    "now": ("method", (SELF,)),
    "page": ("async method", (SELF, ("plan", P, REQ))),
    "outbox": ("property", ()),  # oversized-modules 3.5: the eight activity delegates went (DEC-9)
    "principal": ("property", ()),
    "referrer_rows": ("async method", (SELF, ("iri", P, REQ))),
    "remove": (
        "async method",
        (
            SELF,
            ("iri", P, REQ),
            ("if_version", P, REQ),
            ("served", P, "None"),
            ("readable", K, "None"),
        ),
    ),
    "replace_graph": (
        "async method",
        (
            SELF,
            ("iri", P, REQ),
            ("triples", P, REQ),
            ("if_version", P, REQ),
            ("loaded_graphs", P, "None"),
            ("served", P, "None"),
        ),
    ),
    "root_texts": ("async method", (SELF, ("iris", P, REQ), ("predicate", P, REQ))),
    "root_values": ("async method", (SELF, ("iri", P, REQ), ("predicates", P, REQ))),
    "stored_graph": ("async method", (SELF, ("iri", P, REQ))),
    "tenant": ("property", ()),
    "transaction": (
        "async context manager",
        (SELF, ("served", P, "None"), ("readable", K, "None")),
    ),
}

TRANSACTION_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            ("parts", P, REQ),
            ("session", P, REQ),
            ("served", P, "None"),
            ("readable", P, "None"),
        ),
    ),
    "add_graph": (
        "async method",
        (SELF, ("iri", P, REQ), ("triples", P, REQ), ("loaded_graphs", P, "()")),
    ),
    "collected_triples": ("method", (SELF, ("iri", P, REQ))),
    "commit": ("async method", (SELF,)),
    "probe": ("property", ()),  # #932: what a verb that checks a target of the same commit may ask
    "remove": ("async method", (SELF, ("iri", P, REQ), ("if_version", P, REQ))),
    "removes": ("method", (SELF, ("iri", P, REQ))),
    "replace_graph": (
        "async method",
        (
            SELF,
            ("iri", P, REQ),
            ("triples", P, REQ),
            ("if_version", P, REQ),
            ("loaded_graphs", P, "None"),
        ),
    ),
}

OPEN_SESSION_FACE = {
    "open_session": (
        "async context manager",
        (
            ("store", P, REQ),
            ("database", K, REQ),
            ("tenant_iri", K, REQ),
            ("principal", K, REQ),
            ("clock", K, "utc_now"),
            ("iris", K, "<Iris instance>"),
            ("listings", K, "None"),
            ("keys", K, "()"),
            ("guards", K, "None"),
            ("dependent_records", K, "()"),
            ("refused_types", K, "frozenset()"),
            ("allowed_types", K, "None"),
            ("record_activities", K, "True"),
            ("on_commit", K, "None"),
            ("removals", K, "None"),
            ("may_read", K, "None"),
            ("dependence", K, "()"),
            ("limits", K, "None"),
            ("guard", K, "None"),
            ("catalogue", K, "None"),
            ("comment_classes", K, "()"),
        ),
    )
}


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        pytest.param(Session, SESSION_FACE, id="Session"),
        pytest.param(Transaction, TRANSACTION_FACE, id="Transaction"),
        pytest.param(open_session, OPEN_SESSION_FACE, id="open_session"),
    ],
)
def test_the_face_is_the_recorded_literal(subject, expected):
    """TC-1.1a: the face on develop equals its literal; a difference names its member."""
    assert differences(face_of(subject), expected) == [], "the public face of the session moved"


@pytest.mark.spec(
    "rp-package-boundaries",
    "An oversized service module lives in parts behind its face",
    "a moved name is not re-exported",
)
def test_open_session_is_not_re_exported_by_the_session_module():
    assert not hasattr(session_module, "open_session"), "session.py still holds open_session"
    assert rdf_persistence.open_session is open_session, "the root name is another object"


@pytest.mark.spec(
    "rp-package-boundaries", "A session's concerns live in their own modules behind one face"
)
def test_session_records_35_public_members():
    """Accept: 34 ``Session`` members of B4 plus ``guard`` and ``assignees`` (enforcement-in-the-core), ``completed`` (fine-grained-access D-5), ``database`` (file-routes-per-class D-9), ``outbox``, less the outbox's eight (oversized-modules DEC-9, ``history`` of model-extension D-6 among them), ``head_graph`` (listing-query-cost D-3) and ``get_graphs`` (#1251), ``__init__`` apart."""
    assert len([n for n in SESSION_FACE if n != "__init__"]) == 35, "the literal lost a member"


OUTBOX_NAMES = (
    "activities",
    "history",
    "pending_activities",
    "relayed_since",
    "offered_activities",
    "mark_offered",
    "mark_relayed",
    "mark_failed",
    "activity_iri",
    "is_recorded",
)


@pytest.mark.spec(
    "rp-package-boundaries",
    "An oversized service module lives in parts behind its face",
    "the outbox is read through its part",
)
@pytest.mark.parametrize("name", OUTBOX_NAMES)
def test_the_outbox_is_read_through_its_part(name):
    session = Session(
        None, database="t", tenant_iri="https://example.org/t", principal=None, clock=None
    )
    assert callable(getattr(session.outbox, name)), f"session.outbox has no {name}"
    assert not hasattr(Session, name), f"Session still has {name}"


def _planted(change: str):
    """A copy of ``Session`` with one change planted."""
    members = {k: v for k, v in vars(Session).items() if k not in {"__dict__", "__weakref__"}}
    if change == "extra":

        async def get_graph(self, iri, extra=None): ...

        members["get_graph"] = get_graph
    else:
        del members[change]
    return type("Session", Session.__bases__, members)


@pytest.mark.parametrize(
    ("change", "member", "wording"),
    [
        pytest.param("extra", "get_graph", "!=", id="extra-keyword"),
        pytest.param("heads", "heads", "missing", id="missing-member"),
    ],
)
def test_a_planted_difference_names_its_member(change, member, wording):
    """TC-1.1b, TC-1.1c: the comparison reports the member that differs."""
    found = differences(face_of(_planted(change)), SESSION_FACE)
    assert len(found) == 1, f"expected one difference, got {found}"
    assert found[0].startswith(f"{member}:"), f"the difference does not name {member}: {found}"
    assert wording in found[0], f"the difference is not a {wording!r}: {found}"
