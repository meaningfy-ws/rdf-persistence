"""The checks a policy must pass when an ``Iris`` is built: its templates must not make IRIs that read as one another (split-the-themes D-4)."""

from collections.abc import Iterable

from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidIri
from rdf_persistence.iris.domain.layout import (
    COMMENT_ACTIVITIES_SUFFIX,
    ID_GLUED_AFTER,
    ID_GLUED_BEFORE,
    LOADED_GRAPH_TYPE,
    _segment,
    comment_activities,
    toolkit_principal_iri,
)
from rdf_persistence.iris.services.generated.rp_iris_services import IdKind
from rdf_persistence.iris.services.iri_minter import IriMinter
from rdf_persistence.iris.services.iri_policy import (
    ACTIVITY_SLOT,
    DEFAULT_POLICY,
    MAX_RESERVED_REDRAWS,
    PROBE_UUID,
    RP_PATH_PLACEHOLDER,
    SCHEME,
    TYPE_PLACEHOLDER,
    draw_id,
    parts,
)
from rdf_persistence.iris.services.iri_reader import IriReader
from rdf_persistence.iris.services.iri_templates import IriTemplates


def require_policy_holds(templates: IriTemplates, minter: IriMinter, reader: IriReader) -> None:
    """Run every constructor check of an ``Iris``; the first that fails raises ``InvalidIri``."""
    _require_application_iri(templates)
    _require_distinct_graphs(templates, minter, reader)
    _require_application_apart(templates, minter, reader)
    _require_activity_apart(templates, reader)


def _require_application_iri(templates: IriTemplates) -> None:
    """Refuse an application IRI outside the base, on the toolkit's own IRI, or one that reads as a tenant.

    Raises:
        InvalidIri: the ``application_template`` mints such an IRI.
    """
    iri, base = str(templates.application), templates.settings.base
    toolkit = str(toolkit_principal_iri(base))
    if not iri.startswith(base) or iri == base:
        raise InvalidIri(f"the application template mints an IRI outside the base: {iri!r}")
    if iri == toolkit or iri.startswith(f"{toolkit}/"):
        raise InvalidIri(f"the application template mints the toolkit's own IRI: {iri!r}")
    if templates.tenant_re.fullmatch(iri):
        raise InvalidIri(f"the application template mints an IRI that reads as a tenant: {iri!r}")


def _require_distinct_graphs(templates: IriTemplates, minter: IriMinter, reader: IriReader) -> None:
    """Refuse templates under which the access, meta, registry, provenance or comment activity IRI of a tenant or of the application is another, its owner's, or an aggregate's (PD-14d).

    Raises:
        InvalidIri: two of the IRIs coincide, one reads as an aggregate or a loaded graph, or the
            provenance IRI ends with the comment activity graph's suffix.
    """
    tenant = _probe_tenant(templates, minter)
    if tenant is not None:  # else no id can be drawn: minting a tenant fails on its own, loudly
        _require_distinct_graphs_of(templates, minter, reader, tenant)
    _require_distinct_graphs_of(templates, minter, reader, templates.application)


def _require_distinct_graphs_of(
    templates: IriTemplates, minter: IriMinter, reader: IriReader, tenant: URIRef
) -> None:
    provenance = str(minter.provenance(tenant))
    # the suffix marks the comment activity graph: the provenance graph may not end with it
    if provenance.endswith(COMMENT_ACTIVITIES_SUFFIX):
        raise InvalidIri(
            f"the provenance_template mints a graph that ends with {COMMENT_ACTIVITIES_SUFFIX!r},"
            f" the suffix of the comment activity graph: {provenance!r}"
        )
    taken = {str(tenant): "tenant"}
    for name, subject, graph in (
        ("access", "the access template mints", minter.access(tenant)),
        ("meta", "the meta template mints", minter.meta(tenant)),
        ("registry", "the registry template mints", minter.registry(tenant)),
        ("provenance", "the provenance template mints", provenance),
        ("comment activity", "the comment activity graph has", comment_activities(provenance)),
    ):
        iri = str(graph)
        if iri in taken:
            raise InvalidIri(f"{subject} the same IRI as the {taken[iri]}: {iri!r}")
        taken[iri] = name
        for pattern in (templates.aggregate_re, templates.loaded_re):
            found = pattern.fullmatch(iri)
            if found is None or not reader.belongs(parts(found), str(tenant)):
                continue
            # a match with a path: ``require_comment_graph_apart`` checks it against the real roots
            if iri == str(comment_activities(provenance)) and parts(found).rp_path is not None:
                continue
            raise InvalidIri(f"{subject} an IRI that reads as an aggregate: {iri!r}")


