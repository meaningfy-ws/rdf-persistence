"""Listings (PD-15): what a page of aggregates asks for, and the one query that reads it.

A listing is the aggregates of one type in a tenant, filtered on the type's slots (equality, or
contains for a name ending in ``~``), ordered by IRI or by one slot, and cut into a page. The
query string becomes a ``ListRequest``; against the
type's slots it becomes a ``ListPlan`` of typed terms (a filter value is typed by the range of its
slot, never pasted into the query as text); the plan becomes one ``CONSTRUCT`` that returns the
triples of the page's aggregates and the size of the whole listing.
"""

import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.formatutils import underscore
from linkml_runtime.utils.schemaview import SchemaView
from pydantic import ValidationError
from rdflib import Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.generated.rp_core import DatabaseKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    contains_patterns,
    count,
    fill_terms,
    fragment,
    hop_patterns,
    is_absolute_iri,
    join,
    match_patterns,
    no_value_patterns,
    order_by,
    term,
    term_list,
)
from rdf_persistence.iris.domain.layout import GRAPH_SUFFIX, root_of_graph
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    Filter,
    ListPlan,
    ListRequest,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.generated.templates.rp_schema_templates import ListingTerms
from rdf_persistence.schema.services.schema_structure import (
    AGGREGATE_ROOT,
    database_of,
    family,
    holds_iri,
    holds_lang_string,
    holds_owned_part,
    holds_text,
    is_bookkeeping,
    is_internal,
    is_tenant_root,
    served_roots,
)
from rdf_persistence.schema.services.served_structure import holds_iri_value, rdf_term

LIMIT, OFFSET, SORT, ABSENT = "limit", "offset", "sort", "absent"
# The largest page a listing gives: the bound the generated request model enforces.
PAGE = next(m.le for m in ListRequest.model_fields["limit"].metadata if hasattr(m, "le"))
# The furthest position a page can start at: the bound the generated request model enforces.
MAX_OFFSET = next(m.le for m in ListRequest.model_fields["offset"].metadata if hasattr(m, "le"))
RESERVED = frozenset({LIMIT, OFFSET, SORT, ABSENT})
# A parameter name ending in it asks for a contains filter on the name without it.
CONTAINS = "~"
DESCENDING = "-"
# A slot name with it crosses references: ``written_by.label`` is the label of the book's author.
PATH = "."
# The most references a filter crosses.
MAX_HOPS = 3
_DIGITS = re.compile(r"[0-9]+")

# The aggregates of the class whose graphs are registered, that hold every filter's statement and are
# not hidden from the caller. Used by the count and by the page, which differ in what they select.
MATCHING = """
  GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
  GRAPH ?graph { ?root a ?type . VALUES ?type { $targets } $patterns }
  FILTER (?graph NOT IN ($hidden))
"""
COUNT = "SELECT (COUNT(DISTINCT ?root) AS ?total) WHERE { " + MATCHING + " }"
PAGE_BY_IRI = (
    "SELECT DISTINCT ?root ?graph WHERE { "
    + MATCHING
    + " } ORDER BY $order LIMIT $limit OFFSET $offset"
)
# A slot may hold several values: an aggregate sorts by the smallest of them.
PAGE_BY_SLOT = (
    "SELECT ?root ?graph (MIN(?value) AS ?key) WHERE { "
    + MATCHING
    + " OPTIONAL { GRAPH ?graph { ?root $p_sort ?value } } }"
    # With no match the engine still answers one group with no root, which would join every graph.
    + " GROUP BY ?root ?graph HAVING (BOUND(?root)) ORDER BY $order LIMIT $limit OFFSET $offset"
)
_LISTING = """
CONSTRUCT { ?s ?p ?o . ?s $p_listed_in ?graph . $target $p_total ?total } WHERE {
  { %s }
  UNION
  { { %s } GRAPH ?graph { ?s ?p ?o } }
}
"""


def _number(name: str, values: list[str]) -> int | None:
    """The one non-negative whole number a parameter holds, or None when it is not sent."""
    if not values:
        return None
    if len(values) > 1 or not _DIGITS.fullmatch(values[0]):
        raise BadQuery(f"{name} must be given once, as a whole number")
    return int(values[0])


def _sent(params: Iterable[tuple[str, str]]) -> defaultdict[str, list[str]]:
    sent: defaultdict[str, list[str]] = defaultdict(list)
    for name, value in params:
        sent[name].append(value)
    return sent


def _paging(sent: Mapping[str, list[str]]) -> dict[str, int]:
    """The ``limit`` and ``offset`` that were sent, as whole numbers."""
    numbers = {name: _number(name, sent.get(name, [])) for name in (LIMIT, OFFSET)}
    return {name: number for name, number in numbers.items() if number is not None}


