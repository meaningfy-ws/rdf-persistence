"""The face test of stage 4b of split-the-themes (D-12): the public face of collaboration and the bus.

Taken on ``develop`` before any move. A class records each public member's name, kind and
parameters ``(name, kind, default)``, ``__init__`` included. Each of five modules (none has
``__all__``) records every public name it defines: a function as its face, a class by its own face,
a constant as its value, or its kind when the value is not a simple literal. Tasks 5.2 to 5.5 move
code behind these faces and prove, by this file, that every public name stays importable from its
present module with the same signature.
"""

import logging
import typing

import pytest

from rdf_persistence.collaboration.services import assignments, collaboration, discussion, workflows
from rdf_persistence.messaging.services import messagebus
from tests.face_helpers import REQ, SELF, VK, K, P, differences, face_of

_FACE_MEMBERS = (
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a face keeps its members",
)


def _req(*names: str) -> tuple:
    return tuple((name, P, REQ) for name in names)


def _kw(*names: str) -> tuple:
    return tuple((name, K, REQ) for name in names)


def _method(*params: tuple, kind: str = "method") -> tuple:
    return (kind, params)


def _async(*params: tuple) -> tuple:
    return _method(*params, kind="async method")


PROPERTY = ("property", ())
_COMMENT = _async(
    SELF,
    *_req("iri", "text"),
    ("audience", K, "()"),
    ("references", K, "()"),
    ("reply_to", K, "None"),
    ("command", K, "None"),
    ("anchor", K, "None"),
    ("transaction", K, "None"),
)
_ASSIGN = _async(SELF, *_req("iri", "principals"), *_kw("if_version"), ("command", K, "None"))

WORKFLOWS_FACE = {
    "__init__": _method(SELF, *_req("definitions", "view", "rules"), ("places", K, "()")),
    "require_consistent": _method(SELF, *_req("view", "rules")),
    "from_files": ("attribute", ()),  # a classmethod object, not callable on the class dict
    "for_class": _method(SELF, *_req("name")),
    "definitions": _method(SELF),
    "followed": _method(SELF),
    "for_iri": _method(SELF, *_req("class_iri")),
    "keep_state": _async(
        SELF,
        *_req("session", "iri", "triples", "stored", "allowed_state"),
        ("allowed_assignees", K, "None"),
    ),
    "of_types": _method(SELF, *_req("types")),
}
ASSIGNMENTS_FACE = {
    "__init__": _method(
        SELF,
        *_req("session"),
        *_kw("view", "policy", "mapper", "caller", "access", "workflows"),
        ("access_of", K, "None"),
    ),
    "assign": _ASSIGN,
    "change_self": _async(SELF, *_req("iri"), *_kw("take")),
    "assignments": _async(SELF, *_req("iri")),
    "release_unreadable": _async(SELF),
}
DISCUSSION_FACE = {
    "__init__": _method(
        SELF, *_req("session"), *_kw("view", "policy", "iris", "mapper", "caller", "access")
    ),
    "comment": _COMMENT,
    "thread": _async(SELF, *_req("iri")),
    "judged": _async(SELF, *_req("iri", "rows")),
}
COLLABORATION_FACE = {
    "__init__": _method(
        SELF,
        *_req("session"),
        *_kw("view", "policy", "iris", "mapper", "models", "listings", "caller", "access"),
        ("workflows", K, "None"),
        ("access_of", K, "None"),
    ),
    "session": PROPERTY,
    "tenant": PROPERTY,
    "prefixes": PROPERTY,
    "referrers": _async(SELF, *_req("iri"), ("class_name", K, "None"), ("slot", K, "None")),
    "readable_referrers": _async(SELF, *_req("iri", "rows")),
    "members": _async(SELF, *_req("collection"), ("deep", K, "False")),
    "collections_of": _async(SELF, *_req("iri")),
    "comment": _COMMENT,
    "thread": _async(SELF, *_req("iri")),
    "transition": _async(
        SELF,
        *_req("iri", "to"),
        *_kw("if_version"),
        ("comment", K, "None"),
        ("command", K, "None"),
    ),
    "transitions": _async(SELF, *_req("iri")),
    "assign": _ASSIGN,
    "take": _async(SELF, *_req("iri")),
    "drop": _async(SELF, *_req("iri")),
    "assignments": _async(SELF, *_req("iri")),
    "roles_held": _async(SELF, *_req("iri")),
    "delete_cascade": _async(SELF, *_req("collection", "if_version")),
}
MESSAGE_BUS_FACE = {
    "__init__": _method(
        SELF, *_req("commands", "observers"), ("limits", K, "None"), ("mapper", K, "None")
    ),
    "handle": _async(SELF, *_req("command", "collaboration")),
    "publish": _async(SELF, *_req("activity", "session")),
}
WORK_FACE = {
    "__init__": _method(
        SELF,
        *_req("session", "collaboration"),
        ("served", K, "None"),
        ("mapper", K, "None"),
        ("run", K, "None"),
    ),
    "unit_of_work": _method(SELF),
    "send": _async(SELF, *_req("command")),
}


def _constant(value: object) -> tuple:
    """A constant's face: its value when a simple literal, else its kind (a type path moves)."""
    if isinstance(value, logging.Logger):
        return ("logger", value.name)
    origin = typing.get_origin(value)
    if origin is not None:
        return ("type alias", getattr(origin, "__name__", type(origin).__name__))
    if isinstance(value, type(int | str)):  # a union alias such as ``URIRef | Literal``
        return ("type alias", "UnionType")
    return ("constant", value)


def _module_face(module, functions: tuple[str, ...], constants: tuple[str, ...]) -> dict:
    """{name: face} of the public names the module defines, from literal lists of names."""
    return {
        **{name: face_of(getattr(module, name))[name] for name in functions},
        **{name: _constant(getattr(module, name)) for name in constants},
    }


