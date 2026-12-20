"""Listings (PD-15): the plan of a page of aggregates.

A listing is the aggregates of one type in a tenant, filtered on the type's slots (equality, or
contains for a name ending in ``~``), ordered by IRI or by one slot, and cut into a page. Against
the type's slots, a ``ListRequest`` (``list_request``) becomes a ``ListPlan`` of typed terms (a
filter value is typed by the range of its slot, never pasted into the query as text), with the
patterns of its conditions; ``listing_query`` turns the plan into the one query that reads it.
"""

from collections.abc import Callable, Iterable, Mapping

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.generated.rp_core import DatabaseKind
from rdf_persistence.persistence.services.any_of_patterns import split_any_of
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListPlan,
    ListRequest,
)
from rdf_persistence.persistence.services.list_request import DESCENDING, MAX_HOPS, PATH, STAMPS
from rdf_persistence.persistence.services.listing_conditions import (
    condition_pairs,
    condition_patterns,
    make_condition,
)
from rdf_persistence.persistence.services.text_match import contains_condition
from rdf_persistence.persistence.services.typed_values import typed_value
from rdf_persistence.schema.services.schema import AGGREGATE_ROOT
from rdf_persistence.schema.services.schema_annotations import is_tenant_root
from rdf_persistence.schema.services.schema_families import (
    family,
    family_listable_slots,
    listable_slots,
)
from rdf_persistence.schema.services.schema_roots import database_of, served_roots
from rdf_persistence.schema.services.served_structure import holds_iri_value

# the condition renderers live in ``listing_conditions``; they stay importable from here
__all__ = ["Listings", "condition_pairs", "condition_patterns"]


