"""A comment joins the caller's commit (rp-discussion, D-14, #762): ``comment(..., transaction=)``.

The toy library has the roles ``librarian`` (who may modify, so create) and ``reader``; this file
adds ``reviewer`` (read and annotate). Ada is a librarian and a reviewer, bob a reviewer only.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
import yaml
from rdflib import RDF, URIRef

from rdf_persistence import generated_models
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.domain.generated.rp_discussion import Anchor, PostComment
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.discussion import dependent_records
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import Conflict, Forbidden, InvalidBody, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    ADA,
    BOB,
    MODULES,
    ROLES,
    TENANT,
    TOY_SCHEMA,
    book_iri,
    caller,
    dune,
    held,
    role,
    toy_mapper,
)
from tests.unit.activity_helpers import stored_graph

pytestmark = pytest.mark.spec(
    "rp-discussion", "A comment may be committed with the aggregate it comments on"
)

B1, B9 = book_iri(1), book_iri(9)
VIEW = load_schema(TOY_SCHEMA)
PROVENANCE = URIRef(DEFAULT_IRIS.provenance(TENANT))
POST = "urn:uuid:5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c0aa"


@pytest.fixture(scope="module")
def rules(tmp_path_factory: pytest.TempPathFactory) -> AccessRules:
    path = tmp_path_factory.mktemp("roles") / "roles.yaml"
    toy_roles = yaml.safe_load(ROLES.read_text())["roles"]
    others = yaml.safe_dump({"roles": [r for r in toy_roles if r["role"] != "reviewer"]})
    path.write_text(
        others + "- {role: reviewer, level: tenant, actions: [read, annotate]}\n"
    )  # the toy's assignee-bound reviewer is swapped for one that holds for everyone
    return AccessRules(load_role_definitions(path))


@pytest.fixture
async def store() -> FakeStore:
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    return fake


def guards() -> WriteGuards:
    return WriteGuards(toy_mapper(), generated_models(*MODULES), Listings(VIEW))


@pytest.fixture
async def session(store: FakeStore) -> AsyncIterator[Session]:
    """An unguarded session (system reach), as the kit's own; it also seeds the stored book."""
    async with fake_session(
        store,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        listings=Listings(VIEW),
        guards=guards(),
        dependent_records=dependent_records(VIEW),
    ) as opened:
        yield opened


def collaboration(rules: AccessRules, session: Session, who: str, *roles: str) -> Collaboration:
    return Collaboration(
        session,
        view=VIEW,
        policy=AccessPolicy.from_rules(rules),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(VIEW),
        caller=caller(principal=who),
        access=held(*(role(r, who=who) for r in roles)),
    )


@pytest.fixture
def ada(rules, session) -> Collaboration:
    return collaboration(rules, session, ADA, "librarian", "reviewer")


@asynccontextmanager
async def guarded(rules: AccessRules, store: FakeStore, who: str, *roles: str):
    """A caller whose session carries the access guard: the commit is judged for ``roles``."""
    access = held(*(role(r, who=who) for r in roles))
    policy = AccessPolicy.from_rules(rules)
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=who),
        listings=Listings(VIEW),
        guards=guards(),
        dependent_records=dependent_records(VIEW),
        guard=CallerGuard(policy, caller(principal=who), access),
    ) as opened:
        yield opened, collaboration(rules, opened, who, *roles)


async def seed(session: Session, iri: str) -> None:
    await session.add_graph(iri, toy_mapper().to_triples(dune(iri, chapters=1)))


async def stored(session: Session, iri: str) -> bool:
    try:
        await session.get_graph(iri)
    except NotFound:
        return False
    return True


async def comments_on(session: Session, iri: str) -> list[str]:
    return sorted(await session.graphs_with(v.HAS_TARGET, URIRef(iri)))


async def add_book(transaction, iri: str, triples=None) -> None:
    await transaction.add_graph(iri, triples or toy_mapper().to_triples(dune(iri, chapters=1)))


