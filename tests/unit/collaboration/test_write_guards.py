"""WriteGuards: the collection rule on the write path (PD-6, TC-15 to TC-20, TC-22)."""

import inspect
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

import pytest
from linkml_runtime.linkml_model import SchemaDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, URIRef

from rdf_persistence import (
    AccessRules,
    Conflict,
    DatabaseGone,
    Forbidden,
    InvalidBody,
    InvalidIri,
    NotFound,
    Principal,
    Refused,
    RuleRefusal,
    StoreUnavailable,
    generated_models,
    load_role_definitions,
)
from rdf_persistence.collaboration.services.aggregate_validators import DeleteValidators
from rdf_persistence.collaboration.services.rule_types import AggregateReader, DeleteValidator
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    MembershipRule,
    SlotEquality,
)
from rdf_persistence.reference_collections.services.collection_shape import member_class_iris
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from rdf_persistence.workflow.services.workflow_states import state_iri
from rdf_persistence.workflow.services.workflows import Workflows, load_workflow
from tests.fixtures.library.domain.generated.books import Book, Magazine
from tests.toy import (
    ADA,
    MODULES,
    REVIEW_WORKFLOW,
    ROLES,
    TENANT,
    TOY_SCHEMA,
    book_iri,
    dune,
    shelf,
    shelf_iri,
    toy_mapper,
)
from tests.unit.collaboration.collaboration_data import (
    copy_schema,
    edit,
    guards,
    nesting,
    save,
    version_of,
)

pytestmark = pytest.mark.spec("rp-service-api", "A consumer refuses the delete of a root")

ELSEWHERE = "https://elsewhere.org/b"
REVIEW = load_workflow(REVIEW_WORKFLOW)
DRAFT, IN_REVIEW, ACCEPTED = (state_iri(REVIEW, s) for s in ("draft", "in_review", "accepted"))


def rule(slot: str, value: str) -> MembershipRule:
    return MembershipRule(rule_equalities=[SlotEquality(equals_slot=slot, equals_value=value)])


def a_shelf(n: int = 1, **slots):
    return shelf(shelf_iri(n)).model_copy(update=slots)


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a shelf of books",
)
async def test_a_collection_of_stored_books_is_saved_and_its_members_are_untouched():  # TC-15
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, dune(book_iri(1)), dune(book_iri(2)))
        before = [await version_of(session, book_iri(n)) for n in (1, 2)]
        await save(session, a_shelf(has_part=[book_iri(1), book_iri(2)]))
        assert await version_of(session, shelf_iri(1)), "the shelf is stored"
        assert before == [await version_of(session, book_iri(n)) for n in (1, 2)], "books untouched"


BAD_BODY = [
    pytest.param({"has_part": [shelf_iri(2)]}, shelf_iri(2), id="TC-16-another-class"),
    pytest.param({"has_part": [book_iri(99)]}, book_iri(99), id="TC-17-never-stored"),
    pytest.param({"member_class": "Chapter"}, "Chapter", id="TC-19-not-a-served-root"),
    pytest.param({"member_class": "Comment"}, "Comment", id="D-7-a-comment-is-no-member-class"),
    pytest.param({"membership_rule": rule("colour", "red")}, "colour", id="TC-20-unknown-slot"),
    pytest.param({"membership_rule": rule("genre", "haiku")}, "haiku", id="TC-20-bad-value"),
    pytest.param(
        {"membership_rule": rule("written_by.label", "Frank Herbert")},
        "not a path",
        id="D-13-a-path-is-no-rule-slot",
    ),
]


@pytest.mark.spec(
    "rp-reference-collections", "A reference collection holds typed references it does not own"
)
@pytest.mark.spec(
    "rp-reference-collections",
    "A membership rule names slots of the member class only",
    "a rule through a reference",
)
@pytest.mark.parametrize(("slots", "named"), BAD_BODY)
async def test_a_collection_that_breaks_a_rule_is_refused_naming_it_and_not_stored(slots, named):
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, a_shelf(2))  # a shelf, not a book
        with pytest.raises(InvalidBody, match=named):
            await save(session, a_shelf(**slots))
        with pytest.raises(NotFound):
            await session.get_graph(shelf_iri(1))


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a member of the wrong class",
)
async def test_every_member_that_is_not_of_the_class_is_named():
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, dune(book_iri(1)), a_shelf(2))
        with pytest.raises(InvalidBody) as refused:
            await save(session, a_shelf(has_part=[book_iri(1), shelf_iri(2), book_iri(99)]))
        assert shelf_iri(2) in str(refused.value), "the shelf is not a book"
        assert book_iri(99) in str(refused.value), "b99 was never stored"
        assert book_iri(1) not in str(refused.value), "b1 is a member of the class"


@pytest.mark.spec(
    "rp-reference-collections", "A reference collection holds typed references it does not own"
)
async def test_a_member_the_tenant_does_not_mint_is_an_invalid_iri():  # TC-18
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        with pytest.raises(InvalidIri, match=ELSEWHERE):
            await save(session, a_shelf(has_part=[ELSEWHERE]))
        with pytest.raises(NotFound):
            await session.get_graph(shelf_iri(1))


