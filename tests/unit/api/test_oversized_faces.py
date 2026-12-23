"""The face tests of oversized-modules (D-7): what stays on a face, taken on the unmoved code.

``Documents`` is recorded by ``test_api_faces.py``, so it has no second literal here.
"""

import json

import pytest

from rdf_persistence.api.entrypoints import problems
from rdf_persistence.api.entrypoints.kit_wiring import wire
from rdf_persistence.api.entrypoints.problem_kinds import KINDS
from tests.face_helpers import REQ, K, P, differences, face_of

REQUIREMENT = "An oversized service module lives in parts behind its face"
KEEPS_MEMBERS = pytest.mark.spec("rp-package-boundaries", REQUIREMENT, "a face keeps its members")
BASE = "https://example.org/library/"

_BASE = ("base", P, REQ)
_ERROR = ("error", P, REQ)
_PROBLEMS_OF_RULES = ("refusal_problems", P, REQ)
_LOCATE = ("locate", P, "None")

PROBLEMS_FACE = {
    "problem_for": ("method", (_BASE, ("kind", P, REQ), ("detail", P, "None"))),
    "in_use_problem": ("method", (_BASE, _ERROR, _LOCATE)),
    "prefix_problem": ("method", (_BASE, _ERROR)),
    "structured_problem": ("method", (_BASE, _ERROR, _LOCATE)),
    "problem_response": ("method", (("problem", P, REQ), ("headers", P, "None"))),
    "validation_detail": ("method", (_ERROR,)),
    "refusal_response": ("method", (_BASE, _ERROR, _PROBLEMS_OF_RULES)),
    "refusal_problem": ("method", (_BASE, _ERROR, _PROBLEMS_OF_RULES)),
    "problem_of": (
        "method",
        (_ERROR, ("base", K, REQ), ("locate", K, REQ), ("refusal_problems", K, REQ)),
    ),
    "marked": ("method", (("request", P, REQ), ("response", P, REQ))),
    "install_problem_handlers": (
        "method",
        (("app", P, REQ), _BASE, _LOCATE, ("refusal_problems", K, "()")),
    ),
}

WIRE_FACE = {
    "wire": (
        "method",
        tuple(
            (name, K, REQ)
            for name in [
                "schema",
                "generated",
                "store",
                "files",
                "identity",
                "verifier",
                "rules",
                "settings",
                "migrations",
                "prefix",
                "id_source",
                "grant_validators",
                "root_validators",
                "aggregate_validators",
                "delete_validators",
                "write_transformers",
                "workflows",
                "stores",
                "event_bus",
                "toolkit",
                "refusal_problems",
                "on_commit",
            ]
        ),
    ),
}

# slug, title, status of every kind, as answered before the split
ANSWERS = [
    ("invalid-token", "Invalid token", 401),
    ("forbidden", "Forbidden", 403),
    ("not-found", "Not found", 404),
    ("conflict", "Version conflict", 409),
    ("key-conflict", "Key conflict", 409),
    ("refused", "Refused", 409),
    ("in-use", "In use", 409),
    ("precondition-required", "Precondition required", 428),
    ("invalid-body", "Invalid body", 422),
    ("not-acceptable", "Not acceptable", 406),
    ("unsupported-media-type", "Unsupported media type", 415),
    ("bad-query", "Bad query", 400),
    ("unavailable", "Service unavailable", 503),
    ("tenant-behind", "Tenant behind its schema", 503),
    ("payload-too-large", "Payload too large", 413),
    ("method-not-allowed", "Method not allowed", 405),
    ("internal-error", "Internal error", 500),
    ("invalid-prefix-declaration", "Invalid prefix declaration", 422),
    ("prefix-taken", "Prefix taken", 409),
]


@KEEPS_MEMBERS
@pytest.mark.parametrize(
    ("subjects", "expected"),
    [
        pytest.param([getattr(problems, n) for n in PROBLEMS_FACE], PROBLEMS_FACE, id="problems"),
        pytest.param([wire], WIRE_FACE, id="kit_wiring"),
    ],
)
def test_the_face_keeps_its_members(subjects, expected):
    found = {name: member for subject in subjects for name, member in face_of(subject).items()}
    assert differences(found, expected) == [], "the face moved"


@KEEPS_MEMBERS
def test_the_problems_face_keeps_its_constants():
    found = (problems.WWW_AUTHENTICATE, problems.BEARER, problems.PROBLEMS_PATH)
    assert found == ("WWW-Authenticate", "Bearer", "problems/"), "a constant of the face changed"


@pytest.mark.spec("rp-package-boundaries", REQUIREMENT, "a problem answer keeps its bytes")
def test_every_problem_kind_answers_as_recorded():
    found = [
        json.loads(problems.problem_response(problems.problem_for(BASE, kind)).body)
        for kind in KINDS
    ]
    expected = [
        {"type": f"{BASE}problems/{slug}", "title": title, "status": status}
        for slug, title, status in ANSWERS
    ]
    assert sorted(found, key=str) == sorted(expected, key=str), "a problem answer changed"