async def test_a_new_book_and_its_comment_are_stored_together(session, ada):  # TC-1.7-1
    async with session.transaction() as transaction:
        await add_book(transaction, B9)
        posted = await ada.comment(B9, "x", transaction=transaction)
        assert await comments_on(session, B9) == [], "nothing is written before the block ends"
    assert await stored(session, B9), "the book is stored"
    assert [c.id for c in await ada.thread(B9)] == [posted], (
        "the thread of the book holds the comment"
    )


async def test_a_block_that_raises_after_the_comment_stores_neither(session, ada):  # TC-1.7-2
    with pytest.raises(RuntimeError, match="boom"):
        async with session.transaction() as transaction:
            await add_book(transaction, B9)
            await ada.comment(B9, "x", transaction=transaction)
            raise RuntimeError("boom")
    assert not await stored(session, B9), "the book is not stored"
    assert await comments_on(session, B9) == [], "no comment is stored"


async def test_a_comment_on_a_stored_book_is_stored_under_the_transactions_command(
    store, session, ada
):  # TC-1.7-3
    await seed(session, B1)
    post = PostComment(id=POST, used_resource=B1)
    async with session.transaction(served=toy_mapper().served(post)) as transaction:
        posted = await ada.comment(B1, "x", transaction=transaction)
        assert await comments_on(session, B1) == [], "nothing is written before the block ends"
    assert await comments_on(session, B1) == [posted], "the comment is stored with the commit"
    graph = await stored_graph(store, PROVENANCE)
    assert list(graph.subjects(RDF.type, v.POST_COMMENT)) == [URIRef(POST)], (
        "the one post is the transaction's served command, not a new one"
    )
    [generation] = graph.objects(URIRef(POST), v.HAS_GENERATION)
    assert list(graph.objects(generation, v.ENTITY)) == [URIRef(posted)], (
        "the transaction's own command generated the comment"
    )


async def test_a_book_neither_stored_nor_collected_is_not_found(session, ada):  # TC-1.7-4
    async with session.transaction() as transaction:
        with pytest.raises(NotFound):
            await ada.comment(B9, "x", transaction=transaction)
        assert transaction.collected_triples(B9) is None, "nothing was collected for it"
    assert await comments_on(session, B9) == [], "nothing was stored"


async def test_a_book_the_same_transaction_removes_is_not_found(session, ada):  # TC-1.7-4b
    await seed(session, B1)
    async with session.transaction() as transaction:
        await transaction.remove(B1, (await session.get_graph(B1))[2])
        with pytest.raises(NotFound, match="removed in this transaction"):
            await ada.comment(B1, "x", transaction=transaction)
    assert not await stored(session, B1), "the removal went through"
    assert await comments_on(session, B1) == [], "no comment was collected beside it"


async def test_a_book_another_session_removes_meanwhile_is_a_conflict(  # TC-1.7-11 (D-16 F-2)
    store, session, ada
):
    await seed(session, B1)
    with pytest.raises(Conflict):
        async with session.transaction() as transaction:
            await ada.comment(B1, "x", transaction=transaction)
            other = fake_session(store, tenant_iri=TENANT, principal=Principal(id=BOB))
            async with other as opened, opened.transaction() as removal:
                await removal.remove(B1, (await opened.get_graph(B1))[2])
    assert not await stored(session, B1), "the other session's removal stands"
    assert await comments_on(session, B1) == [], "no comment was stored beside it"


async def test_a_book_the_same_transaction_replaces_takes_the_comment(  # TC-1.7-12 (D-16 F-2)
    session, ada
):
    await seed(session, B1)
    version = (await session.get_graph(B1))[2]
    async with session.transaction() as transaction:
        await transaction.replace_graph(B1, toy_mapper().to_triples(dune(B1, chapters=2)), version)
        posted = await ada.comment(B1, "x", transaction=transaction)
    assert await comments_on(session, B1) == [posted], "the comment is stored with the replacement"


