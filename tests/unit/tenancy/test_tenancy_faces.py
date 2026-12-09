"""The face test of stage 2 of split-the-themes (D-12): the public face of the tenancy and migrations modules.

Taken on ``develop`` before any move. The class ``Tenancy`` records each public member's name, kind and
parameters ``(name, kind, default)``, ``__init__`` included. Each of four modules (none has ``__all__``)
records every public name it defines: a function or a class as its face, a constant as its value, or its
kind when the value is not a simple literal. Tasks 2.2 and 2.3 move code behind these faces and prove,
by this file, that every public name stays importable from its present module with the same signature.
"""

import logging
import typing

import pytest

from rdf_persistence.migrations.services import migrations
from rdf_persistence.tenancy.services import migration_runner, tenancy, tenant_dump
from tests.face_helpers import REQ, SELF, K, P, differences, face_of

_FACE_MEMBERS = (
    "rp-package-boundaries",
    "A theme module's concerns live in parts behind its face",
    "a face keeps its members",
)


def _req(*names: str) -> tuple:
    return tuple((name, P, REQ) for name in names)


def _kw(*names: str) -> tuple:
    return tuple((name, K, REQ) for name in names)


PROPERTY = ("property", ())
TENANCY_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            *_req("store", "files", "settings"),
            *_kw("mapper", "root_class", "access_class", "rules"),
            ("clock", K, "utc_now"),
            ("iris", K, "None"),
            ("listings", K, "None"),
            ("guards", K, "None"),
            ("grant_validators", K, "()"),
            ("root_validators", K, "()"),
            ("dependent_records", K, "()"),
            ("stamps", K, "()"),
            ("on_commit", K, "None"),
            ("stores", K, "{}"),
            ("removals", K, "None"),
            ("dependence", K, "()"),
            ("limits", K, "None"),
        ),
    ),
    "access_records": ("async method", (SELF,)),
    "application": PROPERTY,
    "application_database": PROPERTY,
    "application_iri": ("method", (SELF, *_req("cls"))),
    "application_session": ("method", (SELF, *_req("principal"), ("guard", K, "None"))),
    "behind": PROPERTY,
    "caller_access": ("method", (SELF, *_req("record"))),
    "create": (
        "async method",
        (SELF, *_req("label", "root_slots", "creator"), ("store", K, "'default'")),
    ),
    "database_names": ("async method", (SELF,)),
    "database_of": ("method", (SELF, *_req("tenant"))),
    "delete": ("async method", (SELF, *_req("tenant", "if_version"))),
    "ensure_application_database": ("async method", (SELF,)),
    "ensure_system_database": ("async method", (SELF,)),
    "finish_deletion": ("async method", (SELF, *_req("tenant"))),
    "get": ("async method", (SELF, *_req("tenant"))),
    "has_access_records": ("async method", (SELF,)),
    "rename": (
        "async method",
        (
            SELF,
            *_req("tenant", "label", "if_version", "principal"),
            ("may_read", K, "None"),
            ("guard", K, "None"),
        ),
    ),
    "restore": (
        "async method",
        (
            SELF,
            *_req("parsed", "source_tenant_id", "blobs", "creator"),
            ("store", K, "'default'"),
        ),
    ),
    "set_aside": ("method", (SELF, *_req("tenants"))),
    "set_grants": ("async method", (SELF, *_req("tenant", "grants", "if_version", "principal"))),
    "stamps_graph": PROPERTY,
    "store_name_of": ("async method", (SELF, *_req("tenant"))),
    "store_of": ("async method", (SELF, *_req("tenant"))),
    "stores": ("method", (SELF,)),
    "system_database": PROPERTY,
    "tenant_of": ("method", (SELF, *_req("record"))),
    "tenant_session": (
        "method",
        (
            SELF,
            *_req("tenant", "principal"),
            ("may_read", K, "None"),
            ("guard", K, "None"),
        ),
    ),
    "tenants": ("async method", (SELF,)),
    "toolkit": PROPERTY,
    "vet_root": ("async method", (SELF, *_req("tenant", "triples", "principal"))),
    "visible_tenants": ("async method", (SELF, *_req("caller", "policy"), *_kw("limit", "offset"))),
}


def _constant(value: object) -> tuple:
    """A constant's face: its value when a simple literal, else its kind (a type path moves)."""
    if isinstance(value, logging.Logger):
        return ("logger", value.name)
    origin = typing.get_origin(value)
    if origin is not None:
        return ("type alias", origin.__name__)
    return ("constant", value)


def _function(module, name: str) -> tuple:
    return face_of(getattr(module, name))[name]


def _module_face(module, functions: tuple[str, ...], constants: tuple[str, ...]) -> dict:
    """{name: face} of the public names the module defines, from literal lists of names."""
    return {
        **{name: _function(module, name) for name in functions},
        **{name: _constant(getattr(module, name)) for name in constants},
    }