async def _saved_shelf_holds_both_books(*writes) -> None:
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, *writes)
        held = (await session.root_values(shelf_iri(1), [v.HAS_PART]))[v.HAS_PART]
        assert {str(m) for m in held} == {book_iri(1), book_iri(2)}, "both members are read back"


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a collection written after the books it names in one commit",
)
async def test_a_collection_written_after_the_books_it_names_is_saved():  # #1034
    both = [book_iri(1), book_iri(2)]
    await _saved_shelf_holds_both_books(dune(both[0]), dune(both[1]), a_shelf(has_part=both))


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a collection written before the books it names in one commit",
)
async def test_a_collection_written_before_the_books_it_names_is_saved():  # #1034
    both = [book_iri(1), book_iri(2)]
    await _saved_shelf_holds_both_books(a_shelf(has_part=both), dune(both[0]), dune(both[1]))


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a member of the wrong class written by the same commit",
)
@pytest.mark.parametrize("shelf_first", [False, True], ids=["after", "before"])
async def test_a_member_of_the_wrong_class_the_same_commit_writes_is_refused(shelf_first):
    writes = [a_shelf(2), a_shelf(has_part=[shelf_iri(2)])]
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        with pytest.raises(InvalidBody, match=shelf_iri(2)):
            await save(session, *(writes[::-1] if shelf_first else writes))
        for iri in (shelf_iri(1), shelf_iri(2)):
            with pytest.raises(NotFound):
                await session.get_graph(iri)


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a collection written after the books it names in one commit",
)
@pytest.mark.parametrize("removal_first", [True, False], ids=["removed-before", "removed-after"])
async def test_a_member_the_same_commit_removes_does_not_count(removal_first):
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, dune(book_iri(1)))
        version = await version_of(session, book_iri(1))
        triples = toy_mapper().to_triples(a_shelf(has_part=[book_iri(1)]))
        with pytest.raises(InvalidBody, match=book_iri(1)):
            async with session.transaction() as t:
                if removal_first:
                    await t.remove(book_iri(1), version)
                await t.add_graph(shelf_iri(1), triples)
                if not removal_first:
                    await t.remove(book_iri(1), version)
        assert await version_of(session, book_iri(1)) == version, "the book is stored still"
        with pytest.raises(NotFound):
            await session.get_graph(shelf_iri(1))


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a member of the wrong class written by the same commit",
)
async def test_a_member_the_same_commit_replaces_with_another_class_is_refused():
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, dune(book_iri(1)))
        version = await version_of(session, book_iri(1))
        shelf_triples = toy_mapper().to_triples(a_shelf(has_part=[book_iri(1)]))
        magazine = toy_mapper().to_triples(Magazine(id=book_iri(1), label="Weekly"))
        with pytest.raises(InvalidBody, match=book_iri(1)):
            async with session.transaction() as t:
                await t.add_graph(shelf_iri(1), shelf_triples)
                await t.replace_graph(book_iri(1), magazine, version)
        assert await version_of(session, book_iri(1)) == version, "the book is stored still"
        with pytest.raises(NotFound):
            await session.get_graph(shelf_iri(1))


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a member of the wrong class written by the same commit",
)
@pytest.mark.parametrize(
    ("child", "refused"),
    [
        ({"member_class": "Author"}, True),
        ({"member_class": "Book"}, False),
        ({"member_class": "Book", "nests": True}, False),
    ],
    ids=["another member class", "the same member class", "the same, nesting"],
)
async def test_a_nested_collection_the_same_commit_writes_needs_the_member_class_of_its_holder(
    child, refused
):
    holder, nested = (
        nesting(shelf_iri(1), shelf_iri(2)),
        shelf(shelf_iri(2)).model_copy(update=child),
    )
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        if refused:
            with pytest.raises(InvalidBody, match=shelf_iri(2)):
                await save(session, holder, nested)
            with pytest.raises(NotFound):
                await session.get_graph(shelf_iri(1))
        else:
            await save(session, holder, nested)
            assert await version_of(session, shelf_iri(1)), "the holder is stored"


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a member of the wrong class written by the same commit",
)
async def test_a_nesting_collection_naming_a_member_of_the_wrong_class_written_later_is_refused():
    holder = nesting(shelf_iri(1), book_iri(5))
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        with pytest.raises(InvalidBody, match=book_iri(5)):
            await save(session, holder, Magazine(id=book_iri(5), label="Weekly"))
        with pytest.raises(NotFound):
            await session.get_graph(shelf_iri(1))


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a member of the wrong class written by the same commit",
)
@pytest.mark.parametrize("nests", [False, True], ids=["plain", "nesting"])
async def test_a_collection_that_names_itself_is_refused(nests):
    own = shelf(shelf_iri(1), nests=nests).model_copy(update={"has_part": [shelf_iri(1)]})
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        with pytest.raises(InvalidBody, match=shelf_iri(1)):
            await save(session, own)
        with pytest.raises(NotFound):
            await session.get_graph(shelf_iri(1))


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    "a collection written before the books it names in one commit",
)
async def test_a_context_built_by_hand_refuses_a_member_no_one_has_written_at_once():
    triples = list(toy_mapper().to_triples(a_shelf(has_part=[book_iri(1)])))
    context = GuardContext(collected={}, rely_on=lambda iri, version: None)  # defer is None
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        with pytest.raises(InvalidBody, match=book_iri(1)):
            await guards().prepare(session, shelf_iri(1), triples, None, None, context=context)