def list_request(params: Iterable[tuple[str, str]]) -> ListRequest:
    """The listing a query string asks for: ``limit``, ``offset``, ``sort``, ``absent``, every other parameter a filter.

    A name ending in ``~`` is a contains filter on the name without that last ``~`` (``label~=dune``);
    any other name is an equality filter. The value is taken as sent. The reserved names are compared
    before the ``~`` is stripped, so ``sort~`` is a filter on the slot ``sort``. Each ``absent`` value
    names a slot the aggregates must hold no value for (``absent=published``).

    Raises:
        BadQuery: ``limit`` is not between 1 and ``PAGE``, ``offset`` is not between 0 and
            ``MAX_OFFSET``, a number is not a whole number, or ``limit``, ``offset`` or ``sort``
            is given twice.
    """
    sent = _sent(params)
    if len(sent[SORT]) > 1:
        raise BadQuery("sort must be given once")
    filters = [
        Filter(slot=name.removesuffix(CONTAINS), value=value, contains=name.endswith(CONTAINS))
        for name, values in sent.items()
        if name not in RESERVED
        for value in values
    ] + [Filter(slot=name, value="", absent=True) for name in sent[ABSENT]]
    try:
        return ListRequest(
            **_paging(sent), sort=sent[SORT][0] if sent[SORT] else None, filters=filters or None
        )
    except ValidationError as error:
        raise BadQuery(
            f"limit is between 1 and {PAGE} and offset between 0 and {MAX_OFFSET}"
        ) from error


def page_request(params: Iterable[tuple[str, str]], refusal: str) -> ListRequest:
    """The paging a query string asks for, where a filter, ``absent`` or ``sort`` is not taken (PD-2).

    Raises:
        BadQuery: ``refusal`` when the query holds a filter, ``absent`` or ``sort``; else as
            ``list_request`` for paging.
    """
    request = list_request(params)
    if request.filters or request.sort:
        raise BadQuery(refusal)
    return request


def listable_slots(view: SchemaView, cls: ClassDefinition) -> dict[str, SlotDefinition]:
    """The slots of ``cls`` a listing may filter or sort on, by name.

    Not the identifier (the IRI orders by itself), not the bookkeeping and ``internal`` slots, not
    the parts the aggregate owns, and not a slot named like a paging parameter.
    """
    return {
        underscore(slot.name): slot
        for slot in view.class_induced_slots(cls.name)
        if not (
            slot.identifier
            or is_internal(slot)
            or is_bookkeeping(slot)
            or holds_owned_part(view, slot)
            or underscore(slot.name) in RESERVED
        )
    }


def family_kinds(view: SchemaView, cls: ClassDefinition) -> list[ClassDefinition]:
    """The concrete, non-mixin classes of ``cls``'s family a route of ``cls`` may carry: ``cls`` first, then by name (D-8)."""
    return [cls, *family(view, cls.name, concrete=True)[1:]]


def family_listable_slots(view: SchemaView, cls: ClassDefinition) -> dict[str, SlotDefinition]:
    """The slots a listing of ``cls`` may filter or sort on: those of ``cls`` and of its kinds (D-7).

    A name some kind induces but ``listable_slots`` excludes for it (internal, bookkeeping, an
    owned part) is left out, ``cls``'s own included: the filter would probe a value the rendering
    hides. Every other listable slot of ``cls`` itself is kept, as ``cls`` induces it, whatever
    its descendants declare about range or multiplicity (F-W1). A name only descendants have is
    kept only when every kind inducing it induces it with the same ``slot_uri``, ``range`` and
    ``multivalued`` (DEC-7: the same filter would otherwise change meaning); the slot is then the
    one the first kind by name induces. The kinds
    are ``family_kinds``: an abstract or mixin descendant is never stored, so it adds no slot. A
    class without descendants gets ``listable_slots`` as it is.
    """
    kinds = sorted(family_kinds(view, cls), key=lambda kind: kind.name)
    by_name: dict[str, list[SlotDefinition]] = {}
    hidden: set[str] = set()
    for kind in kinds:
        listable = listable_slots(view, kind)
        hidden |= {
            underscore(slot.name)
            for slot in view.class_induced_slots(kind.name)
            if underscore(slot.name) not in listable
        }
        for key, slot in listable.items():
            by_name.setdefault(key, []).append(slot)

    def shape(slot: SlotDefinition) -> tuple[str, str | None, bool]:
        return (view.get_uri(slot, expand=True), slot.range, bool(slot.multivalued))

    own = listable_slots(view, cls)
    return {
        key: own.get(key, slots[0])
        for key, slots in sorted(by_name.items())
        if key not in hidden and (key in own or len({shape(slot) for slot in slots}) == 1)
    }


