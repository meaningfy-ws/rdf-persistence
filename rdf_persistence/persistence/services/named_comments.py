"""Which of the aggregates a command names is a comment, and where its statement then goes."""

from collections import defaultdict
from collections.abc import Callable, Container, Set
from datetime import UTC, datetime
from functools import partial

from rdflib import Literal, URIRef
from rdflib.term import Identifier, Node

from rdf_persistence.core.domain.generated.rp_core import RegistryKind
from rdf_persistence.core.domain.sparql import fill, fill_terms, join, term
from rdf_persistence.persistence.services.outbox_queries import READ_LAST_CLASSES, READ_TYPES
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.provenance.services.record_placement import Placement, of_a_comment
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.template_terms import registry_terms

Classes = dict[str, set[str | None]]  # the class IRIs of each aggregate, None for no class
NEVER = Literal(datetime(1970, 1, 1, tzinfo=UTC))  # the start of a record that names none


async def with_named_apart(
    halves: Placement, named: Set[str], scope: SessionScope, classes: Container[Node]
) -> Placement:
    """``halves`` with the statements that name a comment among ``named`` apart. What only ``halves.apart``
    names is not read."""
    asked = named & {str(o) for *_, o in halves.kept}
    may_be = partial(of_a_comment, comment_classes=classes)
    return halves.moved(await comments_named(scope, asked, may_be))


async def comments_named(
    scope: SessionScope, named: Set[str], may_be: Callable[[str | None], bool]
) -> set[str]:
    """Those of ``named`` that may be a comment by a class they are stored with, or by having none; of
    those not stored, by a class their newest record names. One that no record names is no comment.

    One read for all, and one more for all that are not stored; none for no ``named``. No access is
    checked: the answer says where a statement goes and what to judge, and is for no caller's eyes.
    """
    if not named:
        return set()
    classes = await _stored_classes(scope, named)
    if gone := named - classes.keys():
        classes |= await _last_classes(scope, gone)
    return {iri for iri, found in classes.items() if any(map(may_be, found))}


async def _stored_classes(scope: SessionScope, named: Set[str]) -> Classes:
    text = fill_terms(
        READ_TYPES,
        registry_terms(scope.registry),
        aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
        members=join(term(URIRef(iri)) for iri in sorted(named)),
    )
    found: Classes = defaultdict(set)
    for row in await scope.rows(text):
        found[str(row.m)].add(None if row.type is None else str(row.type))
    return found


async def _last_classes(scope: SessionScope, gone: Set[str]) -> Classes:
    """The classes the newest record of each of ``gone`` names."""
    text = fill(
        READ_LAST_CLASSES,
        provenance=term(scope.provenance),
        comments=term(scope.comment_activities),
        members=join(term(URIRef(iri)) for iri in sorted(gone)),
        p_entity=term(v.ENTITY),
        p_class=term(v.ENTITY_CLASS),
        generation=term(v.HAS_GENERATION),
        invalidation=term(v.HAS_INVALIDATION),
        started=term(v.ACTIVITY_STARTED),
        never=term(NEVER),
    )
    found: Classes = {}
    newest: dict[str, Identifier] = {}
    for row in await scope.rows(text):
        iri, named = str(row.m), row["class"]
        if iri not in newest or row.last > newest[iri]:
            newest[iri], found[iri] = row.last, set()
        if row.last == newest[iri]:
            found[iri].add(None if named is None else str(named))
    return found
