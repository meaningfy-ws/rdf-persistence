"""The application database of a tenancy: its name, its sessions, its IRIs and what a tenant may not hold of it (split-the-themes D-3)."""

from contextlib import AbstractAsyncContextManager

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel
from rdflib import RDF, Dataset, URIRef

from rdf_persistence.core.domain.exceptions import InvalidBody, InvalidIri
from rdf_persistence.core.domain.generated.rp_core import (
    DatabaseKind,
    Principal,
    RpAnnotation,
)
from rdf_persistence.iris.domain.layout import application_database_name
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_roots import iri_type_of
from rdf_persistence.schema.services.served_structure import root_class_iris, tenant_root_class
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessions


def other_database_types(view: SchemaView) -> frozenset[URIRef]:
    """The class IRIs of the roots of the tenant and system databases, and of the tenant root (D-6 c)."""
    tenant_root = URIRef(view.get_uri(tenant_root_class(view), expand=True))
    return (
        root_class_iris(view, DatabaseKind.TENANT)
        | root_class_iris(view, DatabaseKind.SYSTEM)
        | {tenant_root}
    )


class ApplicationDatabase:
    """The application database, on the default store: absent when the schema declares no application class."""

    def __init__(
        self,
        view: SchemaView,
        *,
        prefix: str,
        iris: Iris,
        store: Store,
        sessions: TenantSessions,
    ) -> None:
        """``prefix`` names the database; ``store`` is the default store, which holds it."""
        self._prefix = prefix
        self._iris = iris
        self._store = store
        self._sessions = sessions
        self.types = root_class_iris(view, DatabaseKind.APPLICATION)
        self._listings = Listings(view, DatabaseKind.APPLICATION)
        self._other_types = other_database_types(view) if self.types else frozenset()

    @property
    def name(self) -> str | None:
        """The name of the application database; None when the schema declares no application class."""
        if not self.types:
            return None
        return application_database_name(self._prefix)

    def session(
        self, principal: Principal, *, guard: ScopeGuard | None = None
    ) -> AbstractAsyncContextManager[Session]:
        """A session on the application database for ``principal``; it takes application classes only (PD-7).

        Without ``guard`` (the caller's check; none: system reach) the session checks no right:
        ``principal`` may do whatever the caller lets through, so call ``AccessRules.require_application``
        (or the kit's) first. It also refuses a root that carries a class of the tenant or system
        databases beside an application class (D-6 c).

        Raises:
            LookupError: The schema declares no application class.
        """
        if not self.types:
            raise LookupError("the schema declares no application class")
        return self._sessions.open(
            application_database_name(self._prefix),
            str(self._iris.application),
            principal,
            self._other_types,
            store=self._store,
            listings=self._listings,
            allowed_types=self.types,
            guard=guard,
        )

    def iri(self, cls: type[BaseModel]) -> str:
        """A new aggregate IRI of the application for the application class ``cls``.

        Raises:
            InvalidIri: ``cls`` is not an application class, a class served from the application database.
        """
        try:
            root = self._listings.served_root(cls.__name__)
        except ValueError as error:
            raise InvalidIri(f"{cls.__name__} is not an application class") from error
        path = annotation_text(root, RpAnnotation.RP_PATH)
        if not path:
            raise InvalidIri(f"{cls.__name__} has no {RpAnnotation.RP_PATH.value}")
        return str(self._iris.mint_aggregate(str(self._iris.application), iri_type_of(root), path))

    def refuse_objects(self, data: Dataset) -> None:
        """Refuse a dump that types a subject with an application class: no tenant database holds one (D-6 b)."""
        for _, _, cls, _ in data.quads((None, RDF.type, None, None)):
            if cls in self.types:
                raise InvalidBody(f"the dump holds an object of the application class {cls}")