@pytest.mark.spec(
    "rp-reference-collections", "Collections can contain collections", confidence="medium"
)
@pytest.mark.parametrize(
    "slots",
    [
        {"membership_rule": rule("genre", "poetry")},
        {"membership_rule": MembershipRule()},
        {"member_class": "Shelf", "has_part": [shelf_iri(2)]},
    ],
    ids=["rule", "empty-rule", "collection-of-collections"],
)
async def test_a_valid_rule_or_collection_of_collections_is_saved(slots):
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, a_shelf(2))
        await save(session, a_shelf(**slots))
        assert await version_of(session, shelf_iri(1)), "the shelf is stored"


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    confidence="medium",
)
async def test_a_session_without_guards_checks_nothing():  # TC-22
    async with fake_session(tenant_iri=TENANT) as session:
        await save(session, a_shelf(2))
        await save(session, a_shelf(has_part=[shelf_iri(2)]))
        assert await version_of(session, shelf_iri(1)), "the shelf of shelves is stored"


@pytest.mark.spec(
    "rp-reference-collections", "A reference collection holds typed references it does not own"
)
async def test_a_replace_of_a_collection_is_guarded_like_an_add():
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, dune(book_iri(1)), a_shelf(2))
        await save(session, a_shelf(has_part=[book_iri(1)]))
        kept = await version_of(session, shelf_iri(1))
        work = UnitOfWork(session, toy_mapper())
        stored = await work.get(type(a_shelf()), shelf_iri(1))
        work.add(stored.model_copy(update={"has_part": [shelf_iri(2)]}))
        with pytest.raises(InvalidBody, match=shelf_iri(2)):
            await work.commit()
        assert await version_of(session, shelf_iri(1)) == kept, "the shelf is as it was"


@pytest.mark.spec("rp-reference-collections", confidence="medium")
async def test_a_book_through_a_guarded_session_costs_no_extra_query():
    queries = []
    for guarded in (None, guards()):
        store = FakeStore()
        async with fake_session(store, tenant_iri=TENANT, guards=guarded) as session:
            await save(session, dune(book_iri(1)))
        queries.append(len(store.sent("query")))
    assert queries[0] == queries[1], "the same number of queries with and without guards"


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    confidence="medium",
)
async def test_the_guard_leaves_a_non_collection_untouched():
    triples = list(toy_mapper().to_triples(dune(book_iri(1))))
    async with fake_session(tenant_iri=TENANT) as session:
        context = GuardContext(collected={}, rely_on=lambda iri, version: None)
        prepared = await guards().prepare(
            session, book_iri(1), triples, None, None, context=context
        )
        assert prepared == triples, "the triples of a book are written as they are"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A write guard's context checks what it is given",
    "a context built by hand refuses an absence guard",
)
async def test_a_member_class_change_through_a_context_built_by_hand_is_a_programming_error():  # T7
    async with fake_session(tenant_iri=TENANT, guards=guards()) as session:
        await save(session, a_shelf(1))
        stored = await UnitOfWork(session, toy_mapper()).get(type(a_shelf()), shelf_iri(1))
        triples = list(
            toy_mapper().to_triples(stored.model_copy(update={"member_class": "Author"}))
        )
        context = GuardContext(collected={}, rely_on=lambda iri, version: None)
        with pytest.raises(RuntimeError, match="built outside a transaction"):
            await guards().prepare(session, shelf_iri(1), triples, stored, None, context=context)


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    confidence="medium",
)
def test_the_classes_of_a_member_class_are_it_and_its_descendants():  # PD-27: no root subclass in the toy
    view = load_schema(TOY_SCHEMA)
    lib = "https://example.org/ns/library#"
    assert member_class_iris(view, "Author") == {f"{lib}Author"}, "a class with no subclass"
    assert f"{lib}LibraryAccess" in member_class_iris(view, "TenantAccess"), (
        "a subclass is accepted"
    )


# The workflow rule (PD-19): only a transition changes the state of an aggregate.


def a_book(status: str | None = None, **slots) -> Book:
    return dune(book_iri(1)).model_copy(update={"workflow_status": status, **slots})


async def status_of(session, iri: str = book_iri(1)) -> str | None:
    return (await UnitOfWork(session, toy_mapper()).get(Book, iri)).workflow_status


async def replace_as(session, book: Book, *, allowing: str | None = None) -> None:
    """Replace the stored book by ``book`` in one transaction; ``allowing`` is what only a transition does."""
    version = await version_of(session, str(book.id))
    async with session.transaction() as t:
        if allowing is not None:
            t._allow_state(str(book.id), allowing)
        await t.replace_graph(str(book.id), toy_mapper().to_triples(book), version)


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    "a new book starts in draft",
)
async def test_a_book_added_without_a_status_starts_in_the_initial_state():  # TC-76
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book())
        assert await status_of(session) == DRAFT, "the initial state is set"


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
async def test_a_book_added_in_the_initial_state_is_kept_there():
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book(DRAFT))
        assert await status_of(session) == DRAFT, "the initial state passes"


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
async def test_a_book_added_in_another_state_is_refused_and_not_stored():  # TC-77
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        with pytest.raises(Forbidden, match="only by a transition"):
            await save(session, a_book(ACCEPTED))
        with pytest.raises(NotFound):
            await session.get_graph(book_iri(1))


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    "a plain write cannot skip review",
)
async def test_a_replace_in_another_state_is_refused_and_the_book_stays():  # TC-78
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book())
        with pytest.raises(Forbidden, match="only by a transition"):
            await save_over(session, workflow_status=ACCEPTED)
        assert await status_of(session) == DRAFT, "the book stays in draft"


