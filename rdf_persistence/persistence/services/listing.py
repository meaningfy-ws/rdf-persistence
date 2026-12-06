"""Listings (PD-15): what a page of aggregates asks for, and the one query that reads it.

A listing is the aggregates of one type in a tenant, filtered on the type's slots (equality, or
contains for a name ending in ``~``), ordered by IRI or by one slot, and cut into a page. The
query string becomes a ``ListRequest``; against the
type's slots it becomes a ``ListPlan`` of typed terms (a filter value is typed by the range of its
slot, never pasted into the query as text); the plan becomes one ``CONSTRUCT`` that returns the
triples of the page's aggregates and the size of the whole listing.
"""

from collections.abc import Callable, Iterable, Mapping

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.generated.rp_core import DatabaseKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    contains_patterns,
    hop_patterns,
    is_absolute_iri,
    join,
    match_patterns,
    no_value_patterns,
)
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListPlan,
    ListRequest,
)
from rdf_persistence.persistence.services.list_request import DESCENDING, MAX_HOPS, PATH
from rdf_persistence.schema.services.schema_structure import (
    AGGREGATE_ROOT,
    database_of,
    family,
    family_listable_slots,
    holds_iri,
    holds_lang_string,
    holds_text,
    is_tenant_root,
    listable_slots,
    served_roots,
)
from rdf_persistence.schema.services.served_structure import holds_iri_value, rdf_term


def _refuse_lang_string(view: SchemaView, slot: SlotDefinition) -> None:
    """Refuse a filter on a slot of language strings, naming it (PD-16, D-15).

    Raises:
        BadQuery: The slot holds language strings.
    """
    if holds_lang_string(view, slot):
        raise BadQuery(
            f"slot {underscore(slot.name)!r} holds language strings; "
            "a language string cannot be filtered on"
        )


def typed_value(view: SchemaView, slot: SlotDefinition, text: str) -> URIRef | Literal:
    """``text`` as a value of the slot, the way the store holds it (``rdf_term``).

    Raises:
        BadQuery: The text is not a value of the slot's range, or the slot holds language strings.
    """
    _refuse_lang_string(view, slot)
    range_ = slot.range or str(view.schema.default_range)
    is_enum = range_ in view.all_enums()
    if not is_enum and holds_iri(view, slot) and not is_absolute_iri(text):
        raise BadQuery(f"{text!r} is not an IRI")
    try:
        term = rdf_term(view, slot, text)
    except ValueError as error:
        raise BadQuery(str(error)) from error
    if isinstance(term, Literal) and term.ill_typed and not is_enum:
        raise BadQuery(f"{text!r} is not a {range_}")
    return term


def _condition(
    predicate: URIRef, value: URIRef | Literal, via: list[str] | None = None
) -> Condition:
    """The condition that the aggregate has ``predicate`` with ``value`` (through ``via``), as the plan keeps it."""
    if isinstance(value, URIRef):
        return Condition(predicate=str(predicate), value=str(value), reference=True, via=via)
    datatype = str(value.datatype) if value.datatype else None
    return Condition(predicate=str(predicate), value=str(value), datatype=datatype, via=via)


def _term(condition: Condition) -> URIRef | Literal:
    if condition.reference:
        return URIRef(condition.value)
    return Literal(
        condition.value, datatype=URIRef(condition.datatype) if condition.datatype else None
    )


def condition_pairs(conditions: Iterable[Condition]) -> list[tuple[URIRef, URIRef | Literal]]:
    """The ``(predicate, value)`` each condition of a plan asks for: equality conditions only; use ``condition_patterns``."""
    return [(URIRef(c.predicate), _term(c)) for c in conditions]


def _path_patterns(variable: str, n: int, condition: Condition, hidden: list[URIRef]) -> SparqlTerm:
    """One path condition, the ``n``-th of its plan: its hops nested in one ``FILTER EXISTS`` (D-2).

    Hop ``j`` (from 1) binds ``?{variable}_p{n}_{j}``; the condition's own statement is tested on the last.
    """
    via = [URIRef(predicate) for predicate in condition.via or []]
    last = f"{variable}_p{n}_{len(via)}"
    if condition.contains:
        patterns = contains_patterns(
            last, [(URIRef(condition.predicate), Literal(condition.value))]
        )
    else:
        patterns = match_patterns(last, condition_pairs([condition]))
    for j in range(len(via), 0, -1):
        subject = variable if j == 1 else f"{variable}_p{n}_{j - 1}"
        patterns = hop_patterns(
            subject, via[j - 1], f"{variable}_p{n}_{j}", GRAPH_SUFFIX, hidden, patterns
        )
    return SparqlTerm(f"FILTER EXISTS {{ {patterns} }}")


