"""A removal that something still refers to is refused on a real Fuseki (delete-refuses-referenced RISK-2).

IT-1: the guard holds against a concurrent removal of the referrer. IT-2: E1 and E7. IT-3: E8, E9 and
matrix row 14. ``A1`` is an author (the toy's refusing class), ``B1`` a book that names it with
``written_by``, ``S1`` a shelf, a reference collection that names its members with ``has_part``.
"""

import asyncio
import uuid
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack

import pytest
from rdflib import URIRef

from rdf_persistence import CallerAccess, VerifiedCaller, generated_models
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.discussion import dependent_records
from rdf_persistence.collaboration.services.referenced_removals import ReferencedRemovals
from rdf_persistence.collaboration.services.workflows import Workflows, load_workflow
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import Conflict, InUse, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.referrers import referenced_query
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain.generated.books import Author
from tests.toy import (
    ADA,
    BOB,
    MODULES,
    REVIEW_WORKFLOW,
    ROLES,
    TENANT,
    TOY_SCHEMA,
    WRITTEN_BY,
    author_iri,
    book_iri,
    caller,
    dune,
    held,
    role,
    shelf,
    shelf_iri,
    toy_mapper,
)

pytestmark = pytest.mark.spec(
    "rp-reverse-references", "A class may refuse deletion while referenced"
)

ROUNDS = 20
A1 = author_iri(1)
A2 = author_iri(2)
B1 = book_iri(1)
S1 = shelf_iri(1)
REVIEW = load_workflow(REVIEW_WORKFLOW)


@pytest.fixture
async def database(store) -> AsyncIterator[str]:
    """A fresh dataset for the test, dropped after it."""
    name = f"t-{uuid.uuid4().hex}"
    await store.create_dataset(name)
    yield name
    await store.drop_dataset(name)


@pytest.fixture(scope="module")
def rules(tmp_path_factory: pytest.TempPathFactory) -> AccessRules:
    """The toy roles and an ``annotator`` that reads and annotates, with no assignment.

    The toy's own ``reviewer`` is bound to an assignee and only annotates.
    """
    path = tmp_path_factory.mktemp("roles") / "roles.yaml"
    path.write_text(
        ROLES.read_text() + "- {role: annotator, level: tenant, actions: [read, annotate]}\n"
    )
    return AccessRules(load_role_definitions(path))


def opened(store, database: str, rules: AccessRules, who: str = ADA):
    """A session the way the kit opens one, with the refusal of removals the schema asks for."""
    view = load_schema(TOY_SCHEMA)
    listings = Listings(view)
    guards = WriteGuards(
        toy_mapper(), generated_models(*MODULES), listings, Workflows([REVIEW], view, rules)
    )
    return open_session(
        store,
        database=database,
        tenant_iri=TENANT,
        principal=Principal(id=who),
        listings=listings,
        guards=guards,
        dependent_records=dependent_records(view),
        removals=ReferencedRemovals(view, LimitSettings()),
    )


@pytest.fixture
async def session(store, database, rules) -> AsyncIterator[Session]:
    async with opened(store, database, rules) as ada:
        yield ada


def collaboration(
    session: Session, rules: AccessRules, who: VerifiedCaller, access: CallerAccess
) -> Collaboration:
    view = load_schema(TOY_SCHEMA)
    return Collaboration(
        session,
        view=view,
        policy=AccessPolicy.from_rules(rules),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(view),
        workflows=Workflows([REVIEW], view, rules),
        caller=who,
        access=access,
    )


@pytest.fixture
def as_ada(session, rules) -> Collaboration:
    return collaboration(session, rules, caller(principal=ADA), held(role("librarian")))


async def put(session: Session, model) -> str:
    return await session.add_graph(model.id, toy_mapper().to_triples(model))


async def put_author(session: Session, iri: str = A1) -> str:
    return await put(session, Author(id=iri, label="Herbert"))


async def put_book(session: Session, iri: str = B1, **slots: str) -> str:
    return await put(session, dune(iri, chapters=1, **slots))


async def version_of(session: Session, iri: str) -> str:
    return (await session.get_graph(iri))[2]


async def stored(session: Session, iri: str) -> bool:
    return bool(await session.heads([iri]))


