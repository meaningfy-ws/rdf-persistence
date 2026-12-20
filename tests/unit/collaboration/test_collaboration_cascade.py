"""Collaboration.delete_cascade: delete a collection and its members, all or nothing (PD-8, #79).

"Another writer" is a second session on the same fake store, made to act at a stated moment by
wrapping one operation of the store: ``before`` runs it once, just before the first matching call.
"""

from typing import Any

import pytest

from rdf_persistence import Action, Refused, StoredDataInvalid, generated_models
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.services.aggregate_validators import DeleteValidators
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.referenced_removals import ReferencedRemovals
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import (
    CommitTooLarge,
    Conflict,
    Forbidden,
    InUse,
    InvalidIri,
)
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import fake_session
from tests.fixtures.library.domain.generated.books import Author, Genre
from tests.toy import (
    ADA,
    MODULES,
    ROLES,
    TENANT,
    TOY_SCHEMA,
    author_iri,
    ban,
    book_iri,
    caller,
    direct,
    dune,
    graph_of,
    held,
    library,
    role,
    shelf_iri,
    toy_mapper,
)
from tests.toy import access as access_record
from tests.unit.collaboration.collaboration_data import (
    HEADS,
    a_shelf,
    as_ada,
    before,
    cascade_poetry,
    cascade_put,
    cascade_stored,
    gone,
    put_book,
    regenre,
    version,
)

pytestmark = pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
)

DEFAULT_MAX_ROOTS = LimitSettings().max_roots  # the limit of a default mapper
B1, B2, B3, B4, B9 = (book_iri(n) for n in (1, 2, 3, 4, 9))
A1, A2 = (author_iri(n) for n in (1, 2))
S1, A = shelf_iri(1), shelf_iri(3)


@pytest.fixture
async def guarded():
    """A session whose writes check collections, the way the kit's sessions do."""
    listings = Listings(load_schema(TOY_SCHEMA))
    guards = WriteGuards(toy_mapper(), generated_models(*MODULES), listings)
    async with fake_session(tenant_iri=TENANT, listings=listings, guards=guards) as session:
        yield session


@pytest.fixture
async def refusing():
    """A guarded session that also refuses to remove an author something refers to (PD-7)."""
    view = load_schema(TOY_SCHEMA)
    listings = Listings(view)
    guards = WriteGuards(toy_mapper(), generated_models(*MODULES), listings)
    async with fake_session(
        tenant_iri=TENANT,
        listings=listings,
        guards=guards,
        removals=ReferencedRemovals(view, LimitSettings()),
    ) as session:
        yield session


@pytest.fixture
async def deleting():
    """A guarded session with a delete rule that keeps a book on loan (D-5)."""
    view = load_schema(TOY_SCHEMA)

    def not_while_on_loan(old: Any, who: Any, reader: AggregateReader) -> None:
        if old.description == "on loan":
            raise Refused(f"{old.id} is on loan; return it before deleting it")

    guards = WriteGuards(
        toy_mapper(),
        generated_models(*MODULES),
        Listings(view),
        delete_validators=DeleteValidators(view, {"Book": [not_while_on_loan]}, TOY_SCHEMA.parent),
    )
    async with fake_session(tenant_iri=TENANT, listings=Listings(view), guards=guards) as session:
        yield session


@pytest.mark.spec("rp-service-api", "A consumer refuses the delete of a root")
async def test_a_cascade_whose_member_a_delete_rule_refuses_is_refused_and_removes_nothing(
    deleting, collaboration
):  # TC-7, E13
    await put_book(deleting, B1)
    await cascade_put(deleting, dune(B2, chapters=1).model_copy(update={"description": "on loan"}))
    await cascade_put(deleting, a_shelf(S1, has_part=[B1, B2]))
    with pytest.raises(Refused, match=f"{B2} is on loan"):
        await as_ada(collaboration, deleting).delete_cascade(S1, await version(deleting, S1))
    assert all([await cascade_stored(deleting, i) for i in (S1, B1, B2)]), "nothing is removed"


