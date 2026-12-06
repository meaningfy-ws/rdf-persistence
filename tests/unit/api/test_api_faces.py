"""The face test of split-the-api-kit (DD-5): the public face of the API kit, as literals.

Every public member of ``Documents``, ``ServiceKit`` and ``DocumentApi``, and the functions
``build_router``, ``install_openapi`` and ``install_service``, is recorded with its name, its kind and,
for a callable, its parameters as ``(name, kind, default)``. Annotations and module paths are not
recorded. Taken on ``develop`` before any move; the pure moves of this change prove by this file
that the surface did not change. The served OpenAPI is held by ``test_openapi_served.py``.
Public instance attributes set in ``ServiceKit.__init__`` are not recorded: ``face_of`` reads the
class, and building a kit needs a store and a schema (left out on purpose).
"""

import pytest

from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.openapi import install_openapi
from rdf_persistence.api.entrypoints.router import DocumentApi, build_router
from rdf_persistence.api.entrypoints.service import install_service
from rdf_persistence.api.services.documents import Documents
from tests.face_helpers import REQ, SELF, VK, K, P, differences, face_of

pytestmark = pytest.mark.spec(
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a face keeps its members",
)

DOCUMENTS_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            ("view", P, REQ),
            ("folder", P, REQ),
            ("iris", P, "<Iris instance>"),
            ("limits", K, "None"),
        ),
    ),
    "aggregates": ("attribute", ()),
    "body_class": ("method", (SELF, ("body", P, REQ), ("cls", P, REQ))),
    "expand": ("method", (SELF, ("body", P, REQ), ("cls", P, REQ))),
    "expand_iri": ("method", (SELF, ("text", P, REQ))),
    "family": ("method", (SELF, ("cls", P, REQ))),
    "field_names": ("method", (SELF, ("cls", P, REQ))),
    "frame": ("method", (SELF, ("graph", P, REQ), ("cls", P, REQ))),
    "framed_body": (
        "async method",
        (
            SELF,
            ("data", P, REQ),
            ("cls", P, REQ),
            ("iri", P, REQ),
            ("creating", K, REQ),
            ("tenant", K, REQ),
        ),
    ),
    "internal_values": ("method", (SELF, ("stored", P, REQ), ("replacement", P, REQ))),
    "parse": (
        "async method",
        (
            SELF,
            ("data", P, REQ),
            ("media_type", P, REQ),
            ("cls", P, REQ),
            ("iri", P, REQ),
            ("creating", K, REQ),
            ("tenant", K, REQ),
        ),
    ),
    "plain_body": ("method", (SELF, ("data", P, REQ))),
    "render": (
        "async method",
        (SELF, ("stored", P, REQ), ("graph_iri", P, REQ), ("cls", P, REQ), ("media_type", P, REQ)),
    ),
    "rendered_class": ("method", (SELF, ("types", P, REQ), ("cls", P, "None"))),
    "require_form": ("method", (("triples", P, REQ), ("media_type", P, REQ))),
    "require_frames": ("method", (SELF,)),
    "served_class": ("method", (SELF, ("types", P, REQ))),
    "serves": ("method", (SELF, ("cls", P, REQ), ("types", P, REQ))),
    "stored_class": ("method", (SELF, ("cls", P, REQ), ("types", P, REQ))),
    "summaries": (
        "async method",
        (SELF, ("items", P, REQ), ("cls", P, REQ), ("fields", K, "None"), ("readable", K, "None")),
    ),
    "summary_predicates": (
        "method",
        (SELF, ("cls", P, REQ), ("fields", P, "None"), ("readable", P, "None")),
    ),
    "tenant_root": ("attribute", ()),
    "validate": ("async method", (SELF, ("graph", P, REQ))),
}

