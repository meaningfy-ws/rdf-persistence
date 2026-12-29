"""The face tests of oversized-modules (D-7): what stays on a face, taken on the unmoved code.

``Documents`` is recorded by ``test_api_faces.py``, so it has no second literal here.
"""

import json
from datetime import UTC, datetime

import pytest

from rdf_persistence.api.entrypoints import problems
from rdf_persistence.api.entrypoints.kit_wiring import wire
from rdf_persistence.api.entrypoints.problem_kinds import KINDS
from rdf_persistence.api.services import reference_check
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.stored_classes import StoredClasses
from rdf_persistence.api.services.write_planning import WritePlanning
from rdf_persistence.api.services.write_transforms import WriteTransforms
from rdf_persistence.api.services.written_triples import WrittenTriples
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.face_helpers import REQ, SELF, K, P, differences, face_of
from tests.toy import TOY_SCHEMA
from tests.unit.api.iri_policy_helpers import TenancyDouble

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

_TENANT = ("tenant", P, REQ)
_PRINCIPAL = ("principal", P, REQ)
_CLS = ("cls", P, REQ)
_IRI = ("iri", P, REQ)
_DATA = (("data", P, REQ), ("media_type", P, REQ))
_AS = ("represented_as", P, "'application/json'")
_GUARD = ("guard", K, REQ)

AGGREGATES_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            ("documents", P, REQ),
            ("tenancy", P, REQ),
            ("iris", P, "<Iris instance>"),
            ("transformers", K, "None"),
        ),
    ),
    "iri_of": ("method", (SELF, _TENANT, ("rp_path", P, REQ), ("aggregate_id", P, REQ))),
    "transforms": ("method", (SELF, _CLS)),
    "read": ("async method", (SELF, _TENANT, _PRINCIPAL, _IRI, _CLS, _GUARD)),
    "create": (
        "async method",
        (SELF, _TENANT, _PRINCIPAL, _CLS, ("rp_path", P, REQ), *_DATA, _AS, _GUARD),
    ),
    "replace": (
        "async method",
        (SELF, _TENANT, _PRINCIPAL, _CLS, _IRI, *_DATA, ("if_version", P, REQ), _AS, _GUARD),
    ),
    "update": (
        "async method",
        (
            SELF,
            _TENANT,
            _PRINCIPAL,
            _CLS,
            _IRI,
            ("body", P, REQ),
            ("if_version", P, REQ),
            _GUARD,
            ("max_bytes", K, "None"),
        ),
    ),
    "remove": (
        "async method",
        (
            SELF,
            _TENANT,
            _PRINCIPAL,
            _IRI,
            ("if_version", P, REQ),
            _CLS,
            ("readable", K, "None"),
            _GUARD,
        ),
    ),
    "write_all": (
        "async method",
        (
            SELF,
            _TENANT,
            _PRINCIPAL,
            ("writes", P, REQ),
            ("at", K, REQ),
            _GUARD,
            ("readable", K, REQ),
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
        pytest.param([Aggregates], AGGREGATES_FACE, id="aggregates"),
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


TENANT = "https://example.org/tenants/t1"
ADA = Principal(id="https://example.org/people/ada")


def _recording(monkeypatch, calls: list[str], owner: object, name: str, label: str) -> None:
    """``owner.name`` as before, each call noted in ``calls`` as ``label``."""
    original = getattr(owner, name)

    def noted(*args, **kwargs):
        calls.append(label)
        return original(*args, **kwargs)

    monkeypatch.setattr(owner, name, noted)


@KEEPS_MEMBERS
def test_the_parts_of_aggregates_hold_the_moved_helpers():
    parts = (StoredClasses, WriteTransforms, WrittenTriples, WritePlanning)
    found = [sorted(set(face_of(part)) - {"__init__"}) for part in parts]
    assert found == [
        ["replace_class", "replacement", "require_class", "require_own_parts"],
        ["transformed", "transforms"],
        ["replace_triples", "require_no_parts", "triples", "update_body"],
        ["plan", "write_all"],
    ], "a helper is not on its part"


@KEEPS_MEMBERS
async def test_a_write_keeps_the_order_of_its_calls(documents: Documents, monkeypatch):
    calls: list[str] = []

    def transformer(old: object, body: dict, who: object, reader: object) -> dict:
        calls.append("transform")
        return {"label": "derived"}

    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    session = Session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=ADA,
        clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
        iris=DEFAULT_IRIS,
    )
    transformers = WriteTransformers(
        load_schema(TOY_SCHEMA),
        {"Author": [transformer]},
        TOY_SCHEMA.parent,
        decode=lambda *args: None,
        written=["Author"],
        tenant_root="Library",
    )
    aggregates = Aggregates(
        documents,
        TenancyDouble(lambda: session),  # type: ignore[arg-type]
        transformers=transformers,
    )
    cls = documents.aggregates["authors"]
    body = json.dumps({"description": "d"}).encode()
    iri, _ = await aggregates.create(TENANT, ADA, cls, "authors", body, JSON, guard=None)
    _recording(monkeypatch, calls, documents, "serves", "class")
    _recording(monkeypatch, calls, reference_check, "unmet_references", "references")
    _recording(monkeypatch, calls, Transaction, "add_graph", "add")
    _recording(monkeypatch, calls, Transaction, "replace_graph", "replace")

    calls.clear()
    with pytest.raises(Conflict):
        await aggregates.replace(TENANT, ADA, cls, iri, body, JSON, "stale", guard=None)
    stale = list(calls)

    calls.clear()
    write = PlannedWrite(
        planned_method=WriteMethod.POST, planned_rp_path="authors", planned_body=body.decode()
    )
    await aggregates.write_all(TENANT, ADA, [write, write], at=lambda i: None, guard=None,
                               readable=None)  # fmt: skip

    # a stale version is refused by the commit: the transform has run, the references are not read
    assert stale == ["class", "transform", "class", "replace"], "replace changed its order"
    assert calls == ["transform", "transform", "add", "add", "references"], "write_all changed"
