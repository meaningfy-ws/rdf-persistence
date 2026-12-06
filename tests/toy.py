"""The toy library's mapper and small builders of its objects, shared by the mapper tests."""

import json
from functools import cache
from pathlib import Path
from typing import Any
from uuid import UUID

from rdflib import URIRef

from rdf_persistence import (
    AccessRules,
    Action,
    CallerAccess,
    Grant,
    InvalidBody,
    Mapper,
    Prohibition,
    ServiceSettings,
    TenantState,
    VerifiedCaller,
    generated_models,
    load_role_definitions,
    new_part,
)
from rdf_persistence.access.domain.generated import rp_access
from rdf_persistence.collaboration.domain.generated import (
    rp_collections,
    rp_discussion,
    rp_prefixes,
    rp_workflow,
)
from rdf_persistence.core.domain.generated import rp_core
from rdf_persistence.files.domain.generated import rp_files
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.provenance.domain.generated import rp_provenance
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated import (
    books,
    books_activities,
    library,
    library_access,
    library_tenant,
    scans,
    templates,
)
from tests.fixtures.library.domain.generated.books import Book, Chapter, Genre, Note, Shelf
from tests.fixtures.library.domain.generated.books_activities import (
    ApproveBook as ApproveBook,
)  # exported for the bus tests
from tests.fixtures.library.domain.generated.books_activities import ShelveBooks as ShelveBooks
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.fixtures.library.domain.generated.templates import Template
from tests.fixtures.library.domain.generated.values import loan_checks

SCANS = "scans"  # the rp_path of the scan roots
TOY_SCHEMA = Path(__file__).parent / "fixtures" / "library" / "library.yaml"
VALUE_SCHEMA = Path(__file__).parent / "fixtures" / "library" / "values" / "loan_checks.yaml"
GENERATED = Path(__file__).parent / "fixtures" / "library" / "domain" / "generated"
TOY_MIGRATIONS = Path(__file__).parent / "fixtures" / "library" / "migrations"
TENANT = "https://example.org/libraries/6f1c0c1e"
ADA = "https://example.org/people/ada"
BOB = "https://example.org/people/bob"
_GENERATED = Path(__file__).parent / "fixtures" / "library" / "domain" / "generated"
ROLES = _GENERATED / "library.roles.yaml"
REVIEW_WORKFLOW = _GENERATED / "workflows" / "review.workflow.yaml"
ASSIGNED_REVIEWER = rp_access.RoleDefinition(  # holds only for the aggregate's assignees (D-9)
    role="reviewer",
    level=rp_access.RoleLevel.TENANT,
    actions=[Action.MODIFY],
    relation=rp_access.RelationCondition.ASSIGNEE,
)
DATABASE = "acme-t-" + "0" * 32
MODULES = (
    books,
    books_activities,
    library,
    library_access,
    library_tenant,
    scans,
    templates,
    rp_access,
    rp_core,
    rp_collections,
    rp_discussion,
    rp_files,
    rp_prefixes,
    rp_provenance,
    rp_workflow,
)


def toy_rules() -> AccessRules:
    """The toy library's role definitions (``librarian`` and ``reader`` at tenant level), for a ``Tenancy``."""
    return AccessRules(load_role_definitions(ROLES))


@cache
def toy_mapper() -> Mapper:
    return Mapper(load_schema(TOY_SCHEMA), generated_models(*MODULES))


@cache
def value_mapper() -> Mapper:
    """A mapper over the toy's value module (``loan_checks``): classes with no identifier."""
    return Mapper(load_schema(VALUE_SCHEMA), generated_models(loan_checks))


def toy_mapper_limited(max_roots: int) -> Mapper:
    """A toy mapper whose commits hold at most ``max_roots`` roots (``LimitSettings``, PD-7)."""
    return Mapper(
        load_schema(TOY_SCHEMA),
        generated_models(*MODULES),
        limits=LimitSettings(max_roots=max_roots),
    )


def book_iri(n: object) -> str:
    return f"{TENANT}/books/{UUID(int=int(n))}"  # a minted aggregate IRI ends in a UUID


def shelf_iri(n: object) -> str:
    return f"{TENANT}/shelves/{UUID(int=int(n))}"  # a minted aggregate IRI ends in a UUID


def author_iri(n: object) -> str:
    return f"{TENANT}/authors/{UUID(int=int(n))}"  # a minted aggregate IRI ends in a UUID