def sort_keys(view: SchemaView, cls: ClassDefinition) -> list[str]:
    """The keys a listing of ``cls`` may be ordered by, ascending then descending: the identifier and the family's listable slots."""
    identifier = view.get_identifier_slot(cls.name)
    names = [
        *([underscore(identifier.name)] if identifier else []),
        *sorted(family_listable_slots(view, cls)),
    ]
    return [*names, *(f"{DESCENDING}{name}" for name in names)]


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


def plan_targets(plan: ListPlan) -> SparqlTerm:
    """The types ``plan`` lists by, as the list of ``MATCHING``'s ``$targets``."""
    return join(term(URIRef(iri)) for iri in plan.targets or [plan.target])


def _asked_roots(iris: list[str]) -> SparqlTerm:
    """The pattern that keeps the roots in ``iris``; none asked keeps none (some engines refuse an empty ``VALUES``)."""
    if not iris:
        return SparqlTerm("FILTER (?root != ?root)")
    return fragment("VALUES ?root { $roots }", roots=join(term(URIRef(iri)) for iri in iris))


def plan_terms(
    registry: URIRef, plan: ListPlan, *, limit: int | None = None, offset: int | None = None
) -> ListingTerms:
    """The terms of the listing templates for ``plan``: its conditions and ``iris`` as patterns, its order and its page.

    ``limit`` and ``offset`` replace the plan's page.
    """
    by_slot = plan.sort_by is not None
    keys = (
        (("key", bool(plan.descending)), ("root", False))
        if by_slot
        else (("root", bool(plan.descending)),)
    )
    patterns = condition_patterns("root", plan.conditions or [], plan.hidden_graphs or [])
    asked = [] if plan.iris is None else [_asked_roots(plan.iris)]
    return v.listing_terms(
        registry,
        target=URIRef(plan.target),
        patterns=join([patterns, *asked]),
        hidden=term_list(URIRef(graph) for graph in plan.hidden_graphs or []),
        order=order_by(*keys),
        limit=count(plan.limit if limit is None else limit),
        offset=count(plan.offset if offset is None else offset),
        sort=URIRef(plan.sort_by) if plan.sort_by is not None else None,
    )


def listing_query(registry: URIRef, plan: ListPlan) -> str:
    """The query for ``plan`` over the tenant's registry graph ``registry``."""
    page = PAGE_BY_SLOT if plan.sort_by is not None else PAGE_BY_IRI
    return fill_terms(
        _LISTING % (COUNT, page), plan_terms(registry, plan), targets=plan_targets(plan)
    )


def total_of(answer: Graph, plan: ListPlan) -> int:
    """The size of the whole listing, which the query states about the listed class."""
    total = answer.value(URIRef(plan.target), v.TOTAL)
    assert total is not None, "the listing query always answers the total"
    assert isinstance(total, Literal), "the total is a literal"
    return int(total.toPython())


def _order_key(graph: Graph, root: URIRef, sort: URIRef) -> tuple:
    """The key an aggregate sorts by: its smallest value of the sort slot; none sorts first."""
    values = [o.toPython() if isinstance(o, Literal) else str(o) for o in graph.objects(root, sort)]
    return (1, min(values)) if values else (0,)


def _by_listed_graph(answer: Graph) -> defaultdict[str, Graph]:
    """The answer's triples by the root of the graph their subject was listed in, without ``listedIn``."""
    parts: defaultdict[str, Graph] = defaultdict(Graph)
    listed_in = {s: g for s, _, g in answer.triples((None, v.LISTED_IN, None))}
    for s, p, o in answer:
        if p != v.LISTED_IN and s in listed_in:
            parts[str(root_of_graph(str(listed_in[s])))].add((s, p, o))
    return parts


def items_of(answer: Graph, plan: ListPlan) -> list[tuple[URIRef, Graph]]:
    """The aggregates of the page with their triples, in the order of the listing.

    The query selects the page but returns triples, which carry no order, so the order is rebuilt:
    by IRI, then by the sort slot's smallest value with the IRI breaking ties. Each item is the
    aggregate's root and its triples, the statements about its graph included. A triple belongs to
    the aggregate whose graph the query found its subject in (``listedIn``, PD-7), whatever the
    subject's IRI looks like.
    """
    roots = {
        str(root_of_graph(s)) for s, p, _ in answer if p == v.VERSION and isinstance(s, URIRef)
    }
    parts = _by_listed_graph(answer)
    sort = URIRef(plan.sort_by) if plan.sort_by else None
    descending = bool(plan.descending)
    ordered = sorted(roots, reverse=descending and sort is None)
    if sort is not None:
        ordered.sort(key=lambda root: _order_key(answer, URIRef(root), sort), reverse=descending)
    return [(URIRef(root), parts[root]) for root in ordered]
