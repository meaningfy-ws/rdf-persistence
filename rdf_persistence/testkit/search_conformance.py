"""The ``Catalogue.search`` conformance suite: one set of cases, run against the fake and against Fuseki (search D-7, DEC-13).

Each case takes a ``Catalogue``, its ``Store``, the name of a fresh dataset and the tenant's registry
graph; it seeds its own aggregates (a registry row and one graph each), builds its own ``SearchPlan``
and asserts the answer. There is no second matcher: the expected roots are written in the case. A
divergence between the fake and Fuseki is a bug in the fake, or a finding to report. Run a case with
``run_search_case``, which creates the dataset and drops it afterwards.
"""

import uuid
from collections.abc import Awaitable, Callable

from rdflib import RDFS, SKOS, Literal, URIRef

from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.generated.rp_persistence_services import LookupKind
from rdf_persistence.persistence.services.sparql_catalogue import SparqlCatalogue
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.testkit.search_seed import (
    BOOK,
    DESCRIPTION,
    LABEL,
    NOTE,
    OTHER,
    REGISTRY,
    TERM,
    found,
    lookup_rows,
    numbers,
    plan,
    root,
    seed,
)

SearchCase = Callable[[Catalogue, Store, str, URIRef], Awaitable[None]]


async def every_word_is_required(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-1
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("Dune")),
               (DESCRIPTION, Literal("The desert planet")))  # fmt: skip
    await seed(store, dataset, registry, root(2), BOOK, (LABEL, Literal("Desert")))
    hits = await found(catalogue, plan("dune", "desert"))
    assert numbers(hits) == [1], "only the book holding both words"
    assert not hits.has_more, "nothing follows"


async def words_may_sit_in_one_value(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-2
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("Dune")),
               (DESCRIPTION, Literal("The desert planet")))  # fmt: skip
    await seed(store, dataset, registry, root(2), BOOK, (LABEL, Literal("Desert")))
    hits = await found(catalogue, plan("desert", "planet"))
    assert numbers(hits) == [1], "both words in the description of the first book"


async def labels_holding_every_word_come_first(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-3
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("Dune")),
               (DESCRIPTION, Literal("The desert planet")))  # fmt: skip
    await seed(store, dataset, registry, root(3), BOOK, (LABEL, Literal("Desert Planet")))
    hits = await found(catalogue, plan("desert", "planet"))
    assert numbers(hits) == [3, 1], "the label holding both words first, then the description"


async def case_is_ignored(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-4
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("desert")))
    hits = await found(catalogue, plan("DESERT"))
    assert numbers(hits) == [1], "an upper case word finds a lower case value"


async def accented_case_is_ignored(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-4b
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("wüste")))
    hits = await found(catalogue, plan("WÜSTE"))
    assert numbers(hits) == [1], "accented Latin case is ignored, on both stores (RISK-2)"


async def a_word_is_no_pattern(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-4c
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("abc")))
    await seed(store, dataset, registry, root(2), BOOK, (LABEL, Literal("a.c")))
    hits = await found(catalogue, plan("a.c"))
    assert numbers(hits) == [2], "the dot is a dot, not any character"


async def a_language_narrows_the_values(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-5
    await seed(
        store,
        dataset,
        registry,
        root(1),
        TERM,
        (SKOS.definition, Literal("arid land", lang="en")),
        (SKOS.definition, Literal("trockenes Land", lang="de")),
        (NOTE, Literal("dry")),
    )
    asked = [("trockenes", "en", []), ("trockenes", "de", [1]), ("dry", "en", [1])]
    for word, lang, expected in asked:
        hits = await found(catalogue, plan(word, types=[TERM], lang=lang))
        assert numbers(hits) == expected, f"{word!r} in language {lang!r}"


async def a_language_takes_its_sub_tags(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-6
    await seed(
        store, dataset, registry, root(1), TERM, (SKOS.definition, Literal("arid", lang="en-GB"))
    )
    hits = await found(catalogue, plan("arid", types=[TERM], lang="en"))
    assert numbers(hits) == [1], "a value tagged en-GB is read under en"


async def a_hidden_graph_is_left_out(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-7
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("Desert A")))
    await seed(store, dataset, registry, root(2), BOOK, (LABEL, Literal("Desert B")))
    hits = await found(catalogue, plan("desert", limit=1, hidden=[str(graph_iri(root(2)))]))
    assert numbers(hits) == [1], "the hidden book is not answered"
    assert not hits.has_more, "a hidden hit after the last visible one never shows as more"


async def a_type_out_of_scope_is_left_out(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-8
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("Desert")))
    await seed(store, dataset, registry, root(2), OTHER, (LABEL, Literal("Desert")))
    hits = await found(catalogue, plan("desert", types=[BOOK]))
    assert numbers(hits) == [1], "an aggregate of a type outside the plan is not answered"