def _require_application_apart(
    templates: IriTemplates, minter: IriMinter, reader: IriReader
) -> None:
    """Refuse templates under which the application's IRIs read as a tenant's, or a tenant as the application's (D-4).

    Raises:
        InvalidIri: an aggregate, part or loaded graph of the application matches the tenant
            template, or a tenant is taken as an aggregate or loaded graph of the application.
    """
    refusal = "the application's IRIs read as a tenant's under these templates"
    for iri in _application_probes(templates, minter):
        if templates.tenant_re.fullmatch(iri):
            raise InvalidIri(f"{refusal}: {iri!r}")
    tenant, application = _probe_tenant(templates, minter), str(templates.application)
    if tenant is not None and (
        reader.is_aggregate(application, tenant) or reader.is_loaded_graph(application, tenant)
    ):
        raise InvalidIri(f"{refusal}: the tenant {str(tenant)!r} is one of its aggregates")


def _require_activity_apart(templates: IriTemplates, reader: IriReader) -> None:
    """Refuse an activity template a restore could not move, or that reads as an aggregate (activity-iri-policy PD-3a).

    The default ``urn:uuid:{id}`` is today's IRI and is never checked. Any other template is checked on
    its text, never on a drawn id: with ``{tenant}`` written as the tenant template and the settings'
    variables filled, it must have a scheme, start with the base and not glue the tenant id to a
    neighbour; and it may not be the aggregate template itself when that names no type or path and the
    object ids are UUIDs.

    Raises:
        InvalidIri: the ``activity_template`` is refused; the message names it and the reason.
    """
    template = templates.template(ACTIVITY_SLOT)
    if template == getattr(DEFAULT_POLICY, ACTIVITY_SLOT):
        return
    effective = templates.effective_policy
    written = str(effective.activity_template).replace("{tenant}", str(effective.tenant_template))
    refusal = f"activity_template {template!r}"
    if not SCHEME.match(written):
        raise InvalidIri(f"{refusal} has no scheme: {written!r}")
    if not written.startswith(templates.settings.base):
        raise InvalidIri(f"{refusal} is outside the base, so a restore could not move it")
    if ID_GLUED_BEFORE.search(written) or ID_GLUED_AFTER.search(written):
        raise InvalidIri(f"{refusal} glues the tenant id to its neighbour: {written!r}")
    aggregate = templates.template("aggregate_template")
    if (
        TYPE_PLACEHOLDER not in aggregate
        and RP_PATH_PLACEHOLDER not in aggregate
        and templates.object_spec.kind == IdKind.UUID4
    ):
        probe = templates.fill(aggregate, tenant=str(templates.application), id=PROBE_UUID)
        if reader.is_activity(None, str(probe)):
            raise InvalidIri(f"{refusal} reads an aggregate as an activity: {str(probe)!r}")


def require_roots_apart(
    templates: IriTemplates,
    reader: IriReader,
    roots: Iterable[tuple[str, str]],
    *,
    only_unusable: bool = False,
) -> None:
    """Refuse a schema root whose IRI is the comment activity graph's, or falls inside the activity template (activity-iri-policy PD-3c).

    ``roots`` are the (``{type}``, ``rp_path``) of the concrete aggregate roots (``schema_structure.root_paths``).
    For the activity template each is minted for the application with a UUID, as a UUID object id would be;
    random ids never read as one, so they are never refused. The default activity template checks no root.
    With ``only_unusable`` a root is refused for the activity template only when no session could store it:
    its IRI is the own activity of the application and, minted for a tenant, of that tenant too.

    Raises:
        InvalidIri: the IRI of a root is the comment activity graph's (``require_comment_graph_apart``) or
            reads as an activity; the message names the type.
    """
    roots = list(roots)
    require_comment_graph_apart(templates, reader, roots)
    if (
        templates.template(ACTIVITY_SLOT) == getattr(DEFAULT_POLICY, ACTIVITY_SLOT)
        or templates.object_spec.kind != IdKind.UUID4
    ):
        return
    application = str(templates.application)
    # whose aggregate is probed, and whose activity it may not be (None: any tenant's)
    readings: list[tuple[str, str | None]] = [(application, None)]
    if only_unusable:
        readings = [(owner, owner) for owner, _ in _comment_graphs(templates)]
    for root in roots:
        if all(
            reader.is_activity(tenant, _root_probe(templates, owner, root))
            for owner, tenant in readings
        ):
            raise InvalidIri(
                f"the IRIs of {root[0]!r} fall inside the activity_template:"
                f" {_root_probe(templates, application, root)!r}"
            )