async def put_author(session, iri: str) -> None:
    await cascade_put(session, Author(id=iri, label="Frank"))


async def put_book_by(session, iri: str, author: str) -> None:
    await cascade_put(session, dune(iri, chapters=1, written_by=author))


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a plain delete",
)
async def test_a_plain_delete_keeps_the_members(guarded):  # TC-33
    await put_book(guarded, B1)
    await put_book(guarded, B2)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B2]))
    await guarded.remove(S1, await version(guarded, S1))
    assert not await cascade_stored(guarded, S1), "the shelf is gone"
    assert await cascade_stored(guarded, B1), "b1 stays"
    assert await cascade_stored(guarded, B2), "and b2"


async def test_a_cascade_deletes_the_collection_and_all_its_members_in_one_request(
    guarded, collaboration
):  # TC-34
    await put_book(guarded, B1)
    await put_book(guarded, B2)
    await put_book(guarded, B3, Genre.POETRY)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1], membership_rule=cascade_poetry()))
    sent = len(guarded._scope.store.sent("update"))
    await as_ada(collaboration, guarded).delete_cascade(S1, await version(guarded, S1))
    assert len(guarded._scope.store.sent("update")) == sent + 1, "one update request"
    assert not any([await cascade_stored(guarded, i) for i in (S1, B1, B3)]), (
        "s1, b1 and b3 are gone"
    )
    assert await cascade_stored(guarded, B2), "a fiction book that nothing names stays"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a cascade refused for one member",
)
async def test_a_member_the_caller_may_not_delete_refuses_the_cascade_and_is_named(
    guarded, collaboration
):  # TC-35
    await put_book(guarded, B1)
    await put_book(guarded, B2)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B2]))
    access = held(
        role("reader"), direct(Action.DELETE, graph_of(S1)), direct(Action.DELETE, graph_of(B1))
    )
    with pytest.raises(Forbidden) as refused:
        await collaboration(caller(), access, guarded).delete_cascade(
            S1, await version(guarded, S1)
        )
    assert B2 in str(refused.value), "b2 is refused and named"
    assert B1 not in str(refused.value), "b1 may be deleted: not named"
    assert await cascade_stored(guarded, S1), "the shelf is kept"
    assert await cascade_stored(guarded, B1), "and b1: nothing is deleted"


async def test_a_refused_member_the_caller_may_not_read_is_counted_and_not_named(
    guarded, collaboration
):
    for iri in (B1, B2, B3):
        await put_book(guarded, iri)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B2, B3]))
    access = held(
        role("reader"),
        direct(Action.DELETE, graph_of(S1)),
        direct(Action.DELETE, graph_of(B1)),
        bans=[ban(Action.READ, graph_of(B3))],
    )
    with pytest.raises(Forbidden) as refused:
        await collaboration(caller(), access, guarded).delete_cascade(
            S1, await version(guarded, S1)
        )
    assert B2 in str(refused.value), "b2 is refused and readable: named"
    assert B3 not in str(refused.value), "b3 is refused and hidden: never named"
    assert "1 not readable" in str(refused.value), "but counted"


async def test_a_member_changed_between_the_resolve_and_the_send_is_a_conflict(
    guarded, collaboration
):  # TC-36
    await put_book(guarded, B1)
    await put_book(guarded, B2)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B2]))
    before(guarded._scope.store, "update", lambda: regenre(guarded._scope.store, B2, Genre.POETRY))
    with pytest.raises(Conflict) as refused:
        await as_ada(collaboration, guarded).delete_cascade(S1, await version(guarded, S1))
    assert refused.value.iris == (B2,), "the changed member is named"
    assert all([await cascade_stored(guarded, i) for i in (S1, B1, B2)]), "nothing is deleted"