async def save_over(session, **slots) -> None:
    """Replace the stored book by itself with ``slots`` changed, through the unit of work."""
    work = UnitOfWork(session, toy_mapper())
    work.add((await work.get(Book, book_iri(1))).model_copy(update=slots))
    await work.commit()


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
async def test_a_replace_without_a_status_keeps_the_stored_one():  # TC-79
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book())
        await save_over(session, label="Dune II", workflow_status=None)
        assert await status_of(session) == DRAFT, "the stored state is kept"
        stored = await UnitOfWork(session, toy_mapper()).get(Book, book_iri(1))
        assert stored.label == "Dune II", "the rest of the write is applied"


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
async def test_a_replace_that_repeats_the_stored_state_passes():
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book())
        await save_over(session, label="Dune II")
        assert await status_of(session) == DRAFT, "the state is unchanged"


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    confidence="medium",
)
async def test_a_transaction_that_allows_the_state_may_set_it():  # TC-80
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book())
        await replace_as(session, a_book(ACCEPTED), allowing=ACCEPTED)
        assert await status_of(session) == ACCEPTED, "the allowed state is set"


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    confidence="medium",
)
async def test_a_transaction_allows_one_state_for_one_book_only():
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book())
        with pytest.raises(Forbidden):
            await replace_as(session, a_book(ACCEPTED), allowing=IN_REVIEW)
        assert await status_of(session) == DRAFT, "another state than the allowed one is refused"


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
async def test_a_transaction_without_the_allowance_refuses_a_state_change():  # TC-80a
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save(session, a_book())
        with pytest.raises(Forbidden):
            await replace_as(session, a_book(ACCEPTED))
        assert await status_of(session) == DRAFT, "the book stays in draft"


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    confidence="medium",
)
async def test_a_transaction_that_has_ended_takes_no_allowance():
    async with fake_session(tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        async with session.transaction() as t:
            pass
        with pytest.raises(RuntimeError, match="ended"):
            t._allow_state(book_iri(1), ACCEPTED)


PUBLIC_CALLS = [
    Session.transaction,
    Session.add_graph,
    Session.replace_graph,
    Transaction.add_graph,
    Transaction.replace_graph,
    UnitOfWork.commit,
    UnitOfWork.add,
]


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    confidence="medium",
)
@pytest.mark.parametrize("call", PUBLIC_CALLS, ids=lambda c: c.__qualname__)
def test_no_public_argument_allows_a_state(call):  # TC-80a
    names = set(inspect.signature(call).parameters)
    assert not {n for n in names if "state" in n or "allow" in n}, f"{names} lets a caller set one"


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
async def test_a_stored_book_with_no_state_stays_without_one_until_a_transition():  # PD-22
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT) as plain:
        await save(plain, a_book())  # stored before its class named the workflow
    async with fake_session(store, tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save_over(session, label="Dune II")
        assert await status_of(session) is None, "absent stays absent"
        with pytest.raises(Forbidden):
            await save_over(session, workflow_status=ACCEPTED)
        await replace_as(session, a_book(IN_REVIEW, label="Dune II"), allowing=IN_REVIEW)
        assert await status_of(session) == IN_REVIEW, "the first transition sets a state"


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    confidence="medium",
)
async def test_a_stored_state_the_workflow_no_longer_lists_stays_readable_and_writable():  # PD-22
    gone = state_iri(REVIEW, "archived")
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT) as plain:
        await save(plain, a_book(gone))
    async with fake_session(store, tenant_iri=TENANT, guards=guards(workflows=True)) as session:
        await save_over(session, label="Dune II")
        assert await status_of(session) == gone, "the stored state is read as stored"
        await save_over(session, label="Dune III", workflow_status=gone)
        assert await status_of(session) == gone, "and repeated, it passes"


async def queries_of(guarded: WriteGuards, *objects, then=None) -> int:
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT, guards=guarded) as session:
        await save(session, *objects)
        if then:
            await then(session)
    return len(store.sent("query"))


async def rename_shelf(session) -> None:
    work = UnitOfWork(session, toy_mapper())
    work.add((await work.get(type(a_shelf()), shelf_iri(1))).model_copy(update={"label": "New"}))
    await work.commit()


# TC-81. PD-31 item 1: the workflow of a replace is that of the stored root, so a replace of any
# class costs one read in a service with workflows. Before, a shelf cost none (the class of the
# written triples decided); an add cost none and a book's replace one, as now.
@pytest.mark.spec("rp-workflow", confidence="medium")
async def test_a_replace_of_any_class_costs_one_more_read_when_workflows_are_configured():
    plain = await queries_of(guards(), a_shelf(), then=rename_shelf)
    flowing = await queries_of(guards(workflows=True), a_shelf(), then=rename_shelf)
    assert flowing == plain + 1, "a shelf is read once more, for its stored types and state"