async def the_window_pages_and_says_more(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-9
    for n in range(1, 6):
        await seed(store, dataset, registry, root(n), BOOK, (LABEL, Literal(f"Desert {n}")))
    pages = [await found(catalogue, plan("desert", limit=2, offset=o)) for o in (0, 2, 4)]
    assert [len(p.hit_roots) for p in pages] == [2, 2, 1], "two, two and one root"
    assert [p.has_more for p in pages] == [True, True, False], "more follows the first two pages"
    assert [n for p in pages for n in numbers(p)] == [1, 2, 3, 4, 5], "one stable order"


async def no_rows_answers_nothing(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-10
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("Desert")))
    hits = await found(catalogue, plan("desert", rows=[]))
    assert hits.hit_roots == [], "no slot to read, no root"
    assert not hits.has_more, "and nothing follows"


async def a_word_is_only_text(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-11
    await seed(store, dataset, registry, root(1), BOOK, (LABEL, Literal("Desert")))
    hits = await found(catalogue, plan('x") } DROP ALL #'))
    assert hits.hit_roots == [], "the word is text: no match, no error"
    assert numbers(await found(catalogue, plan("desert"))) == [1], "nothing was dropped"


async def a_label_in_another_language_does_not_rank_first(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-14
    await seed(
        store,
        dataset,
        registry,
        root(2),
        TERM,
        (RDFS.label, Literal("Desert", lang="en")),
        (RDFS.label, Literal("Wüste", lang="de")),
        (SKOS.definition, Literal("Wüste, desert", lang="de")),
    )
    await seed(
        store, dataset, registry, root(3), TERM, (RDFS.label, Literal("Desert Fox", lang="de"))
    )
    german = await found(catalogue, plan("desert", types=[TERM], lang="de"))
    assert numbers(german) == [3, 2], "under de the English label ranks nothing: T3, then T2"
    every = await found(catalogue, plan("desert", types=[TERM]))
    assert numbers(every) == [2, 3], "with no language both rank first, by label"


async def marked_rows_alone_order_by_iri(
    catalogue: Catalogue, store: Store, dataset: str, registry: URIRef
) -> None:  # TC-1.2-15
    await seed(store, dataset, registry, root(2), BOOK, (DESCRIPTION, Literal("a desert")))
    await seed(store, dataset, registry, root(1), BOOK, (DESCRIPTION, Literal("the desert")))
    marked = lookup_rows((BOOK, DESCRIPTION, LookupKind.MARKED))
    hits = await found(catalogue, plan("desert", rows=marked))
    assert numbers(hits) == [1, 2], "no label slot: the matches come by IRI, and the query parses"


CASES: tuple[SearchCase, ...] = (
    every_word_is_required,
    words_may_sit_in_one_value,
    labels_holding_every_word_come_first,
    case_is_ignored,
    accented_case_is_ignored,
    a_word_is_no_pattern,
    a_language_narrows_the_values,
    a_language_takes_its_sub_tags,
    a_hidden_graph_is_left_out,
    a_type_out_of_scope_is_left_out,
    the_window_pages_and_says_more,
    no_rows_answers_nothing,
    a_word_is_only_text,
    a_label_in_another_language_does_not_rank_first,
    marked_rows_alone_order_by_iri,
)


async def run_search_case(case: SearchCase, store: Store) -> None:
    """Run one case in a fresh dataset with a ``SparqlCatalogue`` over it, then drop the dataset."""
    dataset = f"search-{uuid.uuid4().hex}"
    await store.create_dataset(dataset)
    try:
        await case(SparqlCatalogue(store, dataset, REGISTRY), store, dataset, REGISTRY)
    finally:
        await store.drop_dataset(dataset)