async def test_a_rule_member_regenred_after_the_heads_is_a_conflict(
    guarded, collaboration
):  # TC-36a
    await put_book(guarded, B3, Genre.POETRY)
    await cascade_put(guarded, a_shelf(S1, membership_rule=cascade_poetry()))
    before(guarded._scope.store, "update", lambda: regenre(guarded._scope.store, B3, Genre.FICTION))
    with pytest.raises(Conflict) as refused:
        await as_ada(collaboration, guarded).delete_cascade(S1, await version(guarded, S1))
    assert refused.value.iris == (B3,), "its version changed, which the remove's guard names"
    assert await cascade_stored(guarded, S1), "the shelf is kept"
    assert await cascade_stored(guarded, B3), "and b3: nothing is deleted"


async def test_a_rule_member_regenred_before_the_heads_fails_the_match_guard(
    guarded, collaboration
):  # TC-36b
    await put_book(guarded, B3, Genre.POETRY)
    await cascade_put(guarded, a_shelf(S1, membership_rule=cascade_poetry()))
    before(
        guarded._scope.store,
        "query",
        lambda: regenre(guarded._scope.store, B3, Genre.FICTION),
        when=HEADS,
    )
    with pytest.raises(Conflict) as refused:
        await as_ada(collaboration, guarded).delete_cascade(S1, await version(guarded, S1))
    assert refused.value.iris == (), "the heads read the new version: only the rule no longer holds"
    assert await cascade_stored(guarded, S1), "the shelf is kept"
    assert await cascade_stored(guarded, B3), "and b3: nothing is deleted"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a nested collection's member class changes during a cascade",
)
async def test_a_nested_collection_whose_member_class_changes_after_the_read_is_a_conflict(
    toy_session, collaboration
):  # T3, D-2: pin, no race claimed
    nested, nesting = shelf_iri(12), shelf_iri(11)
    await cascade_put(toy_session, a_shelf(nested))
    await cascade_put(toy_session, a_shelf(nesting, nests=True, has_part=[nested]))

    async def regrow() -> None:
        """Another writer, past the guard, makes the nested collection one of authors."""
        async with fake_session(toy_session._scope.store, tenant_iri=TENANT) as other:
            model = a_shelf(nested, member_class="Author")
            await other.replace_graph(
                nested, toy_mapper().to_triples(model), await version(other, nested)
            )

    before(toy_session._scope.store, "update", regrow)
    with pytest.raises(Conflict) as refused:
        await as_ada(collaboration, toy_session).delete_cascade(
            nesting, await version(toy_session, nesting)
        )
    assert refused.value.iris == (nested,), "the changed nested collection is named"
    assert await cascade_stored(toy_session, nesting), "the nesting collection is kept"
    assert await cascade_stored(toy_session, nested), "and the nested one: nothing is deleted"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a nested collection rewritten alike during a cascade",
)
async def test_a_nested_collection_rewritten_alike_after_the_read_is_a_conflict_at_the_newer_version(
    toy_session, collaboration, monkeypatch: pytest.MonkeyPatch
):  # T1, DEC-1, DEC-3: pin
    nested, nesting = shelf_iri(32), shelf_iri(31)
    await cascade_put(toy_session, a_shelf(nested))
    await cascade_put(toy_session, a_shelf(nesting, nests=True, has_part=[nested]))
    read_of_nested = (
        f"GRAPH <{graph_of(nested)}> {{ ?s ?p ?o }}"  # READ_GRAPH, not the heads' query
    )
    head_version = await version(toy_session, nested)

    async def rewrite() -> None:
        """Another writer rewrites the nested collection alike: same member class, another label."""
        async with fake_session(toy_session._scope.store, tenant_iri=TENANT) as other:
            model = a_shelf(nested, label="Renamed")
            await other.replace_graph(
                nested, toy_mapper().to_triples(model), await version(other, nested)
            )

    before(toy_session._scope.store, "query", rewrite, when=read_of_nested)
    relied: list[tuple[str, str]] = []
    real = Transaction._rely_on

    def recording(self: Transaction, iri: str, version_: str) -> None:
        relied.append((iri, version_))
        real(self, iri, version_)

    monkeypatch.setattr(Transaction, "_rely_on", recording)  # X2
    with pytest.raises(Conflict) as refused:
        await as_ada(collaboration, toy_session).delete_cascade(
            nesting, await version(toy_session, nesting)
        )
    newer_version = await version(toy_session, nested)
    assert newer_version != head_version, "the rewrite changed the nested collection's version"
    assert (nested, newer_version) in relied, "the cascade relied on the version it read last"
    assert (nested, head_version) not in relied, "and not on the head's older version"
    assert refused.value.iris == (nested,), "the rewritten nested collection is named"
    assert await cascade_stored(toy_session, nesting), "the nesting collection is kept"
    assert await cascade_stored(toy_session, nested), "and the nested one: nothing is deleted"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a member removed after the cascade read it",
)
async def test_a_member_removed_after_the_cascade_read_it_is_a_conflict(
    guarded, collaboration
):  # T2, DEC-1, TC-36: pin
    await put_book(guarded, B1)
    await put_book(guarded, B2)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B2]))
    before(guarded._scope.store, "update", lambda: gone(guarded._scope.store, B2))
    with pytest.raises(Conflict) as refused:
        await as_ada(collaboration, guarded).delete_cascade(S1, await version(guarded, S1))
    assert refused.value.iris == (B2,), "the removed member is named"
    assert "removed" in str(refused.value), "and the text says it was removed"
    assert await cascade_stored(guarded, S1), "the shelf is kept"
    assert await cascade_stored(guarded, B1), "and b1: nothing is deleted"


