"""The face test of stage 4a of split-the-themes (D-12): the public face of the commit-side rules.

Taken on ``develop`` before any move. A class records each public member's name, kind and
parameters ``(name, kind, default)``. Tasks 4.2 to 4.4 move code behind these faces and prove, by
this file, that nothing in the public surface changed.
"""

import pytest

from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidators,
    DeleteValidators,
)
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.reference_collections.services.reference_collections import (
    ReferenceCollections,
)
from tests.face_helpers import REQ, SELF, K, P, differences, face_of

_FACE_MEMBERS = (
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a face keeps its members",
)


def _req(*names: str) -> tuple:
    return tuple((name, P, REQ) for name in names)


def _method(*params: tuple, kind: str = "method") -> tuple:
    return (kind, params)


def _async(*params: tuple) -> tuple:
    return _method(*params, kind="async method")


_VALIDATORS_FACE = {
    "__init__": _method(SELF, *_req("view", "mapping", "folder"), ("files", P, "None")),
    "has_rules": ("property", ()),
    "applies_to": _method(SELF, *_req("cls_name")),
    "select": _method(SELF, *_req("root_iri", "type_iris")),
    "reader": _method(SELF, *_req("session", "context", "decode"), ("root", P, "None")),
    "model_class": _method(SELF, *_req("type_iris")),
}
TRANSFORMERS_FACE = {
    "__init__": _method(
        SELF,
        *_req("view", "mapping", "folder"),
        *((name, K, REQ) for name in ("decode", "written", "tenant_root")),
        ("files", K, "None"),
    ),
    "applies_to": _method(SELF, *_req("cls_name")),
    "select": _method(SELF, *_req("cls_name")),
    "reader": _method(SELF, *_req("session"), ("root", P, "None")),
    "model_class": _method(SELF, *_req("type_iris")),
    "decode_stored": _method(SELF, *_req("iri", "stored")),
}
GUARDS_FACE = {
    "__init__": _method(
        SELF,
        *_req("mapper", "models", "listings"),
        ("workflows", P, "None"),
        ("validators", K, "None"),
        ("delete_validators", K, "None"),
    ),
    "prepare": _async(
        SELF,
        *_req("session", "iri", "triples", "stored", "allowed_state"),
        ("allowed_assignees", K, "None"),
        ("context", K, REQ),
    ),
    "prepare_remove": _async(SELF, *_req("session", "iri", "if_version"), ("context", K, REQ)),
}
COLLECTIONS_FACE = {
    "__init__": _method(
        SELF,
        *_req("session"),
        *(
            (name, K, REQ)
            for name in (
                "view",
                "policy",
                "iris",
                "mapper",
                "models",
                "listings",
                "caller",
                "access",
            )
        ),
    ),
    "members": _async(SELF, *_req("collection"), ("deep", K, "False")),
    "member_source": _async(SELF, *_req("collection"), ("deep", K, "False")),
    "collections_of": _async(SELF, *_req("iri")),
    "delete_cascade": _async(SELF, *_req("collection", "if_version"), ("readable", K, "None")),
}


@pytest.mark.spec(*_FACE_MEMBERS)
@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        pytest.param(AggregateValidators, _VALIDATORS_FACE, id="AggregateValidators"),
        pytest.param(DeleteValidators, _VALIDATORS_FACE, id="DeleteValidators"),
        pytest.param(WriteTransformers, TRANSFORMERS_FACE, id="WriteTransformers"),
        pytest.param(WriteGuards, GUARDS_FACE, id="WriteGuards"),
        pytest.param(ReferenceCollections, COLLECTIONS_FACE, id="ReferenceCollections"),
    ],
)
def test_the_class_face_is_the_recorded_literal(subject, expected):
    """A class's face on today's code equals its literal; a difference names its member."""
    assert differences(face_of(subject), expected) == [], "the public face moved"
