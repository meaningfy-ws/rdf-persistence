"""``IriMinter``: the IRIs a service makes, fresh or from known ids, by the templates of its policy (split-the-themes D-4)."""

from urllib.parse import quote

from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidIri, NotFound
from rdf_persistence.iris.domain.layout import (
    LOADED_GRAPH_TYPE,
    _segment,
    is_canonical_uuid,
)
from rdf_persistence.iris.services.generated.rp_iris_services import IdSpec
from rdf_persistence.iris.services.iri_policy import (
    ACTIVITY_SLOT,
    MAX_RESERVED_REDRAWS,
    TYPE_PLACEHOLDER,
    IdSource,
    resource_name_of,
)
from rdf_persistence.iris.services.iri_templates import IriTemplates


class IriMinter:
    """Mints tenant, graph, aggregate, part, activity and principal IRIs; ``id_source`` draws the raw ids."""

    def __init__(self, templates: IriTemplates, id_source: IdSource) -> None:
        self._templates = templates
        self._id_source = id_source

    def _new_id(self, spec: IdSpec) -> str:
        for _ in range(MAX_RESERVED_REDRAWS):
            candidate = self._id_source(spec)
            if candidate not in self._templates.reserved:
                return candidate
        raise InvalidIri(f"no id that is not a reserved word after {MAX_RESERVED_REDRAWS} draws")

    @staticmethod
    def _allow(template: str, cls_type: str, allowed: frozenset[str]) -> None:
        if TYPE_PLACEHOLDER in template and cls_type not in allowed:
            raise InvalidIri(f"type {cls_type!r} is not one of {sorted(allowed)}")

    def mint_tenant(self) -> URIRef:
        """A fresh tenant IRI. A clash with a stored tenant is the caller's to check (PD-5)."""
        return self.tenant(self._new_id(self._templates.tenant_spec))

    def tenant(self, tenant_id: str) -> URIRef:
        """The IRI of the tenant whose id in a path is ``tenant_id``.

        Raises:
            NotFound: ``tenant_id`` cannot be an id of the policy.
        """
        return self._templates.tenant(tenant_id)

    def tenant_id_of(self, tenant_iri: str) -> str:
        """The id in a tenant IRI.

        Raises:
            InvalidIri: ``tenant_iri`` is not what the tenant template mints.
        """
        return self._templates.tenant_id_of(tenant_iri)

    def access(self, tenant: str) -> URIRef:
        """The IRI of the tenant's access record; its graph is ``graph_iri`` of it."""
        return self._templates.access(tenant)

    def meta(self, tenant: str) -> URIRef:
        """The graph that holds the tenant's root object."""
        return self._templates.fill(self._templates.template("meta_template"), tenant=tenant)

    def registry(self, tenant: str) -> URIRef:
        """The graph that holds the tenant's registry entries."""
        return self._templates.fill(self._templates.template("registry_template"), tenant=tenant)

    def provenance(self, tenant: str) -> URIRef:
        """The graph that holds the tenant's activity records; it is not registered."""
        return self._templates.fill(self._templates.template("provenance_template"), tenant=tenant)

    def mint_aggregate(self, tenant: str, cls_type: str, rp_path: str) -> URIRef:
        """A fresh aggregate root IRI; ``cls_type`` is the class's ``{type}``, ``rp_path`` its segment."""
        return self.aggregate_at(
            tenant, cls_type, rp_path, self._new_id(self._templates.object_spec)
        )

    def aggregate(self, tenant: str, cls_type: str, rp_path: str, object_id: str) -> URIRef:
        """The IRI of the aggregate whose id in a path is ``object_id``.

        Raises:
            NotFound: ``object_id`` cannot be an object id of the policy.
            InvalidIri: ``rp_path`` is not a path segment, or ``cls_type`` not a root type.
        """
        if (
            not self._templates.object_id_re.fullmatch(object_id)
            or object_id in self._templates.reserved
        ):
            raise NotFound(f"no aggregate {object_id!r}")
        return self.aggregate_at(tenant, cls_type, rp_path, object_id)

    def aggregate_at(self, tenant: str, cls_type: str, rp_path: str, object_id: str) -> URIRef:
        """The aggregate IRI of ``object_id``, whatever the id (the checks' probes use it)."""
        template = self._templates.template("aggregate_template")
        self._allow(template, cls_type, self._templates.root_types)
        return self._templates.fill(
            template, tenant=tenant, type=cls_type, rp_path=_segment(rp_path), id=object_id
        )

    def mint_part(self, tenant: str, root: str, cls_type: str) -> URIRef:
        """A fresh IRI for an owned part of class type ``cls_type`` that has none."""
        template = self._templates.template("part_template")
        self._allow(template, cls_type, self._templates.owned_types)
        return self._templates.fill(
            template,
            tenant=tenant,
            root=root,
            type=cls_type,
            id=self._new_id(self._templates.object_spec),
        )

    def mint_loaded_graph(self, tenant: str, root: str) -> URIRef:
        """A fresh IRI for a graph loaded into the aggregate ``root``."""
        return self._templates.fill(
            self._templates.template("loaded_graph_template"),
            tenant=tenant,
            root=root,
            type=LOADED_GRAPH_TYPE,
            id=self._new_id(self._templates.object_spec),
        )

    def activity(self, tenant: str, activity_uuid: str) -> URIRef:
        """The IRI of the activity whose UUID is ``activity_uuid``, in ``tenant`` (activity-iri-policy PD-2).

        ``{tenant_id}`` is read from the tenant only when the template holds it: the default and the
        ``{tenant}`` templates never parse the tenant IRI.

        Raises:
            ValueError: ``activity_uuid`` is not a canonical UUID.
            InvalidIri: the template holds ``{tenant_id}`` and ``tenant`` is no tenant of the policy.
        """
        if not is_canonical_uuid(activity_uuid):
            raise ValueError(f"an activity id is a canonical UUID: {activity_uuid!r}")
        return self._templates.fill(
            self._templates.template(ACTIVITY_SLOT), tenant=str(tenant), id=activity_uuid
        )

    def principal(self, issuer: str, sub: str) -> URIRef:
        """The IRI of the person or service account a token's ``sub`` names; ``sub`` stays in one segment."""
        return URIRef(
            self._templates.template("principal_template").format(
                **self._templates.fixed.model_dump(),
                issuer=issuer.rstrip("/"),
                sub=quote(sub, safe=""),
            )
        )

    def resource_name(self, tenant: str) -> str:
        """The tenant's database and bucket name ``{prefix}-t-{tenant id without hyphens}`` (PD-6)."""
        return resource_name_of(self._templates.settings.prefix, self.tenant_id_of(tenant))