async def test_an_anchor_whose_source_is_not_in_the_collected_triples_is_refused(  # TC-1.7-13
    session, ada
):
    async with session.transaction() as transaction:
        await add_book(transaction, B9)
        anchor = Anchor(has_source=B9 + "/nope")
        with pytest.raises(InvalidBody, match="is not"):
            await ada.comment(B9, "x", anchor=anchor, transaction=transaction)
    assert await comments_on(session, B9) == [], "nothing was stored"


@pytest.mark.parametrize(
    ("how", "message"),
    [
        ("other-session", "of another session"),
        ("command", "served by the transaction's command"),
        ("ended", "has ended"),
    ],
)
async def test_a_transaction_that_does_not_fit_is_a_programming_error(
    rules, store, session, ada, how, message
):  # TC-1.7-5
    await seed(session, B1)
    command = PostComment(id=POST, used_resource=B1) if how == "command" else None
    async with fake_session(store, tenant_iri=TENANT, principal=Principal(id=BOB)) as other:
        owner = other if how == "other-session" else session
        async with owner.transaction() as transaction:
            pass
        if how != "ended":
            async with owner.transaction() as transaction:
                with pytest.raises(ValueError, match=message):
                    await ada.comment(B1, "x", command=command, transaction=transaction)
            return
    with pytest.raises(ValueError, match=message):
        await ada.comment(B1, "x", transaction=transaction)
    assert await comments_on(session, B1) == [], "nothing was stored"


@pytest.mark.parametrize("fails", [False, True], ids=["stored", "also-raises"])
async def test_a_unit_of_work_commits_its_book_and_the_comment_its_step_posts(
    session, ada, fails
):  # TC-1.7-9
    work = UnitOfWork(session, toy_mapper())
    work.add(dune(B9, chapters=1))

    async def also(transaction) -> None:
        await ada.comment(B9, "x", transaction=transaction)
        if fails:
            raise RuntimeError("the step failed")

    if fails:
        with pytest.raises(RuntimeError, match="the step failed"):
            await work.commit(also=also)
    else:
        await work.commit(also=also)
    assert (await stored(session, B9), len(await comments_on(session, B9))) == (
        (not fails),
        int(not fails),
    ), "the book and its comment are stored together, or neither is"


async def test_a_caller_who_may_annotate_but_not_create_is_refused_at_the_commit(
    rules, store, session
):  # TC-1.7-6
    await seed(session, B1)
    async with guarded(rules, store, BOB, "reviewer") as (own, bob):
        with pytest.raises(Forbidden):
            async with own.transaction() as transaction:
                await bob.comment(B1, "x", transaction=transaction)
    assert await comments_on(session, B1) == [], "the refusal left no comment stored"


async def test_a_caller_who_may_annotate_and_create_stores_a_book_and_its_comment(
    rules, store, session
):  # TC-1.7-7
    async with guarded(rules, store, ADA, "librarian", "reviewer") as (own, ada):
        async with own.transaction() as transaction:
            await add_book(transaction, B9)
            posted = await ada.comment(B9, "x", transaction=transaction)
        assert [c.id for c in await ada.thread(B9)] == [posted], "both are stored"


async def test_an_anchor_on_a_part_of_a_book_collected_in_the_transaction_is_read_from_it(
    session, ada
):  # TC-1.7-8
    triples = list(toy_mapper().to_triples(dune(B9, chapters=1)))  # one set: part IRIs are minted
    part = next(str(s) for s, _, _ in triples if isinstance(s, URIRef) and str(s) != B9)
    async with session.transaction() as transaction:
        await add_book(transaction, B9, triples)
        await ada.comment(B9, "x", anchor=Anchor(has_source=part), transaction=transaction)
    [seen] = await ada.thread(B9)
    assert seen.anchor is not None, "the anchor is stored"
    assert seen.anchor.has_source == part, "on the part of the book"