def _root_probe(templates: IriTemplates, owner: str, root: tuple[str, str]) -> str:
    """The IRI of an aggregate of ``root``, as ``require_roots_apart`` takes it, of ``owner`` with a UUID."""
    cls_type, rp_path = root
    return str(
        templates.fill(
            templates.template("aggregate_template"),
            tenant=owner,
            type=cls_type,
            rp_path=_segment(rp_path),
            id=PROBE_UUID,
        )
    )


def require_comment_graph_apart(
    templates: IriTemplates, reader: IriReader, roots: Iterable[tuple[str, str]]
) -> None:
    """Refuse a root of which an aggregate IRI, of a tenant or of the application, is the comment activity graph.

    ``roots`` are as ``require_roots_apart`` takes them; ``templates`` and ``reader`` are those of the
    ``Iris`` in use, whose reserved words are never ids.

    Raises:
        InvalidIri: a root's IRIs include the comment activity graph's; the message names its type.
    """
    graphs = _comment_graphs(templates)
    aggregate = templates.template("aggregate_template")
    for cls_type, rp_path in roots:
        own = aggregate.replace(TYPE_PLACEHOLDER, cls_type).replace(
            RP_PATH_PLACEHOLDER, _segment(rp_path)
        )
        pattern = templates.pattern(own, application=True)
        for tenant, graph in graphs:
            found = pattern.fullmatch(graph)
            if found is not None and reader.belongs(parts(found), tenant):
                raise InvalidIri(
                    f"an IRI of the root {cls_type!r} would be the comment activity graph: {graph!r}"
                )


def _comment_graphs(templates: IriTemplates) -> list[tuple[str, str]]:
    """The application, and a tenant of a drawn id when one can be drawn, each with its comment activity graph."""
    tenants = [templates.application]
    for _ in range(MAX_RESERVED_REDRAWS):
        candidate = draw_id(templates.tenant_spec)
        if candidate not in templates.reserved:
            tenants.append(templates.tenant(candidate))
            break
    template = templates.template("provenance_template")
    return [
        (str(tenant), str(comment_activities(templates.fill(template, tenant=str(tenant)))))
        for tenant in tenants
    ]


def _application_probes(templates: IriTemplates, minter: IriMinter) -> list[str]:
    """One aggregate, part and loaded graph of the application per type the templates write (ids from ``draw_id``, like ``_probe_tenant``)."""
    application, spec = str(templates.application), templates.object_spec
    aggregates = [
        str(minter.aggregate_at(application, kind, "probe", draw_id(spec)))
        for kind in _probe_types(templates, "aggregate_template", templates.root_types)
    ]
    root = aggregates[0] if aggregates else application
    found = [
        templates.fill(
            templates.template("part_template"),
            tenant=application,
            root=root,
            type=kind,
            id=draw_id(spec),
        )
        for kind in _probe_types(templates, "part_template", templates.owned_types)
    ]
    loaded = templates.fill(
        templates.template("loaded_graph_template"),
        tenant=application,
        root=root,
        type=LOADED_GRAPH_TYPE,
        id=draw_id(spec),
    )
    return [*aggregates, *map(str, found), str(loaded)]


def _probe_types(templates: IriTemplates, slot: str, types: frozenset[str]) -> frozenset[str]:
    """The ``{type}`` values a template is probed with: its class types, or one empty type when it writes none."""
    return types if TYPE_PLACEHOLDER in templates.template(slot) else frozenset({""})


def _probe_tenant(templates: IriTemplates, minter: IriMinter) -> URIRef | None:
    for _ in range(MAX_RESERVED_REDRAWS):
        candidate = draw_id(templates.tenant_spec)
        if candidate not in templates.reserved:
            return minter.tenant(candidate)
    return None