async def test_a_nested_collection_that_goes_after_the_heads_is_skipped(
    toy_session, collaboration
):  # FR-1, D-10: a member already gone is skipped, a nested collection too
    nested, nesting = shelf_iri(22), shelf_iri(21)
    await cascade_put(toy_session, a_shelf(nested))
    await cascade_put(toy_session, a_shelf(nesting, nests=True, has_part=[nested]))
    read_of_nested = (
        f"GRAPH <{graph_of(nested)}> {{ ?s ?p ?o }}"  # READ_GRAPH, not the heads' query
    )
    before(
        toy_session._scope.store,
        "query",
        lambda: gone(toy_session._scope.store, nested),
        when=read_of_nested,
    )
    await as_ada(collaboration, toy_session).delete_cascade(
        nesting, await version(toy_session, nesting)
    )
    assert not await cascade_stored(toy_session, nesting), "the nesting collection is gone"
    assert not await cascade_stored(toy_session, nested), "and the nested one stays gone"


async def test_more_members_than_one_commit_holds_is_refused_before_any_other_read(
    toy_session, collaboration
):  # TC-36c
    members = [book_iri(n) for n in range(1, DEFAULT_MAX_ROOTS + 1)]
    await cascade_put(
        toy_session, a_shelf(S1, has_part=members)
    )  # no guards: the books are not stored
    with pytest.raises(CommitTooLarge, match=str(DEFAULT_MAX_ROOTS)):
        await as_ada(collaboration, toy_session).delete_cascade(S1, await version(toy_session, S1))
    assert not [q for q in toy_session._scope.store.sent("query") if HEADS in q], (
        "no heads were read"
    )
    assert await cascade_stored(toy_session, S1), "the shelf is kept"


async def test_a_collection_that_lists_itself_is_deleted_once(toy_session, collaboration):  # TC-37
    await put_book(toy_session, B1)
    await cascade_put(toy_session, a_shelf(S1, has_part=[S1, B1]))  # no guards: a shelf holds books
    await as_ada(collaboration, toy_session).delete_cascade(S1, await version(toy_session, S1))
    assert not await cascade_stored(toy_session, S1), "the shelf is gone"
    assert not await cascade_stored(toy_session, B1), "and its book"