_KIT_KEYWORDS = (
    ("schema", K, REQ),
    ("generated", K, REQ),
    ("store", K, REQ),
    ("files", K, REQ),
    ("identity", K, "None"),
    ("verifier", K, REQ),
    ("rules", K, REQ),
    ("settings", K, REQ),
    ("migrations", K, REQ),
    ("prefix", K, "''"),
    ("id_source", K, "draw_id"),
    ("grant_validators", K, "()"),
    ("root_validators", K, "()"),
    ("aggregate_validators", K, "{}"),
    ("delete_validators", K, "{}"),
    ("write_transformers", K, "{}"),
    ("workflows", K, "()"),
)

SERVICE_KIT_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            *_KIT_KEYWORDS,
            ("stores", K, "{}"),
            ("event_bus", K, "None"),
            ("toolkit", K, "None"),
            ("refusal_problems", K, "()"),
        ),
    ),
    "aggregates_with": (
        "async generator",
        (SELF, ("checked", P, REQ), ("cls", P, REQ), ("equals", VK, REQ)),
    ),
    "application_iri": ("method", (SELF, ("cls", P, REQ))),
    "application_session": ("method", (SELF, ("principal", P, REQ))),
    "authorise": ("method", (SELF, ("checked", P, REQ), ("iri", P, REQ), ("action", P, REQ))),
    "bucket_of": ("async method", (SELF, ("tenant", P, REQ))),
    "caller_of": ("method", (("checked", P, REQ),)),
    "caller_session": (
        "method",
        (SELF, ("caller", P, REQ), ("tenant_id", P, REQ), ("action", P, "<Action.READ: 'read'>")),
    ),
    "checked_session": ("method", (SELF, ("caller", P, REQ), ("access", P, REQ))),
    "collaboration": ("async context manager", (SELF, ("authorised", P, REQ))),
    "dump_tenant": ("async method", (SELF, ("tenant", P, REQ), ("out", P, REQ))),
    "guard": ("method", (SELF, ("caller", P, REQ), ("access", P, REQ))),
    "lookup": (
        "async method",
        (
            SELF,
            ("tenant", P, REQ),
            ("caller", P, REQ),
            ("text", P, REQ),
            ("types", P, "None"),
            ("limit", P, "20"),
        ),
    ),
    "lookups": ("property", ()),
    "readable_by": ("method", (SELF, ("caller", P, REQ), ("access", P, REQ))),
    "receive": ("async method", (SELF, ("envelope", P, REQ), ("body", P, REQ))),
    "release_assignees": ("async method", (SELF, ("tenant", P, REQ), ("caller", P, REQ))),
    "release_assignees_everywhere": ("async method", (SELF,)),
    "remove_with_files": (
        "async method",
        (
            SELF,
            ("tenant", P, REQ),
            ("principal", P, REQ),
            ("iri", P, REQ),
            ("if_version", P, REQ),
            ("readable", K, "None"),
            ("guard", K, "None"),
        ),
    ),
    "require": (
        "async method",
        (SELF, ("authorization", P, REQ), ("tenant_id", P, REQ), ("action", P, REQ)),
    ),
    "require_aggregate": (
        "async method",
        (
            SELF,
            ("authorization", P, REQ),
            ("tenant_id", P, REQ),
            ("rp_path", P, REQ),
            ("aggregate_id", P, REQ),
            ("action", P, REQ),
        ),
    ),
    "require_application": ("async method", (SELF, ("authorization", P, REQ), ("action", P, REQ))),
    "require_principal": (
        "async method",
        (SELF, ("tenant", P, REQ), ("principal", P, REQ), ("action", P, REQ), ("agent", K, REQ)),
    ),
    "require_tenant_creator": ("method", (SELF, ("caller", P, REQ))),
    "restore_tenant": (
        "async method",
        (SELF, ("src", P, REQ), ("creator", P, REQ), ("store", K, "'default'")),
    ),
    "rules": ("property", ()),
    "session": ("method", (SELF, ("tenant", P, REQ), ("principal", P, REQ))),
    "set_grants": (
        "async method",
        (
            SELF,
            ("tenant", P, REQ),
            ("grants", P, REQ),
            ("if_version", P, REQ),
            ("principal", P, REQ),
        ),
    ),
    "store_of": ("async method", (SELF, ("tenant", P, REQ))),
    "sweep_tenant": (
        "async method",
        (
            SELF,
            ("tenant", P, REQ),
            ("remove", K, "False"),
            ("remove_blobs", K, "False"),
            ("older_than", K, "datetime.timedelta(seconds=3600)"),
        ),
    ),
    "tenant_iri": ("method", (SELF, ("tenant_id", P, REQ))),
}

