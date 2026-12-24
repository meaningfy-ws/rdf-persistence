"""Behaviour the persistence mutation run found no test for, on the write side's ports and values
(assurance-retrofit 5.5): the store wrappers, the guarded catalogue, the mapper, the referrer rows,
the unique keys and the cascade's veiling."""

from types import SimpleNamespace

import pytest
from rdflib import RDF, Graph, Literal, URIRef

from rdf_persistence import InUse
from rdf_persistence.collaboration.domain.generated.rp_discussion import PostComment
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, NotFound
from rdf_persistence.core.domain.generated.rp_core import AggregateKey, DependenceLink
from rdf_persistence.persistence.services.cascade import Cascade
from rdf_persistence.persistence.services.catalogue import CataloguePage
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Condition,
    ListPlan,
    LookupPlan,
)
from rdf_persistence.persistence.services.mapper import Mapper, generated_models
from rdf_persistence.persistence.services.referrers import (
    dependent_targets,
    referrer_links,
    row_key,
    row_of,
)
from rdf_persistence.persistence.services.scope_guard import GuardedCatalogue
from rdf_persistence.persistence.services.store import ToolkitStore, TracedStore
from rdf_persistence.persistence.services.unique_keys import claims_of
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import MODULES, TOY_SCHEMA, book_iri, toy_mapper
from tests.unit.persistence.scope_guard_helpers import RecordingGuard

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Several aggregates of one tenant commit atomically"
)

EX = "https://example.org/ns/"
A, B, C = (f"{EX}{name}" for name in "abc")
CLS, PART_CLS, LINK_P, TEXT_P = (URIRef(EX + name) for name in ("Cls", "Part", "link", "text"))


# -- the store wrappers -----------------------------------------------------------------------