@pytest.mark.spec("rp-workflow", confidence="medium")
async def test_an_add_costs_no_extra_query_and_a_book_replace_one_small_select():
    assert await queries_of(guards(workflows=True), a_book()) == await queries_of(
        guards(), a_book()
    ), "an add reads nothing more"
    plain = await queries_of(guards(), a_book(), then=lambda s: save_over(s, label="x"))
    flowing = await queries_of(
        guards(workflows=True), a_book(), then=lambda s: save_over(s, label="x")
    )
    assert flowing == plain + 1, "a replace reads the stored types and state once"


@pytest.mark.spec("rp-workflow", confidence="medium")
async def test_a_service_with_no_workflow_loaded_costs_no_extra_query():
    rules = AccessRules(load_role_definitions(ROLES))
    nothing = Workflows([], SchemaView(SchemaDefinition(id="https://x.org/s", name="s")), rules)
    empty = WriteGuards(
        toy_mapper(), generated_models(*MODULES), Listings(load_schema(TOY_SCHEMA)), nothing
    )
    unguarded = await queries_of(guards(), a_shelf(), then=rename_shelf)
    assert await queries_of(empty, a_shelf(), then=rename_shelf) == unguarded, (
        "workflows that no class follows read nothing more than guards with none"
    )


# The class rule of the workflow guard (PD-32 item 1). S is the workflow of the stored root's
# types, N that of the written ones. One row per cell of the decision table: the stored types and
# states, the written types and states, the one state the transaction allows, and what comes of it.

LIB = "https://example.org/ns/library#"
BOOK, NOVEL_CLASS, SHELF = (
    URIRef("http://purl.org/ontology/bibo/Book"),
    URIRef(f"{LIB}Novel"),
    URIRef(f"{LIB}Shelf"),
)
ROOT = book_iri(1)
OWN = "https://example.org/own/state"  # an application's own value of adms:status
OTHER_DRAFT = "https://example.org/w/other/draft"
FORBIDDEN = "forbidden"
NOVEL = (
    "  Novel:\n    title: Novel\n    description: A novel.\n    is_a: Book\n"
    "    class_uri: lib:Novel\n    annotations:\n      rp_path: novels\n"
    "      workflow: other\n  Shelf:\n"
)


@pytest.fixture(scope="module")
def flows(tmp_path_factory: pytest.TempPathFactory) -> Workflows:
    """``Book`` follows ``review``; ``Novel`` (a subclass) names ``other``; ``Shelf`` follows none."""
    folder = copy_schema(tmp_path_factory.mktemp("schema"))
    edit(folder, "books.yaml", "  Shelf:\n", NOVEL)
    other = REVIEW.model_copy(
        update={"workflow_name": "other", "id": "https://example.org/w/other"}
    )
    rules = AccessRules(load_role_definitions(ROLES))
    return Workflows([REVIEW, other], load_schema(folder / "library.yaml"), rules)


def triples_of(types: tuple[URIRef, ...], states: tuple[str, ...]) -> list:
    root = URIRef(ROOT)
    return [(root, RDF.type, t) for t in types] + [
        (root, v.WORKFLOW_STATUS, URIRef(s)) for s in states
    ]


def states_of(triples: list) -> set[str]:
    return {str(o) for _, p, o in triples if p == v.WORKFLOW_STATUS}


def no_status(triples: list) -> list:
    return [t for t in triples if t[1] != v.WORKFLOW_STATUS]


# add: (written types, written states, the states written or FORBIDDEN)
ADD_ROWS = [
    pytest.param((), (), set(), id="no-class-no-state-as-it-is"),
    pytest.param((), (OWN,), {OWN}, id="no-class-own-state-is-the-applications"),
    pytest.param((SHELF,), (OWN,), {OWN}, id="shelf-own-state-is-the-applications"),
    pytest.param((BOOK,), (), {DRAFT}, id="book-no-state-gets-the-initial-one"),
    pytest.param((BOOK,), (DRAFT,), {DRAFT}, id="book-initial-state-kept"),
    pytest.param((BOOK,), (ACCEPTED,), FORBIDDEN, id="book-another-state"),
    pytest.param((BOOK, SHELF), (ACCEPTED,), FORBIDDEN, id="book-and-shelf-another-state"),
    pytest.param((BOOK, NOVEL_CLASS), (), FORBIDDEN, id="two-workflows"),
    pytest.param((NOVEL_CLASS,), (), {OTHER_DRAFT}, id="novel-follows-its-own-workflow"),
]


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
@pytest.mark.parametrize(("written", "states", "expected"), ADD_ROWS)
async def test_the_decision_table_of_an_add(flows, written, states, expected):
    triples = triples_of(written, states)
    async with fake_session(tenant_iri=TENANT) as session:
        if expected == FORBIDDEN:
            with pytest.raises(Forbidden):
                await flows.keep_state(session, ROOT, triples, None, None)
            return
        result = await flows.keep_state(session, ROOT, triples, None, None)
    assert states_of(result) == expected, "the states written"
    assert no_status(result) == no_status(triples), "nothing else is touched"