_REQUEST_CALLER = (SELF, ("request", P, REQ), ("caller", P, REQ))

DOCUMENT_API_FACE = {
    "__init__": ("method", (SELF, ("kit", P, REQ), ("cls", P, REQ), ("cascades", K, "False"))),
    "collections": ("async method", (*_REQUEST_CALLER, ("checked", P, REQ))),
    "create": (
        "async method",
        (*_REQUEST_CALLER, ("access", P, REQ), ("rp_path", P, REQ)),
    ),
    "listing": ("async method", (*_REQUEST_CALLER, ("access", P, REQ))),
    "members": ("async method", (*_REQUEST_CALLER, ("checked", P, REQ))),
    "read": ("async method", (*_REQUEST_CALLER, ("access", P, REQ), ("iri", P, REQ))),
    "referrers": ("async method", (*_REQUEST_CALLER, ("checked", P, REQ))),
    "remove": ("async method", (*_REQUEST_CALLER, ("checked", P, REQ))),
    "replace": ("async method", (*_REQUEST_CALLER, ("access", P, REQ), ("iri", P, REQ))),
    "transition": ("async method", (*_REQUEST_CALLER, ("checked", P, REQ))),
    "transitions": ("async method", (SELF, ("request", P, REQ), ("checked", P, REQ))),
}

BUILD_ROUTER_FACE = {
    "build_router": ("method", (("kit", P, REQ), ("declined_moves", P, "frozenset()"))),
}

INSTALL_OPENAPI_FACE = {
    "install_openapi": ("method", (("app", P, REQ), ("kit", P, REQ))),
}

INSTALL_SERVICE_FACE = {
    "install_service": (
        "method",
        (
            ("app", P, REQ),
            *_KIT_KEYWORDS,
            ("bus", K, "None"),
            ("stores", K, "{}"),
            ("event_bus", K, "None"),
            ("toolkit", K, "None"),
            ("refusal_problems", K, "()"),
            ("declined_moves", K, "()"),
        ),
    ),
}


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        pytest.param(Documents, DOCUMENTS_FACE, id="Documents"),
        pytest.param(ServiceKit, SERVICE_KIT_FACE, id="ServiceKit"),
        pytest.param(DocumentApi, DOCUMENT_API_FACE, id="DocumentApi"),
        pytest.param(build_router, BUILD_ROUTER_FACE, id="build_router"),
        pytest.param(install_openapi, INSTALL_OPENAPI_FACE, id="install_openapi"),
        pytest.param(install_service, INSTALL_SERVICE_FACE, id="install_service"),
    ],
)
def test_the_face_is_the_recorded_literal(subject, expected):
    """TC-1.1a: the face on this commit equals its literal; a difference names its member."""
    assert differences(face_of(subject), expected) == [], "the public face of the API kit moved"


def _planted():
    """A copy of ``ServiceKit`` whose ``dump_tenant`` takes one more keyword parameter."""
    members = {k: v for k, v in vars(ServiceKit).items() if k not in {"__dict__", "__weakref__"}}

    async def dump_tenant(self, tenant, out, extra=None): ...

    members["dump_tenant"] = dump_tenant
    return type("ServiceKit", ServiceKit.__bases__, members)


def test_a_planted_difference_names_its_member():
    """TC-1.1b: an extra keyword parameter is reported, naming the member."""
    found = differences(face_of(_planted()), SERVICE_KIT_FACE)
    assert len(found) == 1, f"expected one difference, got {found}"
    assert found[0].startswith("dump_tenant:"), f"the difference does not name dump_tenant: {found}"
