"""The operations of a migration's update request: its steps, the grant operations, the rotation and the stamp move (PD-5, PD-7, PD-8).

Each step's patterns are checked and wrapped in the one guarded template; ``operations`` lists them in the
order the request sends them. ``migrations`` joins them into the request and checks that it parses.
"""

from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import SparqlError
from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    fragment,
    fragment_terms,
    term,
)
from rdf_persistence.core.domain.sparql_check import checked_group
from rdf_persistence.core.services.yaml_files import SHOWN, shown
from rdf_persistence.migrations.services.generated.rp_migrations_services import (
    Migration,
    MigrationStep,
)
from rdf_persistence.migrations.services.grant_operations import grant_steps
from rdf_persistence.schema.services import template_terms
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.generated.templates.rp_schema_templates import StampGuardTerms

# The toolkit's own predicates: a step may read them, never write them (PD-22 item 3).
_OWN_PREDICATES = (v.VERSION, v.REGISTRY_KIND, v.DATA_SCHEMA_VERSION)

# The one place a user's text meets the template: a pattern that checked_group has accepted.
_STEP = (
    "$delete $insert WHERE { GRAPH $stamps { $schema_id $p_stamp $from_version } "
    "GRAPH ?rp_graph { $where } FILTER (?rp_graph != $stamps) ${sibling}$left_out }"
)
_LISTED_ANYWHERE = (
    "MINUS { GRAPH ?rp_registry { ?rp_graph $p_kind $kind } } "  # not FILTER NOT EXISTS: rdflib walks every graph per row (PD-26)
    "FILTER NOT EXISTS { GRAPH ?rp_graph { ?rp_entry $p_kind ?rp_kind } }"  # a registry graph (PD-21)
)
# Only the registry says what is listed: a loaded file can state rp:kind too (comment-activity-graph D-48).
_LISTED = "MINUS { GRAPH $registry { ?rp_graph $p_kind $kind } } FILTER (?rp_graph != $registry)"
# The graph a step inserts into when it names a sibling; it never matches in one (comment-activity-graph D-6).
_SIBLING = (
    "BIND (IRI(CONCAT(STR(?rp_graph), $suffix)) AS ?rp_sibling) "
    "FILTER (!STRENDS(STR(?rp_graph), $suffix)) "
)
_CLAUSE = "$verb { GRAPH $graph { $pattern } }"
_MATCHED, _BESIDE = SparqlTerm("?rp_graph"), SparqlTerm("?rp_sibling")
_ANY_KIND = SparqlTerm("?rp_listed")
# Every token: a step may have changed any graph, and the request cannot tell which (PD-8).
_ROTATION = (
    "DELETE { GRAPH ?rp_graph { ?rp_graph $p_version ?rp_old } } "
    "INSERT { GRAPH ?rp_graph { ?rp_graph $p_version ?rp_new } } "
    "WHERE { GRAPH $stamps { $schema_id $p_stamp $from_version } "
    "GRAPH ?rp_graph { ?rp_graph $p_version ?rp_old } FILTER (?rp_graph != $stamps) "
    "BIND (STRUUID() AS ?rp_new) }"
)
_STAMP_MOVE = (
    "DELETE { GRAPH $stamps { $schema_id $p_stamp $from_version } } "
    "INSERT { GRAPH $stamps { $schema_id $p_stamp $to } } "
    "WHERE { GRAPH $stamps { $schema_id $p_stamp $from_version } }"
)


def operations(
    migration: Migration, stamps: URIRef, *, grants: bool = False, registry: URIRef | None = None
) -> list[SparqlTerm]:
    """The operations of the request, one each: the steps, the grant operations if any, the rotation if
    any, the stamp move. ``registry`` is as in ``migration_request``."""
    guard = template_terms.stamp_guard_terms(
        stamps, schema_id=URIRef(migration.schema_id), from_version=migration.from_version
    )
    changes = [*(migration.steps or []), *(grant_steps(migration.grant_roles) if grants else [])]
    found = [_step_operation(step, guard, registry) for step in changes]
    if changes:
        found.append(fragment_terms(_ROTATION, guard, p_version=term(v.VERSION)))
    found.append(fragment_terms(_STAMP_MOVE, guard, to=term(Literal(migration.to_version))))
    return found


def _step_operation(
    step: MigrationStep, guard: StampGuardTerms, registry: URIRef | None
) -> SparqlTerm:
    where, delete, insert = _checked_patterns(step)
    suffix = step.insert_into_sibling
    return fragment_terms(
        _STEP,
        guard,
        delete=_clause("DELETE", delete, _MATCHED),
        insert=_clause("INSERT", insert, _BESIDE if suffix else _MATCHED),
        where=where,
        sibling=fragment(_SIBLING, suffix=term(Literal(suffix))) if suffix else SparqlTerm(""),
        left_out=_left_out(bool(suffix), registry),
    )


def _left_out(sibling: bool, registry: URIRef | None) -> SparqlTerm:
    """The graphs a step never matches in: those the registry lists (of a step with no sibling, the
    loaded ones), and the registry itself."""
    p_kind = term(v.REGISTRY_KIND)
    if sibling and registry is not None:
        return fragment(_LISTED, registry=term(registry), p_kind=p_kind, kind=_ANY_KIND)
    kind = _ANY_KIND if sibling else term(v.REGISTRY_KIND_IRIS[RegistryKind.LOADED_GRAPH])
    return fragment(_LISTED_ANYWHERE, p_kind=p_kind, kind=kind)


def _clause(verb: str, pattern: SparqlTerm, graph: SparqlTerm) -> SparqlTerm:
    if not pattern:
        return SparqlTerm("")
    return fragment(_CLAUSE, verb=SparqlTerm(verb), graph=graph, pattern=pattern)


def _checked_patterns(step: MigrationStep) -> tuple[SparqlTerm, SparqlTerm, SparqlTerm]:
    """The where, delete and insert patterns of ``step`` as checked terms; a blank one is empty.

    Raises:
        SparqlError: A pattern breaks a check; the message starts with the pattern's name.
    """
    return (
        _checked("where_pattern", step.where_pattern, template=False),
        _checked("delete_pattern", step.delete_pattern, template=True),
        _checked("insert_pattern", step.insert_pattern, template=True),
    )


def _checked(name: str, text: str | None, *, template: bool) -> SparqlTerm:
    if not (text and text.strip()):
        return SparqlTerm("")
    try:
        return checked_group(text, template=template, forbidden=_OWN_PREDICATES if template else ())
    except SparqlError as error:
        raise SparqlError(f"{name} {str(error)[:SHOWN]}") from error


def _is_blank(text: str | None) -> bool:
    return not (text and text.strip())


def step_problem(step: MigrationStep) -> str | None:
    """What is wrong with one step, or None."""
    if step.unresolved:
        return f"is a draft, unresolved: {shown(step.unresolved)}"
    if _is_blank(step.where_pattern):
        return "has no where_pattern"
    if _is_blank(step.delete_pattern) and _is_blank(step.insert_pattern):
        return "has neither delete_pattern nor insert_pattern"
    if step.insert_into_sibling and _is_blank(step.insert_pattern):
        return "has insert_into_sibling and no insert_pattern"
    try:
        _checked_patterns(step)
    except SparqlError as error:
        return str(error)
    return None