# replace: (stored types, stored states, written types, written states, allowed, states written)
REPLACE_ROWS = [
    pytest.param((SHELF,), (), (SHELF,), (), None, set(), id="S-none-N-none-as-it-is"),
    pytest.param((SHELF,), (OWN,), (SHELF,), (), None, set(), id="S-none-N-none-own-state-dropped"),
    pytest.param((SHELF,), (), (SHELF,), (OWN,), None, {OWN}, id="S-none-N-none-own-state"),
    pytest.param((), (), (), (OWN,), None, {OWN}, id="no-class-either-side-own-state"),
    pytest.param((BOOK,), (DRAFT,), (), (), None, FORBIDDEN, id="S-wf-class-dropped"),
    pytest.param((BOOK,), (DRAFT,), (SHELF,), (ACCEPTED,), None, FORBIDDEN, id="S-wf-N-none"),
    pytest.param((BOOK,), (DRAFT,), (NOVEL_CLASS,), (), None, FORBIDDEN, id="S-wf-N-another-wf"),
    pytest.param((BOOK,), (DRAFT,), (BOOK, NOVEL_CLASS), (), None, FORBIDDEN, id="N-two-wf"),
    pytest.param((BOOK, NOVEL_CLASS), (DRAFT,), (BOOK,), (), None, FORBIDDEN, id="S-two-wf"),
    pytest.param((BOOK,), (DRAFT,), (BOOK,), (), None, {DRAFT}, id="no-state-written-kept"),
    pytest.param((BOOK,), (DRAFT,), (BOOK,), (DRAFT,), None, {DRAFT}, id="stored-state-passes"),
    pytest.param((BOOK,), (DRAFT,), (BOOK,), (ACCEPTED,), None, FORBIDDEN, id="another-state"),
    pytest.param((BOOK,), (DRAFT,), (BOOK,), (ACCEPTED,), ACCEPTED, {ACCEPTED}, id="allowed"),
    pytest.param((BOOK,), (DRAFT,), (BOOK,), (ACCEPTED,), IN_REVIEW, FORBIDDEN, id="allowed-other"),
    pytest.param((BOOK,), (), (BOOK,), (), None, set(), id="none-stays-none"),
    pytest.param((BOOK,), (), (BOOK,), (ACCEPTED,), None, FORBIDDEN, id="none-stored-writes"),
    pytest.param((BOOK,), (), (BOOK,), (ACCEPTED,), ACCEPTED, {ACCEPTED}, id="first-transition"),
    pytest.param((SHELF,), (OWN,), (BOOK,), (), None, FORBIDDEN, id="S-none-holds-state-N-wf"),
    pytest.param((SHELF,), (), (BOOK,), (), None, set(), id="S-none-N-wf-no-state-yet"),
    pytest.param((SHELF,), (), (BOOK,), (DRAFT,), None, FORBIDDEN, id="S-none-N-wf-writes-state"),
    pytest.param((), (), (BOOK,), (), None, set(), id="no-class-stored-N-wf-no-state-yet"),
]


@pytest.mark.spec(
    "rp-workflow", "The toolkit owns the current state of an aggregate under a workflow"
)
@pytest.mark.parametrize(
    ("stored", "held", "written", "states", "allowed", "expected"), REPLACE_ROWS
)
async def test_the_decision_table_of_a_replace(
    flows, stored, held, written, states, allowed, expected
):
    triples = triples_of(written, states)
    async with fake_session(tenant_iri=TENANT) as session:
        await session.add_graph(ROOT, triples_of(stored, held))
        if expected == FORBIDDEN:
            with pytest.raises(Forbidden):
                await flows.keep_state(session, ROOT, triples, Tracked(), allowed)
            return
        result = await flows.keep_state(session, ROOT, triples, Tracked(), allowed)
    assert states_of(result) == expected, "the states written"
    assert no_status(result) == no_status(triples), "nothing else is touched"


# Delete rules: the guard's prepare_remove (aggregate-guards D-5 to D-8: T8 to T16)

ON_LOAN = "on loan"  # the toy book has no status: its description stands for one
MAGAZINE = f"{TENANT}/magazines/{UUID(int=1)}"


def deleting(mapping: Mapping[str, Sequence[DeleteValidator]] | None) -> WriteGuards:
    """Write guards with the delete rules ``mapping`` (none at all for None)."""
    view = load_schema(TOY_SCHEMA)
    return WriteGuards(
        toy_mapper(),
        generated_models(*MODULES),
        Listings(view),
        delete_validators=None
        if mapping is None
        else DeleteValidators(view, mapping, TOY_SCHEMA.parent),
    )


@asynccontextmanager
async def deleting_session(
    mapping: Mapping[str, Sequence[DeleteValidator]] | None,
    *,
    may_read: Callable[[str], bool] | None = None,
    store: FakeStore | None = None,
) -> AsyncIterator[Session]:
    """A session with the delete rules ``mapping`` and the caller's read check (``fake_session`` takes none)."""
    store = store or FakeStore()
    if FAKE_DATABASE not in await store.list_datasets():
        await store.create_dataset(FAKE_DATABASE)
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        guards=deleting(mapping),
        may_read=may_read,
    ) as session:
        yield session