async def test_a_member_that_is_a_collection_is_deleted_and_its_own_members_stay(
    guarded, collaboration
):  # TC-38
    await put_book(guarded, B1)
    await cascade_put(guarded, a_shelf(A, member_class="Book", has_part=[B1]))
    await cascade_put(guarded, a_shelf(S1, member_class="Shelf", has_part=[A]))
    await as_ada(collaboration, guarded).delete_cascade(S1, await version(guarded, S1))
    assert not await cascade_stored(guarded, S1), "the outer shelf is gone"
    assert not await cascade_stored(guarded, A), "and the shelf it holds"
    assert await cascade_stored(guarded, B1), "not deep"


async def test_a_stale_version_of_the_collection_is_a_conflict(guarded, collaboration):  # TC-39
    await put_book(guarded, B1)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1]))
    with pytest.raises(Conflict):
        await as_ada(collaboration, guarded).delete_cascade(S1, "not-the-version")
    assert await cascade_stored(guarded, S1), "the shelf is kept"
    assert await cascade_stored(guarded, B1), "and its book: nothing is deleted"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a member removed before the cascade added its removal",
)
async def test_a_member_that_is_already_gone_is_skipped(guarded, collaboration):  # TC-40
    await put_book(guarded, B1)
    await put_book(guarded, B9)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B9]))
    await guarded.remove(B9, await version(guarded, B9))
    await as_ada(collaboration, guarded).delete_cascade(S1, await version(guarded, S1))
    assert not await cascade_stored(guarded, S1), "the shelf is gone"
    assert not await cascade_stored(guarded, B1), "and the book that was still there"


@pytest.mark.spec(
    "rp-reverse-references",
    "A class may refuse deletion while referenced",
    "a cascade over a referenced member",
)
async def test_a_member_that_something_outside_the_cascade_refers_to_refuses_the_whole_cascade(
    refusing, collaboration
):  # TC-8, E6
    await put_author(refusing, A1)
    await put_book_by(refusing, B1, A1)
    await cascade_put(refusing, a_shelf(S1, member_class="Author", has_part=[A1]))
    with pytest.raises(InUse) as refused:
        await as_ada(collaboration, refusing).delete_cascade(S1, await version(refusing, S1))
    assert refused.value.iris == (A1,), "the author is the refused root"
    assert [r[0] for r in refused.value.referrers] == [B1], "its referrer is named"
    assert await cascade_stored(refusing, S1), "the shelf is kept"
    assert await cascade_stored(refusing, A1), "and the author: nothing is deleted"


@pytest.mark.spec("rp-reverse-references", "A class may refuse deletion while referenced")
async def test_a_referrer_the_caller_may_not_read_is_counted_and_not_named_in_a_cascade_refusal(
    refusing, collaboration
):  # TC-8, PD-9
    await put_author(refusing, A1)
    await put_book_by(refusing, B1, A1)
    await cascade_put(refusing, a_shelf(S1, member_class="Author", has_part=[A1]))
    access = held(
        role("reader"),
        direct(Action.DELETE, graph_of(S1)),
        direct(Action.DELETE, graph_of(A1)),
        bans=[ban(Action.READ, graph_of(B1))],
    )
    with pytest.raises(InUse) as refused:
        await collaboration(caller(), access, refusing).delete_cascade(
            S1, await version(refusing, S1)
        )
    assert refused.value.referrers == (), "b1 is not named: the caller may not read it"
    assert refused.value.hidden_count == 1, "but it is counted"
    assert await cascade_stored(refusing, A1), "the author is kept"