class Listings:
    """Turns a ``ListRequest`` into a ``ListPlan`` against the classes of one schema."""

    def __init__(self, view: SchemaView, database: DatabaseKind = DatabaseKind.TENANT) -> None:
        self._view = view
        self._database = database
        self._slots: dict[str, Mapping[str, SlotDefinition]] = {}
        self._families: dict[str, list[str]] = {}
        self._roots: dict[str, ClassDefinition] | None = None

    def served_root(self, name: str) -> ClassDefinition:
        """The aggregate root named ``name`` that the listings' database serves (``served_roots``).

        Raises:
            ValueError: ``name`` is not one.
        """
        if self._roots is None:
            self._roots = {root.name: root for root in served_roots(self._view, self._database)}
        if name not in self._roots:
            raise ValueError(f"{name} is not an aggregate root with a path")
        return self._roots[name]

    def _listable(self, cls: ClassDefinition) -> Mapping[str, SlotDefinition]:
        if cls.name not in self._slots:
            self._slots[cls.name] = family_listable_slots(self._view, cls)
        return self._slots[cls.name]

    def _predicate(self, slot: SlotDefinition) -> URIRef:
        return URIRef(self._view.get_uri(slot, expand=True))

    def _slot(self, cls: ClassDefinition, name: str, *, family: bool = True) -> SlotDefinition:
        """The listable slot ``name`` of ``cls``: of its family for a slot of the listed class, of ``cls`` alone past a hop (D-7)."""
        slot = (self._listable(cls) if family else listable_slots(self._view, cls)).get(name)
        if slot is None:
            raise BadQuery(f"{cls.name} has no slot {name!r} to filter or sort on")
        return slot

    def _filtered(
        self,
        cls: ClassDefinition,
        filter_: Filter,
        expand_iri: Callable[[str], str] | None = None,
    ) -> Condition:
        """The condition of one filter: its slot resolved, its value typed (equality), kept (contains) or unread (absent).

        With ``expand_iri``, the value of an equality filter on an IRI slot (not an enum) is expanded
        before it is typed (PD-2); any other filter is left as it was sent.

        A slot name with dots is a path through references (D-4): every name but the last is a
        reference to an aggregate of the listing's database (``_hop``), the last is resolved on the
        class it reaches, and the condition's ``via`` holds the predicates of the hops, in order.

        Raises:
            BadQuery: The slot is not listable, the filter is both contains and absent, an absence
                filter names a path, a path has an empty segment, crosses more than ``MAX_HOPS``
                references or crosses a slot that is no reference to an aggregate of the database,
                or it fails as ``contains_condition`` or ``typed_value`` say.
        """
        if filter_.absent and PATH in filter_.slot:
            raise BadQuery(f"absent takes a slot of {cls.name}, not a path")
        current, slot, hops = self._resolved(cls, filter_.slot)
        via = hops or None
        if filter_.absent:
            if filter_.contains:
                raise BadQuery(f"a filter on {filter_.slot!r} cannot be both contains and absent")
            return Condition(predicate=str(self._predicate(slot)), value="", absent=True)
        if filter_.contains:
            return contains_condition(self._view, current, slot, filter_.value, via=via)
        terms = self._typed(slot, filter_.any_of or [filter_.value], expand_iri)
        condition = make_condition(self._predicate(slot), terms[0], via=via)
        if not filter_.any_of:
            return condition
        return condition.replaced(any_of=[str(t) for t in terms])

    def _typed(
        self, slot: SlotDefinition, texts: list[str], expand_iri: Callable[[str], str] | None
    ) -> list[URIRef | Literal]:
        """Each text typed as a value of ``slot``, an IRI slot's expanded first with ``expand_iri`` (PD-2)."""
        if expand_iri is not None and holds_iri_value(self._view, slot):
            texts = [expand_iri(text) for text in texts]
        return [typed_value(self._view, slot, text) for text in texts]

    def _resolved(
        self, cls: ClassDefinition, name: str
    ) -> tuple[ClassDefinition, SlotDefinition, list[str]]:
        """The class a filter's slot name reaches, its last slot, and the predicates of the hops (``via``), in order.

        Raises:
            BadQuery: The path has an empty segment, crosses more than ``MAX_HOPS`` references, or
                crosses a slot that is no reference to an aggregate of the database (``_hop``), or
                a segment is not a listable slot.
        """
        names = name.split(PATH)
        if len(names) > 1 and not all(names):
            raise BadQuery(f"{name!r} has an empty segment")
        if len(names) - 1 > MAX_HOPS:
            raise BadQuery(f"a filter crosses at most {MAX_HOPS} references")
        via: list[str] = []
        current = cls
        for position, segment in enumerate(names[:-1]):
            reference = self._slot(current, segment, family=position == 0)
            current = self._hop(current, reference)
            via.append(str(self._predicate(reference)))
        return current, self._slot(current, names[-1], family=len(names) == 1), via

    def _hop(self, cls: ClassDefinition, reference: SlotDefinition) -> ClassDefinition:
        """The class ``reference`` of ``cls`` points at, when a filter may cross it: an aggregate root of the listing's database.

        An abstract range is allowed; the tenant root is not (its graph is the meta graph, not
        ``<root>/graph``).

        Raises:
            BadQuery: The range is no aggregate root or is the tenant root, or it lives in another database.
        """
        name = underscore(reference.name)
        target = self._view.all_classes().get(str(reference.range))
        if (
            target is None
            or AGGREGATE_ROOT not in self._view.class_ancestors(target.name)
            or is_tenant_root(target)
        ):
            raise BadQuery(
                f"{cls.name} slot {name!r} is not a reference to an aggregate; "
                "a filter crosses references only"
            )
        database = database_of(self._view, target)
        if database != self._database:
            raise BadQuery(
                f"{cls.name} slot {name!r} refers to the {database.value} database; "
                "a filter stays in one database"
            )
        return target

    def _matches(self, cls: ClassDefinition, request: ListRequest) -> list[Condition] | None:
        """One contains condition per slot of ``q_in``, all of ``q``'s text (D-3); none when the request has no text match.

        Raises:
            BadQuery: Naming the slot and ``q_in``: it is no listable slot of ``cls`` (a path is none),
                or it is not a string or holds language strings.
        """
        if not request.match_slots:
            return None
        found: list[Condition] = []
        for name in request.match_slots:
            try:
                found.append(
                    contains_condition(
                        self._view, cls, self._slot(cls, name), request.match_text or ""
                    )
                )
            except BadQuery as refused:
                raise BadQuery(f"q_in {name!r}: {refused}") from refused
        return found

    def _sort(
        self, cls: ClassDefinition, by: str | None
    ) -> tuple[URIRef | None, bool, bool | None]:
        if by is None:
            return None, False, None
        descending = by.startswith(DESCENDING)
        name = by.removeprefix(DESCENDING)
        identifier = self._view.get_identifier_slot(cls.name)
        if identifier is not None and name == underscore(identifier.name):
            return None, descending, None
        if name in STAMPS and name not in self._listable(cls):
            return STAMPS[name], descending, True
        return self._predicate(self._slot(cls, name)), descending, None

    def _family(self, cls: ClassDefinition) -> list[str]:
        """The IRIs of ``cls`` and of the classes derived from it, sorted: the types a listed root may carry (D-3)."""
        if cls.name not in self._families:
            self._families[cls.name] = sorted(
                self._view.get_uri(kind, expand=True) for kind in family(self._view, cls.name)
            )
        return list(self._families[cls.name])

    def plan(
        self,
        cls: ClassDefinition,
        request: ListRequest,
        hidden: Iterable[str] = (),
        *,
        expand_iri: Callable[[str], str] | None = None,
    ) -> ListPlan:
        """The plan of ``request`` for the aggregates of ``cls``, leaving out the ``hidden`` graphs.

        An equality filter becomes a condition on the value typed by the range of its slot; given
        ``expand_iri``, the value of one on an IRI slot is expanded first (``None``: never). A contains
        filter keeps its text as sent, to be matched against the text of a string slot.

        Raises:
            BadQuery: A filter or the sort key names a slot the type does not offer, an equality
                filter's value is not a value of its slot, a contains filter is on a slot that is
                not a string or has no text, or a ``q_in`` slot is refused (``_matches``).
        """
        filtered = [self._filtered(cls, f, expand_iri) for f in request.filters or []]
        conditions, any_of = split_any_of(filtered)
        sort, descending, on_graph = self._sort(cls, request.sort)
        return ListPlan(
            target=self._view.get_uri(cls, expand=True),
            targets=self._family(cls),
            conditions=conditions or None,
            any_of=any_of or None,
            match_any=self._matches(cls, request),
            iris=request.iris,
            held_by=request.held_by,
            not_held_by=request.not_held_by,
            held_deep=request.held_deep,
            sort_by=str(sort) if sort else None,
            descending=descending,
            sort_on_graph=on_graph,
            limit=request.limit,
            offset=request.offset,
            hidden_graphs=[str(graph) for graph in hidden] or None,
        )