def not_while_on_loan(old: Any, who: Any, reader: AggregateReader) -> None:
    if old.description == ON_LOAN:
        raise Refused(f"{old.id} is on loan; return it before deleting it")


def kept(old: Any, who: Any, reader: AggregateReader) -> None:
    raise Refused("kept")


def loan_book(number: int, description: str = "shelved", **slots: str) -> Book:
    return dune(book_iri(number), **slots).model_copy(update={"description": description})


@pytest.mark.spec("rp-service-api", "A consumer refuses the delete of a root", "a refused delete")
@pytest.mark.parametrize(
    ("description", "refused"),
    [(ON_LOAN, True), ("shelved", False)],
    ids=["on-loan-refused", "shelved-removed"],
)  # T8, T9
async def test_a_delete_rule_refuses_a_book_on_loan_and_lets_another_go(
    description: str, refused: bool
):
    async with deleting_session({"Book": [not_while_on_loan]}) as session:
        await save(session, loan_book(1, description))
        version = await version_of(session, book_iri(1))
        if refused:
            with pytest.raises(Refused, match="is on loan"):
                await session.remove(book_iri(1), version)
        else:
            await session.remove(book_iri(1), version)
        assert bool(await session.heads([book_iri(1)])) is refused, "stored only if refused"


@pytest.mark.parametrize(
    ("key", "refused"),
    [("LendingItem", True), ("Magazine", True), ("Pamphlet", False)],
    ids=["parent-class", "own-class", "sibling-class"],
)  # T10
async def test_a_rule_of_a_parent_class_runs_for_a_derived_root(key: str, refused: bool):
    async with deleting_session({key: [kept]}) as session:
        await save(session, Magazine(id=MAGAZINE, label="Weekly"))
        version = await version_of(session, MAGAZINE)
        if refused:
            with pytest.raises(Refused, match="kept"):
                await session.remove(MAGAZINE, version)
        else:
            await session.remove(MAGAZINE, version)
        assert bool(await session.heads([MAGAZINE])) is refused, "stored only if refused"


@pytest.mark.spec(
    "rp-service-api", "A consumer refuses the delete of a root", "a refusal inside a cascade"
)
async def test_a_refusal_inside_a_cascade_refuses_the_whole_commit_and_removes_nothing():  # T11
    async with deleting_session({"Book": [not_while_on_loan]}) as session:
        await save(session, shelf(shelf_iri(1)), loan_book(1), loan_book(2, ON_LOAN))
        iris = [shelf_iri(1), book_iri(1), book_iri(2)]
        versions = [await version_of(session, iri) for iri in iris]
        with pytest.raises(Refused, match=f"{book_iri(2)} is on loan"):
            async with session.transaction() as transaction:
                for iri, version in zip(iris, versions, strict=True):
                    await transaction.remove(iri, version)
        assert [await version_of(session, iri) for iri in iris] == versions, "all three stay"


async def test_a_unit_of_work_removing_a_root_a_rule_refuses_is_refused_and_removes_nothing():  # TC-8
    async with deleting_session({"Book": [not_while_on_loan]}) as session:
        await save(session, loan_book(1), loan_book(2, ON_LOAN))
        work = UnitOfWork(session, toy_mapper())
        for number in (1, 2):
            work.remove(await work.get(Book, book_iri(number)))
        with pytest.raises(Refused, match=f"{book_iri(2)} is on loan"):
            await work.commit()
        assert len(await session.heads([book_iri(1), book_iri(2)])) == 2, "both books stay"


def raises_invalid_body(old: Any, who: Any, reader: AggregateReader) -> None:
    raise InvalidBody("a delete is no invalid body")


def raises_rule_refusal(old: Any, who: Any, reader: AggregateReader) -> None:
    raise RuleRefusal(object())


def raises_value_error(old: Any, who: Any, reader: AggregateReader) -> None:
    raise ValueError("a bug in the rule")


def returns_a_value(old: Any, who: Any, reader: AggregateReader) -> Any:
    return "refused"


async def returns_a_value_late(old: Any, who: Any, reader: AggregateReader) -> Any:
    return "refused"


@pytest.mark.parametrize(
    ("rule", "error"),
    [
        (raises_invalid_body, RuntimeError),
        (raises_rule_refusal, RuntimeError),
        (raises_value_error, RuntimeError),
        (returns_a_value, TypeError),
        (returns_a_value_late, TypeError),
    ],
    ids=lambda case: getattr(case, "__name__", str(case)),
)  # T12, E11, E12
async def test_a_rule_that_is_buggy_is_an_error_naming_it_not_a_refusal(
    rule: DeleteValidator, error: type[Exception]
):
    async with deleting_session({"Book": [rule]}) as session:
        await save(session, loan_book(1))
        with pytest.raises(error, match=rule.__name__):
            await session.remove(book_iri(1), await version_of(session, book_iri(1)))
        assert await session.heads([book_iri(1)]), "the book stays"