@pytest.mark.spec(
    "rp-reverse-references",
    "A class may refuse deletion while referenced",
    "a cascade whose only referrers go with it",
)
async def test_a_member_that_only_the_collection_refers_to_is_deleted_with_it(
    refusing, collaboration
):  # TC-8, E7
    await put_author(refusing, A1)
    await cascade_put(refusing, a_shelf(S1, member_class="Author", has_part=[A1]))
    await as_ada(collaboration, refusing).delete_cascade(S1, await version(refusing, S1))
    assert not await cascade_stored(refusing, S1), "the shelf is gone"
    assert not await cascade_stored(refusing, A1), (
        "and the author: the shelf's own link does not count"
    )


@pytest.mark.spec(
    "rp-reverse-references", "A class may refuse deletion while referenced", confidence="medium"
)
async def test_a_refusing_member_already_gone_is_skipped(refusing, collaboration):  # TC-8
    await put_author(refusing, A1)
    await put_author(refusing, A2)
    await cascade_put(refusing, a_shelf(S1, member_class="Author", has_part=[A1, A2]))
    # another writer's session refuses nothing: the shelf still names A2
    await gone(refusing._scope.store, A2)
    await as_ada(collaboration, refusing).delete_cascade(S1, await version(refusing, S1))
    assert not await cascade_stored(refusing, S1), "the shelf is gone"
    assert not await cascade_stored(refusing, A1), "and the author that was still there"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    "a member removed before the cascade added its removal",
)
async def test_a_member_that_goes_after_the_heads_is_skipped_too(guarded, collaboration):
    await put_book(guarded, B1)
    await put_book(guarded, B4)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B4]))
    current = await version(guarded, S1)
    before(guarded._scope.store, "query", lambda: gone(guarded._scope.store, B4), when=graph_of(B4))
    await as_ada(collaboration, guarded).delete_cascade(S1, current)
    assert not await cascade_stored(guarded, S1), "the shelf is gone"
    assert not await cascade_stored(guarded, B1), "and the book that was still there"


def reads_only_and_deletes_the_shelf(*hidden: str):
    """A caller who may delete the shelf alone and read everything but ``hidden``."""
    return held(
        role("reader"),
        direct(Action.DELETE, graph_of(S1)),
        bans=[ban(Action.READ, graph_of(h)) for h in hidden],
    )


async def test_a_cascade_leaves_the_rule_members_the_caller_may_not_read_and_says_nothing(
    guarded, collaboration
):
    """The author of a rule must not learn, even from a refusal, that something hidden matches it."""
    hidden = [book_iri(n) for n in (11, 12, 13)]
    for iri in hidden:
        await put_book(guarded, iri, Genre.POETRY)
    await cascade_put(guarded, a_shelf(S1, membership_rule=cascade_poetry()))
    access = reads_only_and_deletes_the_shelf(*hidden)
    await collaboration(caller(), access, guarded).delete_cascade(S1, await version(guarded, S1))
    assert not await cascade_stored(guarded, S1), (
        "the shelf is deleted: no refusal tells of hidden matches"
    )
    left = [iri for iri in hidden if await cascade_stored(guarded, iri)]
    assert left == hidden, "the books the caller may not read are no members for it: they stay"