def condition_patterns(
    variable: str, conditions: Iterable[Condition], hidden: Iterable[str] = ()
) -> SparqlTerm:
    """The patterns that hold every condition of a plan on ``?variable``: the one renderer of conditions.

    An equality condition is a ``?variable <predicate> <value> .`` triple pattern; a contains condition
    is a ``FILTER EXISTS`` on a value of the predicate holding its text, ignoring case; an absent
    condition is a ``FILTER NOT EXISTS`` on a value of the predicate (``no_value_patterns``). A condition
    with a ``via`` crosses references: its hops nest in one ``FILTER EXISTS``, one row per root, and each
    hop leaves out the ``hidden`` graphs; a condition set with no path never reads ``hidden``. The
    listing, ``Session.matches`` and the commit guard all render through it, so they agree.
    """
    conditions = list(conditions)
    hidden_graphs = [URIRef(graph) for graph in hidden]
    paths = [c for c in conditions if c.via]
    parts = [
        _root_patterns(variable, [c for c in conditions if not c.via]),
        *(_path_patterns(variable, n, c, hidden_graphs) for n, c in enumerate(paths)),
    ]
    return join(part for part in parts if part)


def _root_patterns(variable: str, conditions: list[Condition]) -> SparqlTerm:
    """The conditions on the listed aggregate itself: equal, then contains, then absent."""
    equal = [c for c in conditions if not c.contains and not c.absent]
    containing = [(URIRef(c.predicate), Literal(c.value)) for c in conditions if c.contains]
    absent = [URIRef(c.predicate) for c in conditions if c.absent]
    parts = [
        match_patterns(variable, condition_pairs(equal)),
        contains_patterns(variable, containing),
        no_value_patterns(variable, absent),
    ]
    return join(part for part in parts if part)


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
                or it fails as ``_contains`` or ``typed_value`` say.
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
            return self._contains(current, slot, filter_.value, via=via)
        value = filter_.value
        if expand_iri is not None and holds_iri_value(self._view, slot):
            value = expand_iri(value)
        return _condition(self._predicate(slot), typed_value(self._view, slot, value), via=via)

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

    def _contains(
        self, cls: ClassDefinition, slot: SlotDefinition, text: str, via: list[str] | None = None
    ) -> Condition:
        """The condition that a value of ``slot`` contains ``text``, ignoring case, through ``via``.

        Raises:
            BadQuery: The slot is not a string slot, or the text is empty.
        """
        name = underscore(slot.name)
        _refuse_lang_string(self._view, slot)
        if not holds_text(self._view, slot):
            raise BadQuery(f"{cls.name} slot {name!r} is not a string; ~= takes a string slot")
        if not text:
            raise BadQuery(f"~= on {name!r} needs at least one character")
        return Condition(predicate=str(self._predicate(slot)), value=text, contains=True, via=via)

    def _sort(self, cls: ClassDefinition, key: str | None) -> tuple[URIRef | None, bool]:
        if key is None:
            return None, False
        descending = key.startswith(DESCENDING)
        name = key.removeprefix(DESCENDING)
        identifier = self._view.get_identifier_slot(cls.name)
        if identifier is not None and name == underscore(identifier.name):
            return None, descending
        return self._predicate(self._slot(cls, name)), descending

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
                filter's value is not a value of its slot, or a contains filter is on a slot that is
                not a string or has no text.
        """
        conditions = [self._filtered(cls, f, expand_iri) for f in request.filters or []]
        sort, descending = self._sort(cls, request.sort)
        return ListPlan(
            target=self._view.get_uri(cls, expand=True),
            targets=self._family(cls),
            conditions=conditions or None,
            iris=request.iris,
            sort_by=str(sort) if sort else None,
            descending=descending,
            limit=request.limit,
            offset=request.offset,
            hidden_graphs=[str(graph) for graph in hidden] or None,
        )
