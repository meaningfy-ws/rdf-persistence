"""The IRI policy and ``Iris``, which derive the IRIs and resource names the policy shapes (PD-4, PD-6, PD-6a).

``Iris`` is the face: its parts are ``iri_policy`` (the pure functions), ``iri_templates``, ``iri_minter``,
``iri_reader`` and ``iri_checks`` (split-the-themes D-4). What no policy changes (the layout of graph IRIs,
skolem IRIs, database names) is in ``iris.domain.layout``. The policy is a technical model, so none of this
can be in the domain layer.
"""

from collections.abc import Iterable
from functools import cached_property

from rdflib import URIRef

from rdf_persistence.iris.services.generated.rp_iris_services import (
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iri_checks import (
    require_policy_holds,
    require_roots_apart,
)
from rdf_persistence.iris.services.iri_minter import IriMinter
from rdf_persistence.iris.services.iri_policy import IdSource, check_iri_policy, draw_id
from rdf_persistence.iris.services.iri_reader import IriReader
from rdf_persistence.iris.services.iri_templates import IriTemplates


class Iris:
    """Every IRI of a service, minted and checked by the templates of its IRI policy.

    ``root_types`` and ``owned_types`` are the ``{type}`` values of the schema's concrete aggregate roots
    and owned classes (``services.schema_structure.iri_types``); ``id_source`` draws the raw ids. Build
    one per service: the patterns are compiled on first use and kept. Frozen, and it keeps its own copy
    of ``settings``, so nothing the caller does to theirs changes what it mints (PD-12f).

    Raises:
        InvalidIri: the settings fail ``check_iri_policy``.
    """

    settings: ServiceSettings
    root_types: frozenset[str]
    owned_types: frozenset[str]
    id_source: IdSource
    _templates: IriTemplates
    _minter: IriMinter
    _reader: IriReader

    def __init__(
        self,
        settings: ServiceSettings,
        root_types: frozenset[str] = frozenset(),
        owned_types: frozenset[str] = frozenset(),
        id_source: IdSource = draw_id,
    ) -> None:
        own = settings.model_copy(deep=True)
        check_iri_policy(own)
        templates = IriTemplates(own, root_types, owned_types)
        # not a dataclass: the model guard keeps dataclasses out of the domain (models come from LinkML)
        for name, value in (
            ("settings", own),
            ("root_types", root_types),
            ("owned_types", owned_types),
            ("id_source", id_source),
            ("_templates", templates),
            ("_minter", IriMinter(templates, id_source)),
            ("_reader", IriReader(templates)),
        ):
            object.__setattr__(self, name, value)
        require_policy_holds(templates, self._minter, self._reader)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"Iris is frozen: cannot set {name!r}")

    @cached_property
    def effective_policy(self) -> IriPolicy:
        """The policy with every unset part filled in and the settings written into the templates (PD-14b)."""
        return self._templates.effective_policy

    @cached_property
    def nested_parts(self) -> bool:
        """True when a part's IRI is under its root's (the part template starts with ``{root}/``, PD-7)."""
        return self._templates.nested_parts

    @cached_property
    def application(self) -> URIRef:
        """The IRI of the application: what holds data that belongs to no tenant (the ``application_template``)."""
        return self._templates.application

    def part_needs_type(self) -> bool:
        """True when the part template writes the class's ``{type}``, so a part of no known class has no IRI."""
        return self._templates.part_needs_type()

    def require_roots_apart(self, roots: Iterable[tuple[str, str]]) -> None:
        """Refuse a root whose IRIs can be the comment activity graph, or fall inside the activity template (activity-iri-policy PD-3c)."""
        require_roots_apart(self._templates, self._reader, roots)

    def _require_roots_usable(self, roots: Iterable[tuple[str, str]]) -> None:
        """``require_roots_apart`` as a ``Tenancy`` runs it: a root that some session can store is not refused for the activity template."""
        require_roots_apart(self._templates, self._reader, roots, only_unusable=True)

    def mint_tenant(self) -> URIRef:
        """A fresh tenant IRI. A clash with a stored tenant is the caller's to check (PD-5)."""
        return self._minter.mint_tenant()

    def tenant(self, tenant_id: str) -> URIRef:
        """The IRI of the tenant whose id in a path is ``tenant_id``."""
        return self._minter.tenant(tenant_id)

    def tenant_id_of(self, tenant_iri: str) -> str:
        """The id in a tenant IRI."""
        return self._minter.tenant_id_of(tenant_iri)

    def access(self, tenant: str) -> URIRef:
        """The IRI of the tenant's access record; its graph is ``graph_iri`` of it."""
        return self._minter.access(tenant)

    def meta(self, tenant: str) -> URIRef:
        """The graph that holds the tenant's root object."""
        return self._minter.meta(tenant)

    def registry(self, tenant: str) -> URIRef:
        """The graph that holds the tenant's registry entries."""
        return self._minter.registry(tenant)

    def provenance(self, tenant: str) -> URIRef:
        """The graph that holds the tenant's activity records; it is not registered."""
        return self._minter.provenance(tenant)

    def mint_aggregate(self, tenant: str, cls_type: str, rp_path: str) -> URIRef:
        """A fresh aggregate root IRI; ``cls_type`` is the class's ``{type}``, ``rp_path`` its segment."""
        return self._minter.mint_aggregate(tenant, cls_type, rp_path)

    def aggregate(self, tenant: str, cls_type: str, rp_path: str, object_id: str) -> URIRef:
        """The IRI of the aggregate whose id in a path is ``object_id``."""
        return self._minter.aggregate(tenant, cls_type, rp_path, object_id)

    def mint_part(self, tenant: str, root: str, cls_type: str) -> URIRef:
        """A fresh IRI for an owned part of class type ``cls_type`` that has none."""
        return self._minter.mint_part(tenant, root, cls_type)

    def mint_loaded_graph(self, tenant: str, root: str) -> URIRef:
        """A fresh IRI for a graph loaded into the aggregate ``root``."""
        return self._minter.mint_loaded_graph(tenant, root)

    def activity(self, tenant: str, activity_uuid: str) -> URIRef:
        """The IRI of the activity whose UUID is ``activity_uuid``, in ``tenant`` (activity-iri-policy PD-2)."""
        return self._minter.activity(tenant, activity_uuid)

    def principal(self, issuer: str, sub: str) -> URIRef:
        """The IRI of the person or service account a token's ``sub`` names; ``sub`` stays in one segment."""
        return self._minter.principal(issuer, sub)

    def account_of(self, principal: str) -> str | None:
        """The ``sub`` (unquoted) of a principal the ``principal_template`` matches, of any issuer; else ``None``."""
        return self._reader.account_of(principal)

    def resource_name(self, tenant: str) -> str:
        """The tenant's database and bucket name ``{prefix}-t-{tenant id without hyphens}`` (PD-6)."""
        return self._minter.resource_name(tenant)

    def is_activity(self, tenant: str | None, iri: str) -> bool:
        """True when ``iri`` is what the activity template mints for ``tenant`` (``None``: for any tenant)."""
        return self._reader.is_activity(tenant, iri)

    def activity_uuid(self, iri: str) -> str:
        """The UUID of a ``urn:uuid:`` activity id, or of an IRI ``is_activity`` accepts for some tenant."""
        return self._reader.activity_uuid(iri)

    def is_aggregate(self, tenant: str, iri: str) -> bool:
        """True for what the toolkit mints as an aggregate of ``tenant``, or its root or access record."""
        return self._reader.is_aggregate(tenant, iri)

    def aggregate_id_of(self, iri: str) -> str | None:
        """The id an aggregate IRI ends in, or ``None`` for any other IRI (a tenant root, a foreign IRI)."""
        return self._reader.aggregate_id_of(iri)

    def is_loaded_graph(self, tenant: str | None, iri: str, root: str | None = None) -> bool:
        """True when ``iri`` is what the toolkit mints as a loaded graph of ``tenant`` (and of ``root``, when given)."""
        return self._reader.is_loaded_graph(tenant, iri, root)

    def is_aggregate_graph(self, tenant: str, iri: str) -> bool:
        """True when ``iri`` is the ``graph_iri`` of an aggregate of ``tenant`` (never of the tenant root)."""
        return self._reader.is_aggregate_graph(tenant, iri)

    def tenant_of_access(self, access_record_iri: str) -> URIRef:
        """The tenant an access record belongs to; the inverse of ``access`` (PD-10)."""
        return self._reader.tenant_of_access(access_record_iri)


# The default policy for the module functions above: their templates ignore the base and the segment.
DEFAULT_IRIS = Iris(
    ServiceSettings(
        base="https://default.invalid/",
        prefix="rp",
        tenant_segment="tenants",
        creator_role="owner",
        roles_claim="roles",
    )
)