async def test_a_stored_root_on_two_lines_under_a_delete_rule_is_a_runtime_error_naming_it():  # D-13
    node = URIRef(shelf_iri(1))
    view = load_schema(TOY_SCHEMA)
    types = [URIRef(str(view.get_uri(name, expand=True))) for name in ("Shelf", "Book")]
    store = FakeStore()
    async with fake_session(store, tenant_iri=TENANT) as plain:  # no guard checks the types
        version = await plain.add_graph(shelf_iri(1), [(node, RDF.type, t) for t in types])
    async with deleting_session({"Shelf": [kept]}, store=store) as session:
        with pytest.raises(RuntimeError, match=f"{shelf_iri(1)}.*two lines"):
            await session.remove(shelf_iri(1), version)
        assert await session.heads([shelf_iri(1)]), "the root stays"


@pytest.mark.parametrize(
    "error", [Refused, Conflict, StoreUnavailable, DatabaseGone]
)  # T12, E16, D-12
async def test_a_conflict_or_a_store_error_from_a_rule_passes_as_it_is(error: type[Exception]):
    def raises(old: Any, who: Any, reader: AggregateReader) -> None:
        raise error("from the rule")

    async with deleting_session({"Book": [raises]}) as session:
        await save(session, loan_book(1))
        with pytest.raises(error, match="from the rule"):
            await session.remove(book_iri(1), await version_of(session, book_iri(1)))


@pytest.mark.spec("rp-service-api", "A consumer refuses the delete of a root", "a bad key")
@pytest.mark.parametrize(
    ("key", "reason"),
    [
        ("Nope", "not a class"),
        ("Described", "a mixin"),
        ("TenantAccess", "a toolkit class"),
        ("Chapter", "no root derives from it"),
    ],
)  # T13, E14
def test_a_delete_rule_key_that_is_not_an_application_root_is_refused_with_its_reason(
    key: str, reason: str
):
    with pytest.raises(ValueError, match=f"{key}.*{reason}"):
        deleting({key: [kept]})


def test_a_delete_rule_that_is_not_callable_is_a_type_error_naming_its_key():  # T13
    with pytest.raises(TypeError, match="Book"):
        deleting({"Book": ["not callable"]})  # type: ignore[list-item]


async def reads_of_a_remove(guards: WriteGuards | None) -> list[str]:
    """The reads a remove of a stored book makes, by name."""
    calls: list[str] = []
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        await save(session, loan_book(1))
        version = await version_of(session, book_iri(1))
        for name in ("get_graph", "heads", "root_values", "graphs_with"):
            original = getattr(session, name)

            async def spy(*args: Any, _name: str = name, _original: Any = original):
                calls.append(_name)
                return await _original(*args)

            setattr(session, name, spy)
        await session.remove(book_iri(1), version)
    return calls


async def test_a_remove_with_no_delete_rules_reads_nothing_more():  # T14, E15
    bare = await reads_of_a_remove(None)
    assert await reads_of_a_remove(deleting(None)) == bare, "no delete validators at all"
    assert await reads_of_a_remove(deleting({})) == bare, "none with a rule"
    assert len(await reads_of_a_remove(deleting({"Book": [not_while_on_loan]}))) > len(bare), (
        "a rule for the class makes the read, so the counting sees it"
    )


@pytest.mark.parametrize("readable", [True, False], ids=["readable", "hidden"])  # T15, E2
async def test_a_book_the_caller_may_not_read_is_none_to_a_delete_rule(readable: bool):
    seen: list[Any] = []

    async def looks_at_the_shelf(old: Any, who: Any, reader: AggregateReader) -> None:
        seen.append(await reader.aggregate(old.shelf))

    async with deleting_session(
        {"Book": [looks_at_the_shelf]}, may_read=lambda iri: readable
    ) as session:
        await save(session, shelf(shelf_iri(1)), loan_book(1, shelf=shelf_iri(1)))
        await session.remove(book_iri(1), await version_of(session, book_iri(1)))
    assert [model is not None for model in seen] == [readable], "the shelf is seen only if readable"


@pytest.mark.parametrize(
    ("stale", "message"),
    [(True, "changed by someone else"), (False, "is on loan")],
    ids=["stale-version-wins", "current-version-the-rule"],
)  # T16, E17
async def test_a_stale_if_match_is_a_version_conflict_before_the_rules_refusal(
    stale: bool, message: str
):
    async with deleting_session({"Book": [not_while_on_loan]}) as session:
        await save(session, loan_book(1, ON_LOAN))
        version = await version_of(session, book_iri(1))
        with pytest.raises(Conflict, match=message) as raised:
            await session.remove(book_iri(1), "stale" if stale else version)
        assert isinstance(raised.value, Refused) is not stale, "only the current version is refused"


@pytest.mark.parametrize(
    ("stale", "message"),
    [(True, "changed by someone else"), (False, "the reader's clash")],
    ids=["stale-version-wins", "current-version-the-rules-conflict"],
)  # TC-10, R2-S2, DEC-2
async def test_a_stale_if_match_is_a_version_conflict_whatever_conflict_the_rule_raised(
    stale: bool, message: str
):
    def clashes(old: Any, who: Any, reader: AggregateReader) -> None:
        # a plain Conflict, as the reader raises, not a Refused
        raise Conflict("the reader's clash")

    async with deleting_session({"Book": [clashes]}) as session:
        await save(session, loan_book(1))
        version = await version_of(session, book_iri(1))
        with pytest.raises(Conflict, match=message):
            await session.remove(book_iri(1), "stale" if stale else version)