TENANCY_MODULE_FACE = {
    "log": ("logger", "rdf_persistence.tenancy.services.tenancy"),
    "ASK_RECORDS": ("constant", "ASK { GRAPH ?graph { ?record $p_state ?state } }"),
    "CONSTRUCT_RECORDS": (
        "constant",
        "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH ?graph { ?record $p_state ?state . ?s ?p ?o } }",
    ),
    "RECORD_DESCRIPTION": ("constant", "Who may do what in the tenant {label}."),
    "MAX_TENANT_CLASH_DRAWS": ("constant", 5),
    "DEFAULT_STORE": ("constant", "default"),
    "ID_SLOT": ("constant", "id"),
    "store_name_in": ("method", (("record", P, REQ),)),
    "GrantValidator": ("type alias", "Callable"),
    "RootValidator": ("type alias", "Callable"),
    "Tenancy": ("class", ()),
}
TENANT_DUMP_FACE = {
    "log": ("logger", "rdf_persistence.tenancy.services.tenant_dump"),
    "FORMAT_VERSION": ("constant", 1),
    "dump": (
        "async method",
        (
            *_req("tenancy", "store", "files", "iris", "view", "tenant", "out"),
            ("clock", K, "utc_now"),
        ),
    ),
    "restore": (
        "async method",
        (
            *_req("tenancy", "iris", "view", "src", "creator"),
            *_kw("max_bytes", "chains"),
            ("store", K, "'default'"),
            ("limits", K, "None"),
        ),
    ),
}
MIGRATION_RUNNER_FACE = {
    "log": ("logger", "rdf_persistence.tenancy.services.migration_runner"),
    "migrate_database": (
        "async method",
        (*_req("store", "database", "chains", "stamps_graph"), ("grants", K, "False")),
    ),
    "migrate_shared": ("async method", _req("tenancy", "store", "chains")),
    "migrate_tenants": ("async method", _req("tenancy", "store", "chains")),
    "migrate_dataset": ("method", _req("dataset", "chains", "stamps_graph")),
}
MIGRATIONS_FACE = {
    "load_migration": ("method", _req("path")),
    "migration_file_name": ("method", _req("from_version", "to_version")),
    "Chain": ("type alias", "tuple"),
    "load_chain": ("method", _req("folder", "schema_id", "current")),
    "SchemaChain": ("type alias", "tuple"),
    "chain_of": ("method", _req("view", "folder")),
    "versions": ("method", _req("chain")),
    "first_version": ("method", _req("chain")),
    "current_version": ("method", _req("chain")),
    "pending_from": ("method", _req("chain", "version")),
    "migration_request": ("method", (*_req("migration", "stamps"), ("grants", K, "False"))),
    "stamp_problems": ("method", _req("graph", "wanted")),
    "SELECT_STAMPS": (
        "constant",
        "SELECT ?schema ?version WHERE { GRAPH $graph { ?schema $p_stamp ?version } }",
    ),
    "INSERT_STAMP": (
        "constant",
        "INSERT { GRAPH $graph { $schema $p_stamp $version } } WHERE { FILTER NOT EXISTS "
        "{ GRAPH $graph { $schema $p_stamp ?any } } }",
    ),
    "stamps": ("async method", _req("store", "database", "stamps_graph")),
    "stamp_if_none": (
        "async method",
        _req("store", "database", "stamps_graph", "schema_id", "version"),
    ),
}


def _tenancy_module() -> dict:
    face = _module_face(
        tenancy,
        ("store_name_in",),
        (
            "log",
            "ASK_RECORDS",
            "CONSTRUCT_RECORDS",
            "RECORD_DESCRIPTION",
            "MAX_TENANT_CLASH_DRAWS",
            "DEFAULT_STORE",
            "ID_SLOT",
            "GrantValidator",
            "RootValidator",
        ),
    )
    # a class is recorded by its own face (TENANCY_FACE), here only that it is a class
    face["Tenancy"] = ("class", ()) if isinstance(tenancy.Tenancy, type) else ("not a class", ())
    return face


FACES = {
    "Tenancy": (face_of(tenancy.Tenancy), TENANCY_FACE),
    "tenancy module": (_tenancy_module(), TENANCY_MODULE_FACE),
    "tenant_dump module": (
        _module_face(tenant_dump, ("dump", "restore"), ("log", "FORMAT_VERSION")),
        TENANT_DUMP_FACE,
    ),
    "migration_runner module": (
        _module_face(
            migration_runner,
            ("migrate_database", "migrate_shared", "migrate_tenants", "migrate_dataset"),
            ("log",),
        ),
        MIGRATION_RUNNER_FACE,
    ),
    "migrations module": (
        _module_face(
            migrations,
            (
                "load_migration",
                "migration_file_name",
                "load_chain",
                "chain_of",
                "versions",
                "first_version",
                "current_version",
                "pending_from",
                "migration_request",
                "stamp_problems",
                "stamps",
                "stamp_if_none",
            ),
            ("Chain", "SchemaChain", "SELECT_STAMPS", "INSERT_STAMP"),
        ),
        MIGRATIONS_FACE,
    ),
}


@pytest.mark.spec(*_FACE_MEMBERS)
@pytest.mark.parametrize("name", list(FACES))
def test_a_face_keeps_its_members(name):
    actual, expected = FACES[name]
    assert not differences(actual, expected), (
        f"{name}: the public face changed: {differences(actual, expected)}"
    )