@pytest.mark.spec(
    "rp-reverse-references", "A class may refuse deletion while referenced", confidence="medium"
)
async def test_it1_a_referrer_removed_at_the_same_time_never_leaves_a_dangling_reference(
    store, database, rules, session
):
    counts: Counter[str] = Counter()
    for n in range(ROUNDS):
        author, book = author_iri(1000 + n), book_iri(1000 + n)
        await put_author(session, author)
        await put_book(session, book, written_by=author)
        before = set((await session.get_graph(author))[0])
        versions = [await version_of(session, author), await version_of(session, book)]
        async with (
            opened(store, database, rules, "https://example.org/people/ben") as theirs,
            opened(store, database, rules) as mine,
        ):
            outcomes = await asyncio.gather(
                mine.remove(author, versions[0]),
                theirs.remove(book, versions[1]),
                return_exceptions=True,
            )

        removal, _ = outcomes
        counts[outcome_of(removal, book)] += 1
        summary = f"round {n}, outcomes so far {dict(counts)}: author removal {removal!r}"
        # the author is wholly there (every triple, its registry entry) or wholly gone
        if await stored(session, author):
            assert set((await session.get_graph(author))[0]) == before, f"{summary}: partial"
        else:
            with pytest.raises(NotFound):
                await session.get_graph(author)
        if removal is None:  # a removed author with the book still there is a dangling reference
            assert not await stored(session, author), f"{summary}: reported removed, still there"
            assert not await stored(session, book), f"{summary}: dangling reference"
        else:
            assert await stored(session, author), f"{summary}: refused yet gone"
    print(f"IT-1 outcomes over {ROUNDS} rounds: {dict(counts)}")


@pytest.mark.spec(
    "rp-reverse-references", "A class may refuse deletion while referenced", confidence="medium"
)
async def test_it1b_concurrent_removals_of_a_referenced_author_are_all_refused(
    store, database, rules, session
):
    """Nothing removes the book, so only the guard can refuse: every attempt is ``InUse``."""
    await put_author(session)
    await put_book(session, written_by=A1)
    before = set((await session.get_graph(A1))[0])
    version = await version_of(session, A1)
    async with AsyncExitStack() as stack:
        sessions = [
            await stack.enter_async_context(opened(store, database, rules)) for _ in range(ROUNDS)
        ]
        outcomes = await asyncio.gather(
            *(each.remove(A1, version) for each in sessions), return_exceptions=True
        )
    assert all(isinstance(o, InUse) for o in outcomes), f"all refused as in use: {outcomes!r}"
    assert await stored(session, A1), "the author stays"
    assert set((await session.get_graph(A1))[0]) == before, "the author is whole"


def outcome_of(removal: BaseException | None, book: str) -> str:
    """Name the outcome of the author's removal: ``removed``, ``in_use`` (naming only the book) or ``lost``."""
    if removal is None:
        return "removed"
    if isinstance(removal, InUse):
        assert {r for r, _, _ in removal.referrers} <= {book}, f"names only the book: {removal!r}"
        return "in_use"
    assert type(removal) is Conflict, f"a lost race is a plain Conflict: {removal!r}"
    return "lost"


@pytest.mark.spec(
    "rp-reverse-references",
    "A class may refuse deletion while referenced",
    "a referenced aggregate",
)
async def test_e1_a_removal_of_a_referenced_author_is_refused_naming_the_book(session):
    await put_author(session)
    await put_book(session, written_by=A1)
    with pytest.raises(InUse) as refused:
        await session.remove(A1, await version_of(session, A1))
    assert refused.value.iris == (A1,), "names the refused root"
    assert refused.value.referrers == ((B1, "Book", "written_by"),), "names the book and its slot"
    assert (refused.value.more_count, refused.value.hidden_count) == (0, 0)
    assert await stored(session, A1), "the author stays"


@pytest.mark.spec(
    "rp-reverse-references",
    "A class may refuse deletion while referenced",
    "a cascade whose only referrers go with it",
)
async def test_e7_a_cascade_deletes_a_collection_of_authors_and_its_members(session, as_ada):
    await put_author(session, A1)
    await put(session, shelf(S1).model_copy(update={"member_class": "Author", "has_part": [A1]}))
    await as_ada.delete_cascade(S1, await version_of(session, S1))
    assert not await stored(session, S1), "the shelf is gone"
    assert not await stored(session, A1), "its own link does not keep the author"