class Recorder:
    """A ``Store`` double that keeps the arguments of the calls the wrappers forward."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def query_within(self, dataset, sparql, **limits):
        self.calls.append((dataset, sparql, limits))
        return b"", "text/csv"

    async def put_graph(self, dataset, graph_iri, graph):
        self.calls.append((dataset, graph_iri, graph))


@pytest.mark.parametrize(
    "wrap", [ToolkitStore, lambda inner: TracedStore(inner, "fake")], ids=["toolkit", "traced"]
)
async def test_a_store_wrapper_forwards_every_argument(wrap):
    inner, graph = Recorder(), Graph()
    store = wrap(inner)
    limits = {"graphs": [A], "accept": "text/csv", "timeout_seconds": 3, "max_bytes": 9}

    await store.query_within("db", "SELECT", **limits)
    await store.put_graph("db", URIRef(B), graph)

    assert inner.calls == [("db", "SELECT", limits), ("db", URIRef(B), graph)], "nothing is changed"


# -- the guarded catalogue --------------------------------------------------------------------


class ListingGuard(RecordingGuard):
    """Keeps the roots a listing shows and the classes each predicate is judged in."""

    def __init__(self) -> None:
        super().__init__(hides=[A])
        self.shown: list[list[str]] = []
        self.judged: list[tuple] = []

    def visible_in_listing(self, roots, graph):
        self.shown.append(sorted(roots))
        return Graph()

    def refused_slot(self, predicate, class_iris=None):
        self.judged.append((predicate, class_iris))
        return None


class Catalogued:
    """A ``Catalogue`` double: it keeps each plan and answers fixed data."""

    def __init__(self) -> None:
        self.plans: list = []
        self.graph = Graph()
        for root, cls in ((A, CLS), (B, PART_CLS), (C, LINK_P)):
            self.graph.add((URIRef(root), RDF.type, cls))
        self.page_of = SimpleNamespace(items=[(URIRef(A), self.graph)])

    async def construct(self, plan):
        self.plans.append(plan)
        return self.graph

    async def lookup(self, plan):
        self.plans.append(plan)
        return []

    async def walk(self, plan):
        self.plans.append(plan)
        yield self.page_of

    async def page(self, plan):
        self.plans.append(plan)
        return self.page_of


def plan(**fields) -> ListPlan:
    return ListPlan(target=str(CLS), limit=10, offset=0, **fields)


@pytest.mark.parametrize(
    ("targets", "listed"),
    [(None, [A]), ([str(CLS), str(PART_CLS)], [A, B])],
    ids=["the-target", "the-family"],
)
async def test_a_constructed_listing_shows_the_roots_of_the_listed_classes(targets, listed):
    guard, inner = ListingGuard(), Catalogued()
    await GuardedCatalogue(inner, guard).construct(plan(targets=targets))
    assert guard.shown == [listed], "the guard judges the listed roots and no other subject"


async def test_a_lookup_forwards_the_plan_with_the_hidden_graphs():
    inner = Catalogued()
    lookup = LookupPlan(lookup_text="d", limit=10)
    await GuardedCatalogue(inner, ListingGuard()).lookup(lookup)
    assert inner.plans == [lookup.replaced(hidden_graphs=[A])], "the guard's graphs are left out"


@pytest.mark.parametrize("trusted", [False, True], ids=["caller", "trusted"])
async def test_a_page_and_a_walk_are_filtered_only_for_a_caller(trusted):
    guard, inner = ListingGuard(), Catalogued()
    catalogue = GuardedCatalogue(inner, guard)
    inner.page_of = CataloguePage(items=[(URIRef(A), inner.graph)], offset=0, total=1)

    if trusted:
        with guard.trusted("test"):
            await catalogue.page(plan())
            _ = [page async for page in catalogue.walk(plan())]
    else:
        await catalogue.page(plan())
        _ = [page async for page in catalogue.walk(plan())]

    assert guard.shown == ([] if trusted else [[A], [A]]), "each page names its roots"


async def test_a_condition_reached_through_references_is_judged_in_every_class():
    guard = ListingGuard()
    via = Condition(predicate=str(TEXT_P), value="x", via=[str(LINK_P)])
    await GuardedCatalogue(Catalogued(), guard).construct(plan(conditions=[via]))
    assert guard.judged == [(str(TEXT_P), None), (str(LINK_P), None)], "no family for a path"


# -- the mapper -------------------------------------------------------------------------------


def test_only_text_in_an_iri_slot_is_expanded():
    seen: list = []

    def expand(text: str) -> str:
        seen.append(text)
        return text

    mapper = Mapper(load_schema(TOY_SCHEMA), generated_models(*MODULES), expand_iri=expand)
    book = Book(id=book_iri(1), label="Dune").model_copy(update={"shelf": 42})

    copy = mapper.expanded(book)

    assert (copy.shelf, seen) == (42, []), "a value that is no text is left to its own check"


def test_a_served_command_keeps_no_payload_slot():
    command = PostComment(
        id="urn:uuid:5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c001",
        used_resource=book_iri(1),
        body_value="hello",
    )

    served = toy_mapper().served(command)

    assert served.activity.body_value is None, "the payload is not recorded"
    assert Literal("hello") not in [o for _, _, o in served.triples], "nor stated"


# -- the referrer rows ------------------------------------------------------------------------


@pytest.mark.spec("rp-reverse-references", "A class may refuse deletion while referenced")
@pytest.mark.parametrize("subject_class", [None, str(PART_CLS)], ids=["root", "part"])
def test_a_referrer_row_is_read_from_a_solution(subject_class):
    subject = "UNDEF" if subject_class is None else f"<{subject_class}>"
    query = (
        "SELECT ?referrer ?class ?subject_class ?p WHERE { VALUES "
        f"(?referrer ?class ?subject_class ?p) {{ (<{A}> <{CLS}> {subject} <{LINK_P}>) }} }}"
    )
    (result,) = Graph().query(query)

    expected = ReferrerRow(
        referrer=A, referrer_class=str(CLS), subject_class=subject_class, predicate=str(LINK_P)
    )
    assert row_of(result) == expected, "every column is read"
    assert row_key(expected) == (A, str(CLS), subject_class or "", str(LINK_P)), (
        "an absent subject class sorts first"
    )


@pytest.mark.spec("rp-reverse-references", "A class may refuse deletion while referenced")
def test_the_links_of_a_root_are_its_own_and_its_parts_links_to_other_iris():
    root, part, other = URIRef(A), URIRef(B), URIRef(C)
    triples = [
        (root, RDF.type, CLS),
        (part, RDF.type, PART_CLS),
        (root, LINK_P, other),
        (part, LINK_P, other),
        (root, TEXT_P, Literal(C)),
        (part, LINK_P, root),
    ]

    links = referrer_links(A, triples, ())

    rows = [
        (
            C,
            ReferrerRow(
                referrer=A, referrer_class=str(CLS), subject_class=s, predicate=str(LINK_P)
            ),
        )
        for s in (None, str(PART_CLS))
    ]
    assert links == rows, "no literal, no type statement, no link back to the root itself"


@pytest.mark.spec("rp-reverse-references", "A class may refuse deletion while referenced")
def test_a_record_depends_on_what_its_own_link_of_its_own_class_points_at():
    record, other = URIRef(A), URIRef(B)
    triples = [
        (record, RDF.type, CLS),
        (record, LINK_P, URIRef(C)),
        (record, TEXT_P, URIRef(EX + "x")),
        (other, RDF.type, PART_CLS),
        (other, LINK_P, URIRef(EX + "y")),
    ]

    targets = dependent_targets(A, triples, [(CLS, LINK_P), (PART_CLS, TEXT_P)])

    assert targets == {C}, "another subject's class or link is not the record's"


# -- unique keys ------------------------------------------------------------------------------


@pytest.mark.spec("rp-aggregate-store", "Unique keys hold across the aggregates of a tenant")
@pytest.mark.parametrize(
    ("counts_absent", "values"),
    [
        (False, ["one", "two"]),
        (True, ["one", "two"]),
        (True, [str(v.ABSENT_KEY_VALUE)]),
    ],
    ids=["two-values", "two-values-counting-absences", "the-absent-marker"],
)
def test_a_refused_key_slot_names_the_root(counts_absent, values):
    key = AggregateKey(
        key_name="k",
        root_class=str(CLS),
        key_predicates=[str(TEXT_P)],
        key_counts_absent=counts_absent,
    )
    objects = [URIRef(x) if x == str(v.ABSENT_KEY_VALUE) else Literal(x) for x in values]
    triples = [(URIRef(A), RDF.type, CLS), *((URIRef(A), TEXT_P, o) for o in objects)]

    with pytest.raises(InvalidBody, match=A):
        claims_of([key], A, triples)


# -- the cascade ------------------------------------------------------------------------------

LINK = DependenceLink(part_classes=[str(PART_CLS)], pointer=str(LINK_P), whole_classes=[str(CLS)])


def cascade_of(*, may_read=None, rows=(), asked=True, graph_of=URIRef) -> Cascade:
    async def query(text):
        return list(rows)

    async def ask(text):
        return asked

    return Cascade(
        [LINK], 10, URIRef(EX + "registry"), may_read, graph_of=graph_of, query=query, asked=ask
    )


def part_of(part: str, whole: str) -> list:
    return [(URIRef(part), RDF.type, PART_CLS), (URIRef(part), LINK_P, URIRef(whole))]


@pytest.mark.spec("rp-reverse-references", "A class may refuse deletion while referenced")
async def test_an_in_use_refusal_that_names_nothing_hidden_is_the_one_given():
    error = InUse("in use", iris=(A,))
    assert cascade_of(may_read=lambda iri: False).veil_in_use(error) is error


@pytest.mark.spec("rp-reverse-references", "A class may refuse deletion while referenced")
async def test_a_veiled_in_use_refusal_keeps_the_referrers_and_names_the_removed_root():
    row = SimpleNamespace(whole=A, part=B, type=str(PART_CLS), version="v")
    cascade = cascade_of(may_read=lambda iri: iri != B, rows=[row])

    async def ignore(*_):
        return None

    await cascade.expand({A}, lambda part: False, ignore)
    error = InUse(
        "in use",
        iris=(B,),
        referrers=((C, str(CLS), str(LINK_P)),),
        more_count=2,
        hidden_count=3,
        filtered=True,
    )

    veiled = cascade.veil_in_use(error)

    kept = ("referrers", "more_count", "hidden_count", "filtered")
    assert veiled.iris == (A,), "the hidden part is replaced by the removed root"
    assert [getattr(veiled, f) for f in kept] == [getattr(error, f) for f in kept], "all kept"
    assert veiled.__cause__ is error, "the original stays for the logs"


async def test_a_collected_whole_of_no_whole_class_is_refused_whatever_else_is_typed_there():
    cascade = cascade_of()
    cascade.note_part(B, part_of(B, A))
    triples = ((URIRef(A), RDF.type, LINK_P), (URIRef(C), RDF.type, CLS))

    with pytest.raises(NotFound, match=A):
        await cascade.check_wholes([], {A: triples}, 0)


@pytest.mark.parametrize(
    ("found", "gone"),
    [({}, A), ({URIRef("g:2"): "v"}, B)],
    ids=["the-first-whole-by-iri-is-named", "a-present-one-does-not-stop-the-check"],
)
async def test_a_gone_whole_is_named(found, gone):
    graphs = {A: URIRef("g:2"), B: URIRef("g:1")}  # the graph order is the reverse of the IRI order
    cascade = cascade_of(graph_of=graphs.__getitem__, rows=[SimpleNamespace(whole=A)])
    for part, whole in ((EX + "p1", B), (EX + "p2", A)):
        cascade.note_part(part, part_of(part, whole))
    await cascade.check_wholes([], {}, 0)

    with pytest.raises(NotFound, match=gone):
        await cascade.refuse_gone_wholes(found, [])


async def test_a_whole_guarded_as_present_does_not_stop_the_check_of_the_next():
    graphs = {A: URIRef("g:1"), B: URIRef("g:2")}
    cascade = cascade_of(graph_of=graphs.__getitem__)
    for part, whole in ((EX + "p1", A), (EX + "p2", B)):
        cascade.note_part(part, part_of(part, whole))
    await cascade.check_wholes([], {}, 0)

    with pytest.raises(NotFound, match=B):
        await cascade.refuse_gone_wholes({}, [graphs[A]])


async def test_a_constructed_listing_takes_no_other_statement_for_a_type():
    guard, inner = ListingGuard(), Catalogued()
    inner.graph.add((URIRef(EX + "other"), URIRef(EX + "about"), CLS))

    await GuardedCatalogue(inner, guard).construct(plan())

    assert guard.shown == [[A]], "a mention of the class lists nothing"


async def test_a_late_part_refusal_names_the_removed_root():
    cascade = cascade_of(rows=[SimpleNamespace(root=A)])
    cascade.note_unlated([A])

    with pytest.raises(Conflict, match=A):
        await cascade.refuse_late_parts([])