async def test_a_cascade_refusal_names_readable_members_and_counts_only_the_named_hidden_ones(
    guarded, collaboration
):
    for iri in (B1, B2):
        await put_book(guarded, iri)
    await put_book(guarded, B3, Genre.POETRY)
    await put_book(guarded, B4, Genre.POETRY)
    await cascade_put(guarded, a_shelf(S1, has_part=[B1, B2], membership_rule=cascade_poetry()))
    access = reads_only_and_deletes_the_shelf(B2, B4)
    with pytest.raises(Forbidden) as refused:
        await collaboration(caller(), access, guarded).delete_cascade(
            S1, await version(guarded, S1)
        )
    said = str(refused.value)
    assert B1 in said, "b1 is refused and readable"
    assert B3 in said, "b3 matches the rule, is refused and readable"
    assert "1 not readable" in said, "b2 is named by the collection: counted"
    assert B2 not in said, "and not named"
    assert B4 not in said, "b4 only matches the rule: not named"
    assert "2 not readable" not in said, "nor counted: it is no member for this caller"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    confidence="medium",
)
async def test_the_room_check_gives_the_limit_and_no_member_count(toy_session, collaboration):
    members = [book_iri(n) for n in range(1, DEFAULT_MAX_ROOTS + 8)]
    await cascade_put(
        toy_session, a_shelf(S1, has_part=members)
    )  # no guards: the books are not stored
    with pytest.raises(CommitTooLarge) as refused:
        await as_ada(collaboration, toy_session).delete_cascade(S1, await version(toy_session, S1))
    assert str(DEFAULT_MAX_ROOTS) in str(refused.value), "the limit"
    assert str(len(members)) not in str(refused.value), "not how many members there are"


async def test_a_stored_member_class_that_is_no_served_root_refuses_the_cascade(
    toy_session, collaboration
):
    """A collection written without guards: its member class is the access class, it names the record."""
    record = access_record()
    await cascade_put(toy_session, record)
    await cascade_put(toy_session, a_shelf(S1, member_class="LibraryAccess", has_part=[record.id]))
    with pytest.raises(StoredDataInvalid, match=S1):
        await as_ada(collaboration, toy_session).delete_cascade(S1, await version(toy_session, S1))
    assert await cascade_stored(toy_session, record.id), "the access record is kept"
    assert await cascade_stored(toy_session, S1), "and the shelf"


async def test_an_unknown_stored_member_class_refuses_the_cascade(toy_session, collaboration):
    await cascade_put(toy_session, a_shelf(S1, member_class="NoSuchClass"))
    with pytest.raises(StoredDataInvalid, match=S1):
        await as_ada(collaboration, toy_session).delete_cascade(S1, await version(toy_session, S1))
    assert await cascade_stored(toy_session, S1), "nothing is deleted"


async def test_the_tenant_root_is_never_cascaded(toy_session, collaboration):
    await cascade_put(toy_session, library())
    with pytest.raises(InvalidIri):
        await as_ada(collaboration, toy_session).delete_cascade(TENANT, "any")
    assert await toy_session.get_graph(TENANT), "the tenant root is kept"


@pytest.mark.spec(
    "rp-reference-collections",
    "Deleting a collection keeps its members unless a cascade is asked for",
    confidence="medium",
)
async def test_a_collection_that_is_not_an_aggregate_of_the_tenant_is_an_invalid_iri(
    toy_session, collaboration
):
    with pytest.raises(InvalidIri):
        await as_ada(collaboration, toy_session).delete_cascade("https://elsewhere.org/s", "any")


@pytest.mark.spec(
    "rp-reference-collections",
    "A reference collection holds typed references it does not own",
    confidence="medium",
)
async def test_a_shelf_and_its_new_books_in_one_commit_are_stored(guarded):  # #1034
    work = UnitOfWork(guarded, toy_mapper())
    work.add(dune(B1, chapters=1))
    work.add(a_shelf(S1, has_part=[B1]))
    await work.commit()
    assert await cascade_stored(guarded, S1), "the shelf is stored"
    assert await cascade_stored(guarded, B1), "and the book it names, written by the same commit"


@pytest.mark.spec("rp-reference-collections", confidence="medium")
async def test_a_cascade_on_a_schema_without_the_module_is_a_lookup_error(toy_session):
    view = load_schema(TOY_SCHEMA.parent / "partial.yaml")
    build = Collaboration(
        toy_session,
        view=view,
        policy=AccessPolicy.from_rules(AccessRules(load_role_definitions(ROLES))),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(view),
        caller=caller(principal=ADA),
        access=held(role("librarian")),
    )
    with pytest.raises(LookupError, match="rp_collections"):
        await build.delete_cascade(S1, "any")