async def test_e8_a_collection_that_names_the_author_refuses_its_plain_removal(session):
    await put_author(session)
    await put(session, shelf(S1).model_copy(update={"member_class": "Author", "has_part": [A1]}))
    with pytest.raises(InUse) as refused:
        await session.remove(A1, await version_of(session, A1))
    assert [(r, c) for r, c, _ in refused.value.referrers] == [(S1, "Shelf")], "the shelf is named"
    assert await stored(session, A1), "the author stays"


async def test_e9_a_comment_on_the_author_goes_with_it(session, rules):
    await put_author(session)
    reviewer = collaboration(
        session,
        rules,
        caller(principal=BOB),
        held(role("reader", who=BOB), role("annotator", who=BOB)),
    )
    comment = await reviewer.comment(A1, "a note on the author")
    await session.remove(A1, await version_of(session, A1))
    assert not await stored(session, A1), "the author is removed"
    assert not await stored(session, comment), "the comment went with it"
    assert not await session.graphs_with(v.HAS_TARGET, URIRef(A1)), "nothing targets it"


async def test_matrix_14_a_part_referring_to_its_own_root_is_no_referrer(session):
    part = URIRef(f"{A1}/parts/1")
    triples = toy_mapper().to_triples(Author(id=A1, label="Herbert"))
    version = await session.add_graph(A1, [*triples, (part, WRITTEN_BY, URIRef(A1))])
    await session.remove(A1, version)
    assert not await stored(session, A1), "its own part does not refuse the removal"


async def test_three_referenced_authors_are_refused_together_with_the_first_ones_referrer(
    session,
):
    """listing-query-cost D-6, INV-4: the two-read diagnosis on Fuseki."""
    authors = [author_iri(n) for n in (3, 1, 2)]
    for n, author in zip((3, 1, 2), authors, strict=True):
        await put_author(session, author)
        await put_book(session, book_iri(n), written_by=author)
    versions = {author: await version_of(session, author) for author in authors}
    with pytest.raises(InUse) as refused:
        async with session.transaction() as t:
            for author, version in versions.items():
                await t.remove(author, version)
    assert refused.value.iris == (A1, A2, author_iri(3)), "every referred root, in IRI order"
    assert refused.value.referrers == ((B1, "Book", "written_by"),), "the first root's referrers"
    assert (refused.value.more_count, refused.value.hidden_count) == (0, 0), "counts"
    assert all([await stored(session, author) for author in authors]), "nothing was removed"


async def test_the_referenced_read_agrees_with_the_per_root_read(store, database, session, rules):
    """D-6 on Fuseki: A1 is referred to only by a dependent record (its comment), A2 only by a book
    the same removal takes, A3 by a book that stays."""
    a3 = author_iri(3)
    for author in (A1, A2, a3):
        await put_author(session, author)
    await put_book(session, B1, written_by=A2)
    await put_book(session, book_iri(2), written_by=a3)
    reviewer = collaboration(
        session,
        rules,
        caller(principal=BOB),
        held(role("reader", who=BOB), role("annotator", who=BOB)),
    )
    await reviewer.comment(A1, "a note on the author")
    roots, removed = [A1, A2, a3], frozenset({A1, A2, a3, B1})
    records = dependent_records(load_schema(TOY_SCHEMA))

    async def referenced(pairs) -> set[str]:
        query = referenced_query(roots, removed, DEFAULT_IRIS.registry(TENANT), pairs)
        return {str(row.target) for row in await store.query(database, query)}

    per_root = {
        root
        for root in roots
        if any(row.referrer not in removed for row in await session.referrer_rows(root))
    }
    assert per_root == {a3}, "the per-root read: only the book that stays"
    assert await referenced(records) == per_root, "the one query answers the same"
    assert await referenced(()) == {A1, a3}, "the comment does link A1: the pairs drop it"


@pytest.mark.spec(
    "rp-reverse-references", "A class may refuse deletion while referenced", confidence="medium"
)
async def test_another_author_stays_when_one_is_refused(session):
    """The refusal is of the referenced root only: an unreferenced author is removed."""
    await put_author(session, A1)
    await put_author(session, A2)
    await put_book(session, written_by=A1)
    await session.remove(A2, await version_of(session, A2))
    assert not await stored(session, A2), "the author nothing refers to is removed"
    assert await stored(session, A1), "the referenced author stays"