def _classes(module, *names: str) -> dict:
    """A class is recorded by its own face; here only that the module defines it as a class."""
    return {
        name: ("class", ()) if isinstance(getattr(module, name), type) else ("?", ())
        for name in names
    }


_STATE = _req("workflow", "state")
WORKFLOWS_MODULE_FACE = {
    "Object": ("type alias", "UnionType"),
    "CHANGED_BY_TRANSITION": ("constant", "the state is changed only by a transition"),
    "KEEPS_A_CLASS": ("constant", "an aggregate under a workflow keeps a class under it"),
    "TAKES_A_CLASS": (
        "constant",
        "an aggregate that takes a class under a workflow holds no state",
    ),
    "CHANGED_ASSIGNEES": (
        "constant",
        "the assignees are changed only by an assignment or a clearing transition",
    ),
    "TAKES_A_CLASS_ASSIGNED": (
        "constant",
        "an aggregate that takes a class under a workflow holds no assignees",
    ),
    "SEVERAL": ("constant", "the classes of an aggregate name more than one workflow"),
    "load_workflow": ("method", _req("path")),
    "workflow_file_problem": ("method", _req("workflow")),
    "state_iri": ("method", _STATE),
    "current_state": ("method", _req("workflow", "iri", "graph")),
    "assignees_of": ("method", _req("graph", "iri")),
    "with_root_values": ("method", _req("graph", "iri", "dropped", "added")),
    "workflow_of": ("method", _req("workflows", "iri", "graph")),
    "state_name": ("method", _req("workflow", "iri")),
    "Workflows": ("class", ()),
}
ASSIGNMENTS_MODULE_FACE = {
    "log": ("logger", "rdf_persistence.collaboration.services.assignments"),
    "ASSIGNMENT_CLASS": ("constant", "Assignment"),
    "AccessOf": ("type alias", "Callable"),
    "assignable_principals": ("method", _req("access", "policy", "tenant")),
    "Assignments": ("class", ()),
}
DISCUSSION_MODULE_FACE = {
    "COMMENT": ("constant", "Comment"),
    "dependent_records": ("method", _req("view")),
    "decode_typed": ("method", _req("mapper", "model", "type_iri", "iri", "graph")),
    "visible": ("method", _req("comments", "roles")),
    "moment_of": ("method", _req("when")),
    "Discussion": ("class", ()),
}
COLLABORATION_MODULE_FACE = {"Collaboration": ("class", ())}
MESSAGEBUS_MODULE_FACE = {
    "log": ("logger", "rdf_persistence.messaging.services.messagebus"),
    "Handler": ("type alias", "Callable"),
    "Observer": ("type alias", "Callable"),
    "command": ("method", (("cls", P, REQ), ("slots", VK, REQ))),
    "bootstrap": (
        "method",
        (
            ("commands", K, "None"),
            ("observers", K, "None"),
            ("limits", K, "None"),
            ("mapper", K, "None"),
            ("dependencies", VK, REQ),
        ),
    ),
    "Work": ("class", ()),
    "MessageBus": ("class", ()),
}

FACES = {
    "Workflows": (face_of(workflows.Workflows), WORKFLOWS_FACE),
    "Assignments": (face_of(assignments.Assignments), ASSIGNMENTS_FACE),
    "Discussion": (face_of(discussion.Discussion), DISCUSSION_FACE),
    "Collaboration": (face_of(collaboration.Collaboration), COLLABORATION_FACE),
    "MessageBus": (face_of(messagebus.MessageBus), MESSAGE_BUS_FACE),
    "Work": (face_of(messagebus.Work), WORK_FACE),
    "workflows module": (
        {
            **_module_face(
                workflows,
                (
                    "load_workflow",
                    "workflow_file_problem",
                    "state_iri",
                    "current_state",
                    "assignees_of",
                    "with_root_values",
                    "workflow_of",
                    "state_name",
                ),
                (
                    "Object",
                    "CHANGED_BY_TRANSITION",
                    "KEEPS_A_CLASS",
                    "TAKES_A_CLASS",
                    "CHANGED_ASSIGNEES",
                    "TAKES_A_CLASS_ASSIGNED",
                    "SEVERAL",
                ),
            ),
            **_classes(workflows, "Workflows"),
        },
        WORKFLOWS_MODULE_FACE,
    ),
    "assignments module": (
        {
            **_module_face(
                assignments,
                ("assignable_principals",),
                ("log", "ASSIGNMENT_CLASS", "AccessOf"),
            ),
            **_classes(assignments, "Assignments"),
        },
        ASSIGNMENTS_MODULE_FACE,
    ),
    "discussion module": (
        {
            **_module_face(
                discussion,
                ("dependent_records", "decode_typed", "visible", "moment_of"),
                ("COMMENT",),
            ),
            **_classes(discussion, "Discussion"),
        },
        DISCUSSION_MODULE_FACE,
    ),
    "collaboration module": (_classes(collaboration, "Collaboration"), COLLABORATION_MODULE_FACE),
    "messagebus module": (
        {
            **_module_face(messagebus, ("command", "bootstrap"), ("log", "Handler", "Observer")),
            **_classes(messagebus, "Work", "MessageBus"),
        },
        MESSAGEBUS_MODULE_FACE,
    ),
}


@pytest.mark.spec(*_FACE_MEMBERS)
@pytest.mark.parametrize("name", list(FACES))
def test_a_face_keeps_its_members(name):
    actual, expected = FACES[name]
    assert not differences(actual, expected), (
        f"{name}: the public face changed: {differences(actual, expected)}"
    )