AUTHOR = URIRef("https://example.org/ns/library#Author")  # the toy's refusing class
WRITTEN_BY = URIRef("https://example.org/ns/library#writtenBy")  # a book's link to its author
BOOK = book_iri(1)
BIBO = "http://purl.org/ontology/bibo/"
TITLE = URIRef("http://purl.org/dc/terms/title")
BOOK_CLASS = URIRef("http://purl.org/ontology/bibo/Book")
FAST_POLL = 0.01  # the poll interval of a wait that a fake clock or an in-memory broker settles


def book_json() -> dict[str, Any]:
    """A new request body of the toy's book on each call, its nested lists new too."""
    return {
        "label": "Dune",
        "description": "A planet.",
        "genre": "fiction",
        "authors": ["Herbert"],
        "chapters": [{"number": 1, "notes": [{"label": "n", "description": "d", "text": "t"}]}],
    }


def encoded(body: object) -> bytes:
    return json.dumps(body).encode()


def graph_of(iri: str) -> str:
    return str(graph_iri(iri))


def caller(*global_roles: str, principal: str = ADA) -> VerifiedCaller:
    """The verified caller, with the given global roles from the token."""
    return VerifiedCaller(principal=principal, global_roles=list(global_roles) or None)


def role(name: str, target: str = TENANT, who: str = ADA) -> Grant:
    return Grant(assignee=who, target=target, role=name)


def direct(action: Action, target: str = TENANT, who: str = ADA) -> Grant:
    return Grant(assignee=who, target=target, action=action)


def ban(action: Action, target: str = TENANT, who: str = ADA) -> Prohibition:
    return Prohibition(assignee=who, target=target, action=action)


def held(
    *grants: Grant, bans: list[Prohibition] | None = None, state: TenantState = TenantState.ACTIVE
) -> CallerAccess:
    """What the check knows of one caller in the toy tenant."""
    return CallerAccess(tenant=TENANT, state=state, grants=list(grants) or None, prohibitions=bans)


def dune(iri: str, *, chapters: int = 2, **slots: str) -> Book:
    """A book with ``chapters`` chapters of one note each; every part gets a minted IRI.

    ``slots`` are more slots of the book, validated with it (for example ``shelf=...``)."""
    parts = [
        new_part(
            Chapter,
            iri,
            number=n,
            notes=[new_part(Note, iri, label=f"note {n}", text="a note", shade="ivory")],
        )
        for n in range(1, chapters + 1)
    ]
    return Book(
        id=iri,
        label="Dune",
        description="A planet.",
        genre=Genre.FICTION,
        authors=["Herbert"],
        chapters=parts or None,
        **slots,
    )


def shelf(iri: str, *, nests: bool = False) -> Shelf:
    """A shelf of books with the given IRI; ``nests`` lets it hold shelves too.

    ``nests`` false leaves the slot unset, the stored form of a flat shelf."""
    return Shelf(
        id=iri,
        label="Shelf",
        description="A shelf.",
        member_class="Book",
        nests=True if nests else None,
    )


def poetry(slot: str = "genre", value: str = "poetry") -> rp_collections.MembershipRule:
    """A membership rule: the aggregates whose ``slot`` equals ``value``."""
    return rp_collections.MembershipRule(
        rule_equalities=[rp_collections.SlotEquality(equals_slot=slot, equals_value=value)]
    )


def template(iri: str) -> Template:
    """An application-level report template."""
    return Template(id=iri, label="Quarterly report", description="A report template.")


def access(
    grants: list[Grant] | None = None, prohibitions: list[Prohibition] | None = None
) -> LibraryAccess:
    """The tenant's access record, active, with the given rules."""
    return LibraryAccess(
        id=f"{TENANT}/access",
        label="Access",
        description="Who may do what.",
        state=TenantState.ACTIVE,
        database_name=DATABASE,
        grants=grants,
        prohibitions=prohibitions,
    )


SETTINGS = ServiceSettings(
    base="https://example.org/library/",
    prefix="lib",
    tenant_segment="libraries",
    creator_role="librarian",
    tenant_creator_roles=["*"],
    roles_claim="urn:zitadel:iam:org:project:42:roles",
)


def library(city: str = "Ghent", iri: str = TENANT) -> Library:
    """A tenant root."""
    return Library(id=iri, label="City library", description="Books for all.", city=city)


def library_slots(city: str = "Ghent") -> dict[str, Any]:
    """The slots of a tenant root, as ``Tenancy.create`` takes them: it mints the ``id`` and gives the tenant's label."""
    return library(city).model_dump(exclude={"id", "label"}, exclude_none=True)


def keep_a_librarian(old: Any, new: Any, who: Any) -> None:
    """A consumer's grant validator: a library keeps at least one librarian."""
    if not any(g.role == "librarian" for g in new.grants or []):
        raise InvalidBody("a library keeps at least one librarian")
