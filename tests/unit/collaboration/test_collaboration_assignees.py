"""The write guard's rule on assignees (workflow-assignees D-2, T2, T3): only an assignment or a clearing transition changes them.

The toy ``Book`` follows the assignable review workflow of ``assignees_world``. A stored book is seeded through
a transaction that calls ``_allow_assignees``, as ``assign`` will; each row of the guard table of D-2 is one
case of ``GUARD``, a positive and a negative one.
"""

import pytest
from rdflib import RDF, RDFS, Literal, URIRef

from rdf_persistence import Action, generated_models
from rdf_persistence.access.domain.generated.rp_access import AgentCeiling, PolicyDocument
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_workflow import Assignment, Transition
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import Conflict, Forbidden, InvalidBody, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import (
    BOB,
    BOOK_CLASS,
    MODULES,
    TENANT,
    ban,
    book_iri,
    caller,
    dune,
    role,
    toy_mapper,
)
from tests.toy import held as access_held
from tests.unit.collaboration.assignees_world import (
    LIBRARIAN,
    NOBODY,
    NONE,
    ONE,
    OTHER,
    OUTSIDER,
    P1,
    P2,
    PRINCIPAL_OF,
    READER,
    REVIEWER,
    RITA,
    STRANGER,
    TWO,
    B,
    a_book,
    access_for,
    add,
    assignees_of,
    assigner,
    in_review,
    reads,
    replace,
    write_world,
)
from tests.unit.collaboration.collaboration_data import REVIEW, VIEW, version_of

pytestmark = pytest.mark.spec(
    "rp-workflow", "An assignable workflow gives its aggregates assignees"
)


@pytest.fixture
def guards(tmp_path) -> WriteGuards:
    world = write_world(tmp_path)
    return WriteGuards(toy_mapper(), generated_models(*MODULES), Listings(VIEW), world.workflows)


async def seeded(session, stored: frozenset[str]) -> None:
    """The book B stored holding ``stored``, put there the way an assignment will (an add holds none)."""
    await add(session, a_book())
    if stored:
        await replace(session, a_book(stored), allowing=stored)
    assert await assignees_of(session) == stored, "the book holds what the test seeded"


# (id, stored, allowed, written, result): the replace rows of D-2; result is the set held afterwards, or None for Forbidden
GUARD = [
    ("allowed-set-written-as-is", NONE, ONE, ONE, ONE),
    ("allowed-set-more-is-refused", NONE, ONE, TWO, None),
    ("allowed-set-less-is-refused", ONE, TWO, ONE, None),
    ("allowed-empty-set-written-clears", ONE, NONE, NONE, NONE),
    ("allowed-empty-set-with-one-written-is-refused", ONE, NONE, ONE, None),
    ("allowed-set-omitted-is-refused", ONE, ONE, NONE, None),
    ("nothing-allowed-omitted-puts-the-stored-back", ONE, None, NONE, ONE),
    ("nothing-allowed-omitted-and-none-stored-stays-none", NONE, None, NONE, NONE),
    ("nothing-allowed-the-stored-set-is-written-as-is", TWO, None, TWO, TWO),
    ("nothing-allowed-another-set-is-refused", ONE, None, OTHER, None),
    ("nothing-allowed-more-than-stored-is-refused", ONE, None, TWO, None),
    ("nothing-allowed-some-on-a-book-with-none-is-refused", NONE, None, ONE, None),
]


@pytest.mark.spec(
    "rp-workflow",
    "An assignable workflow gives its aggregates assignees",
    "a plain write cannot reassign",
)
@pytest.mark.parametrize(
    ("stored", "allowed", "written", "result"),
    [g[1:] for g in GUARD],
    ids=[g[0] for g in GUARD],
)
async def test_a_replace_changes_the_assignees_only_as_the_transaction_allows(
    guards, stored, allowed, written, result
):  # T3
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        await seeded(session, stored)
        if result is None:
            with pytest.raises(Forbidden, match="assignee"):
                await replace(session, a_book(written), allowing=allowed)
            assert await assignees_of(session) == stored, "a refusal stores nothing"
        else:
            await replace(session, a_book(written), allowing=allowed)
            assert await assignees_of(session) == result, "the assignees are as the rule says"


@pytest.mark.spec(
    "rp-workflow",
    "An assignable workflow gives its aggregates assignees",
    "a replace that omits the assignees keeps them",
)
async def test_a_replace_that_omits_the_assignees_keeps_the_rest_of_the_write(guards):  # T3
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        await seeded(session, ONE)
        await replace(session, a_book().model_copy(update={"label": "Dune II"}))
        stored = await UnitOfWork(session, toy_mapper()).get(type(a_book()), B)
        assert stored.label == "Dune II", "the rest of the write is applied"
        assert await assignees_of(session) == ONE, "and the assignees are kept"


async def test_an_allowance_is_for_one_book_only(guards):  # T3
    other = book_iri(2)
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        await add(session, a_book())
        await add(session, dune(other))
        version = await version_of(session, other)
        async with session.transaction() as t:
            t._allow_assignees(B, ONE)
            with pytest.raises(Forbidden, match="assignee"):
                await t.replace_graph(
                    other,
                    toy_mapper().to_triples(dune(other).model_copy(update={"assigned_to": [P1]})),
                    version,
                )
        assert await assignees_of(session, other) == NONE, "another book takes none"


@pytest.mark.spec(
    "rp-workflow", "An assignable workflow gives its aggregates assignees", confidence="medium"
)
async def test_a_transaction_that_has_ended_takes_no_allowance(guards):
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        async with session.transaction() as t:
            pass
        with pytest.raises(RuntimeError, match="ended"):
            t._allow_assignees(B, ONE)


# (id, written, result): the add rows of D-2
ADD = [
    ("a-new-book-has-no-assignee", NONE, NONE),
    ("an-add-naming-an-assignee-is-refused", ONE, None),
]


@pytest.mark.spec(
    "rp-workflow",
    "An assignable workflow gives its aggregates assignees",
    "a new book has no assignee",
)
@pytest.mark.parametrize(("written", "result"), [a[1:] for a in ADD], ids=[a[0] for a in ADD])
async def test_an_add_holds_no_assignee(guards, written, result):  # T2
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        if result is None:
            with pytest.raises(Forbidden, match="assignee"):
                await add(session, a_book(written))
            with pytest.raises(NotFound):
                await session.get_graph(B)
        else:
            await add(session, a_book(written))
            assert await assignees_of(session) == result, "the new book holds none"


async def test_an_add_names_no_assignee_even_when_the_transaction_allows_a_set(guards):  # T2
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        with pytest.raises(Forbidden, match="assignee"):
            async with session.transaction() as t:
                t._allow_assignees(B, ONE)
                await t.add_graph(B, toy_mapper().to_triples(a_book(ONE)))


def untyped(*assignees: str):
    """The triples of a root with no class: it follows no workflow, so its ``assigned_to`` is its own."""
    root = URIRef(B)
    return [
        (root, RDFS.label, Literal("an untyped root")),
        *((root, v.WORKFLOW_ASSIGNEES, URIRef(p)) for p in assignees),
    ]


# (id, held by the untyped root, written by the replace, refused)
TAKING = [
    ("takes-the-class-holding-assignees", ONE, NONE, True),
    ("takes-the-class-writing-assignees", NONE, ONE, True),
    ("takes-the-class-with-none-held-or-written", NONE, NONE, False),
]


@pytest.mark.parametrize(
    ("held", "written", "refused"), [t[1:] for t in TAKING], ids=[t[0] for t in TAKING]
)
async def test_a_root_of_no_workflow_class_takes_one_holding_and_writing_no_assignee(
    guards, held, written, refused
):  # T3, D-2 last row
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        await session.add_graph(B, untyped(*held))
        assert await assignees_of(session) == held, "the application's own assignees are written"
        version = await version_of(session, B)
        triples = toy_mapper().to_triples(a_book(written))
        assert (URIRef(B), RDF.type, URIRef(BOOK_CLASS)) in triples, (
            "the replace gives it the book class"
        )
        if refused:
            with pytest.raises(Forbidden, match="assignee"):
                await session.replace_graph(B, triples, version)
            assert await assignees_of(session) == held, "a refusal stores nothing"
        else:
            await session.replace_graph(B, triples, version)
            assert await assignees_of(session) == NONE, "the book holds none"


async def test_a_root_of_no_workflow_class_keeps_its_own_assignees(guards):  # D-2, last sentence
    async with fake_session(tenant_iri=TENANT, guards=guards) as session:
        await session.add_graph(B, untyped(P1))
        version = await version_of(session, B)
        await session.replace_graph(B, untyped(P1, P2), version)
        assert await assignees_of(session) == TWO, "an unguarded root writes what it says"


# -- Assignments (D-3, D-4): T4 to T11 and T13 ------------------------------------------------------


@pytest.fixture
def world(tmp_path):
    return write_world(tmp_path)


@pytest.fixture
async def open_session(world):
    """The session, over a store of its own, with the guard of the assignable workflow."""
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    guards = WriteGuards(toy_mapper(), generated_models(*MODULES), Listings(VIEW), world.workflows)
    async with fake_session(store, tenant_iri=TENANT, guards=guards) as session:
        yield session


async def recorded(session) -> list:
    """The ``Assignment`` activities that used B, as the provenance graph holds them."""
    return sorted(await session.outbox.activities(v.ASSIGNMENT, v.USED, URIRef(B)))


# (id, caller, stored, wanted, added, removed): an assignment that is allowed, and what it records (T4, T5)
ALLOWED = [
    ("an-editor-assigns-two-people", LIBRARIAN, NONE, TWO, TWO, NONE),
    ("an-editor-replaces-one-by-another", LIBRARIAN, ONE, OTHER, OTHER, ONE),
    ("an-editor-clears-the-assignees", LIBRARIAN, TWO, NONE, NONE, TWO),
    ("a-reviewer-takes-the-work", REVIEWER, ONE, frozenset({P1, RITA}), frozenset({RITA}), NONE),
    ("a-reviewer-drops-it-again", REVIEWER, frozenset({P1, RITA}), ONE, NONE, frozenset({RITA})),
]


@pytest.mark.spec(
    "rp-workflow",
    "Whoever may modify an aggregate sets its assignees; a mover takes it for itself",
    "an editor assigns two people",
)
@pytest.mark.spec(
    "rp-workflow",
    "Whoever may modify an aggregate sets its assignees; a mover takes it for itself",
    "a reviewer takes the work",
)
@pytest.mark.parametrize(
    ("who", "stored", "wanted", "added", "removed"),
    [a[1:] for a in ALLOWED],
    ids=[a[0] for a in ALLOWED],
)
async def test_an_allowed_assignment_stores_the_set_and_records_what_changed(
    world, open_session, who, stored, wanted, added, removed
):  # T4, T5
    session = open_session
    held_version = await in_review(world, session, stored)
    who_ = assigner(world, session, who)
    new = await who_.assign(B, sorted(wanted), if_version=held_version)
    assert new == await version_of(session, B), "the version returned is the stored one"
    assert new != held_version, "and it is a new one"
    assert await assignees_of(session) == wanted, "the book holds the set asked for"
    [record] = await who_.assignments(B)
    assert (record.assigned_principals, record.released_principals) == (
        sorted(added) or None,
        sorted(removed) or None,
    ), "the record names who was added and who was released"
    assert record.used_resource == B, "of the book"


@pytest.mark.spec(
    "rp-workflow",
    "Whoever may modify an aggregate sets its assignees; a mover takes it for itself",
    "an assignee drops finished work",
)
async def test_an_assignee_drops_itself_where_no_edge_leaves(world, open_session):  # T5
    session = open_session
    await add(session, a_book())
    lib = assigner(world, session, LIBRARIAN)
    await lib.transition(B, "in_review", if_version=await version_of(session, B))
    await lib.transition(B, "accepted", if_version=await version_of(session, B))
    await replace(session, a_book(frozenset({BOB})), allowing=frozenset({BOB}))
    reader = assigner(world, session, READER)  # no modify, no edge leaves accepted
    await reader.assign(B, [], if_version=await version_of(session, B))
    assert await assignees_of(session) == NONE, "the assignee dropped itself"


# (id, to, comment, stored, kept, released): the edge taken from in_review, and what it leaves (T5, T12)
EDGES = [
    ("clearing-edge-with-assignees", "accepted", None, TWO, NONE, sorted(TWO)),
    ("clearing-edge-without-assignees", "accepted", None, NONE, NONE, None),
    ("non-clearing-edge-with-assignees", "draft", "needs work", TWO, TWO, None),
]


@pytest.mark.spec(
    "rp-workflow", "An edge may clear the assignees", "acceptance releases the reviewer"
)
@pytest.mark.parametrize(
    ("to", "comment", "stored", "kept", "released"),
    [e[1:] for e in EDGES],
    ids=[e[0] for e in EDGES],
)
async def test_a_clearing_edge_releases_the_assignees_and_any_other_keeps_them(
    world, open_session, to, comment, stored, kept, released
):  # T5, T12
    session = open_session
    held_version = await in_review(world, session, stored)
    lib = assigner(world, session, LIBRARIAN)
    await lib.transition(B, to, if_version=held_version, comment=comment)
    assert await assignees_of(session) == kept, "the book holds the assignees the edge leaves"
    [record] = [r for r in await lib.transitions(B) if r.to_state_iri.endswith(to)]
    assert record.released_principals == released, "the record names who was released"


@pytest.mark.spec("rp-workflow", "An edge may clear the assignees", confidence="medium")
async def test_a_clearing_edge_overwrites_the_released_principals_of_a_given_command(
    world, open_session
):  # D-5
    session = open_session
    held_version = await in_review(world, session, ONE)
    command = Transition(id=new_activity_id(), used_resource=B, released_principals=[P2])
    await assigner(world, session, LIBRARIAN).transition(
        B, "accepted", if_version=held_version, command=command
    )
    [record] = [
        r
        for r in await assigner(world, session, LIBRARIAN).transitions(B)
        if r.to_state_iri.endswith("accepted")
    ]
    assert record.released_principals == [P1], "the computed principals replace the given ones"


# (id, caller, stored, wanted, error): refusals of D-3 steps 5 to 9 (T6, T8, T9)
REFUSED = [
    ("a-reviewer-assigns-someone-else", REVIEWER, ONE, TWO, Forbidden),
    ("a-reader-with-no-edge-role-takes-it", READER, NONE, frozenset({BOB}), Forbidden),
    ("a-reviewer-drops-someone-else", REVIEWER, TWO, ONE, Forbidden),
    ("a-principal-that-is-no-absolute-iri", LIBRARIAN, NONE, frozenset({OUTSIDER}), InvalidBody),
    ("an-added-principal-that-may-not-read", LIBRARIAN, NONE, frozenset({NOBODY}), InvalidBody),
    (
        "an-added-principal-unknown-to-the-reader",
        LIBRARIAN,
        ONE,
        frozenset({P1, NOBODY}),
        InvalidBody,
    ),
]


@pytest.mark.spec(
    "rp-workflow",
    "Whoever may modify an aggregate sets its assignees; a mover takes it for itself",
    "a reviewer cannot assign someone else",
)
@pytest.mark.parametrize(
    ("who", "stored", "wanted", "error"), [r[1:] for r in REFUSED], ids=[r[0] for r in REFUSED]
)
async def test_a_refused_assignment_changes_nothing_and_records_nothing(
    world, open_session, who, stored, wanted, error
):  # T6, T9
    session = open_session
    held_version = await in_review(world, session, stored)
    with pytest.raises(error):
        await assigner(world, session, who).assign(B, sorted(wanted), if_version=held_version)
    assert await assignees_of(session) == stored, "a refusal stores nothing"
    assert await recorded(session) == [], "and records nothing"
    assert await version_of(session, B) == held_version, "the version is the one held"


@pytest.mark.spec("rp-workflow", "An assignee may read the aggregate", "an outsider")
async def test_an_outsider_is_named_when_refused(world, open_session):  # T9
    session = open_session
    held_version = await in_review(world, session)
    with pytest.raises(InvalidBody, match=NOBODY):
        await assigner(world, session, LIBRARIAN).assign(B, [NOBODY], if_version=held_version)


@pytest.mark.spec("rp-workflow", "An assignee may read the aggregate")
async def test_an_assignee_may_be_added_only_by_a_wired_reader(world, open_session):  # D-4
    session = open_session
    held_version = await in_review(world, session)
    lib = assigner(world, session, LIBRARIAN, access_of=None)
    with pytest.raises(LookupError, match="access reader"):
        await lib.assign(B, [P1], if_version=held_version)
    await lib.assign(B, [], if_version=held_version)  # nothing added: no reader is needed
    # the caller adding itself needs no reader either
    rev = assigner(world, session, REVIEWER, access_of=None)
    await rev.assign(B, [RITA], if_version=await version_of(session, B))
    assert await assignees_of(session) == frozenset({RITA}), "the reviewer took the work"


@pytest.mark.spec(
    "rp-workflow",
    "Whoever may modify an aggregate sets its assignees; a mover takes it for itself",
    "a stale version",
)
async def test_a_stale_version_conflicts_before_every_other_refusal(world, open_session):  # T7
    session = open_session
    held_version = await in_review(world, session)
    reviewer = assigner(world, session, REVIEWER)
    for wanted in ([P1], [OUTSIDER], [NOBODY]):  # each would be refused for another reason
        with pytest.raises(Conflict):
            await reviewer.assign(B, wanted, if_version=held_version + "-old")
    assert await assignees_of(session) == NONE, "nothing was stored"


# (id, wanted, error): a workflow that is not assignable refuses a set and accepts the empty one (T8)
NOT_ASSIGNABLE = [("a-set-is-refused", [P1], InvalidBody), ("the-empty-set-is-accepted", [], None)]


@pytest.mark.spec(
    "rp-workflow",
    "Whoever may modify an aggregate sets its assignees; a mover takes it for itself",
    "a workflow that is not assignable",
)
@pytest.mark.parametrize(
    ("wanted", "error"), [n[1:] for n in NOT_ASSIGNABLE], ids=[n[0] for n in NOT_ASSIGNABLE]
)
async def test_a_workflow_that_is_not_assignable_refuses_a_set_and_takes_the_empty_one(
    world, open_session, wanted, error
):  # T8
    session = open_session
    await add(session, a_book())
    fixed = REVIEW.model_copy(update={"assignable": False})  # the toy's review is assignable (DD-9)
    lib = assigner(world, session, LIBRARIAN, workflow=Workflows([fixed], VIEW, world.rules))
    version_ = await version_of(session, B)
    if error is not None:
        with pytest.raises(error):
            await lib.assign(B, wanted, if_version=version_)
    else:
        assert await lib.assign(B, wanted, if_version=version_) == version_, "nothing to change"


@pytest.mark.spec(
    "rp-workflow", "Whoever may modify an aggregate sets its assignees; a mover takes it for itself"
)
async def test_a_book_under_no_workflow_refuses_every_assignment(
    world, open_session
):  # error matrix
    session = open_session
    await add(session, a_book())
    lib = assigner(world, session, LIBRARIAN, workflow=False)
    for wanted in ([], [P1]):
        with pytest.raises(InvalidBody, match="workflow"):
            await lib.assign(B, wanted, if_version=await version_of(session, B))


@pytest.mark.spec(
    "rp-workflow", "Whoever may modify an aggregate sets its assignees; a mover takes it for itself"
)
async def test_a_prohibition_of_modify_blocks_every_assignment_even_the_own(
    world, open_session
):  # T10
    session = open_session
    held_version = await in_review(world, session)
    bans = [ban(Action.MODIFY, TENANT, RITA)]
    reviewer = assigner(world, session, REVIEWER, bans=bans)
    with pytest.raises(Forbidden, match="modify"):
        await reviewer.assign(B, [RITA], if_version=held_version)
    assert await assignees_of(session) == NONE, "the reviewer did not take the work"


@pytest.mark.spec(
    "rp-workflow", "Whoever may modify an aggregate sets its assignees; a mover takes it for itself"
)
async def test_the_same_set_returns_the_version_held_and_records_nothing(
    world, open_session
):  # T11
    session = open_session
    held_version = await in_review(world, session, TWO)
    lib = assigner(world, session, LIBRARIAN)
    assert await lib.assign(B, sorted(TWO), if_version=held_version) == held_version, "held"
    assert await version_of(session, B) == held_version, "nothing was stored"
    assert await recorded(session) == [], "and no record was made"


@pytest.mark.spec(
    "rp-workflow", "Whoever may modify an aggregate sets its assignees; a mover takes it for itself"
)
async def test_an_assignment_is_refused_to_one_who_cannot_see_the_book(
    world, open_session
):  # step 2
    session = open_session
    held_version = await in_review(world, session)
    with pytest.raises(NotFound):
        await assigner(world, session, STRANGER).assign(B, [P1], if_version=held_version)


E1, E2 = "https://example.org/people/e1", "https://example.org/people/e2"  # two editors


def editor(world, session, principal: str) -> Collaboration:
    """A ``Collaboration`` for another librarian, ``principal``, over the same session."""
    return Collaboration(
        session,
        view=VIEW,
        policy=AccessPolicy.from_rules(world.rules),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(VIEW),
        workflows=world.workflows,
        caller=caller(principal=principal),
        access=access_held(role("librarian", who=principal)),
        access_of=reads,
    )


@pytest.mark.spec(
    "rp-workflow", "An assignee may read the aggregate", "a kept principal is not checked again"
)
async def test_a_kept_principal_who_lost_read_is_not_checked_again(world, open_session):  # T11
    session = open_session
    held_version = await in_review(world, session, frozenset({P1, NOBODY}))  # NOBODY may not read
    lib = assigner(world, session, LIBRARIAN)
    await lib.assign(B, [P1, NOBODY, P2], if_version=held_version)
    assert await assignees_of(session) == frozenset({P1, NOBODY, P2}), "only p2 was added"
    [record] = await lib.assignments(B)
    assert record.assigned_principals == [P2], "the record names the one added"
    assert record.released_principals is None, "and releases none"


@pytest.mark.spec(
    "rp-workflow", "Every assignment change is recorded as provenance", confidence="medium"
)
async def test_a_given_command_is_stored_with_the_computed_slots(world, open_session):  # T11
    session = open_session
    held_version = await in_review(world, session, ONE)
    command = Assignment(
        id=new_activity_id(),
        used_resource=book_iri(2),
        assigned_principals=[RITA],
        released_principals=[RITA],
    )
    await assigner(world, session, LIBRARIAN).assign(
        B, sorted(TWO), if_version=held_version, command=command
    )
    [record] = await assigner(world, session, LIBRARIAN).assignments(B)
    assert record.id == command.id, "the record is the command's"
    assert record.used_resource == B, "of the book, not the one given"
    assert record.assigned_principals == [P2], "with the principals added, as computed"
    assert record.released_principals is None, "and released, as computed"


@pytest.mark.spec(
    "rp-workflow",
    "Every assignment change is recorded as provenance",
    "the history of an assignment",
)
async def test_the_history_of_assignments_is_oldest_first_and_kept_after_a_delete(
    world,
):  # T13
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    guards = WriteGuards(toy_mapper(), generated_models(*MODULES), Listings(VIEW), world.workflows)
    async with (
        fake_session(store, tenant_iri=TENANT, guards=guards, principal=Principal(id=E1)) as one,
        fake_session(store, tenant_iri=TENANT, guards=guards, principal=Principal(id=E2)) as two,
    ):
        await history_of_two_agents(world, one, two)


async def history_of_two_agents(world, session, other) -> None:
    """e1 assigns p1, then e2 assigns p1 and p2; ``session`` is e1's, ``other`` e2's, over one store."""
    held_version = await in_review(world, session)
    lib = assigner(world, session, LIBRARIAN)
    second = await editor(world, session, E1).assign(B, [P1], if_version=held_version)
    await editor(world, other, E2).assign(B, [P1, P2], if_version=second)
    first, last = await lib.assignments(B)
    assert (first.assigned_principals, first.released_principals) == ([P1], None), "e1 added p1"
    assert (last.assigned_principals, last.released_principals) == ([P2], None), "e2 added p2"
    assert (first.was_associated_with, last.was_associated_with) == ([E1], [E2]), (
        "each by its agent"
    )
    assert first.used_resource == B, "of the book"
    assert (first.started_at_time, first.id) <= (last.started_at_time, last.id), "oldest first"
    await session.remove(B, await version_of(session, B))
    with pytest.raises(NotFound):
        await lib.assignments(B)
    assert len(await recorded(session)) == 2, "the records stay in the provenance graph"


# -- A service agent acts with at most its user's rights (enforcement-in-the-core DD-18) -------------

AGENT = "https://example.org/agents/a"
CEILING_SPEC = ("rp-access", "A service agent acts with at most its user's rights")
READ, MODIFY, ANNOTATE = Action.READ, Action.MODIFY, Action.ANNOTATE


def by_agent(world, session, who: str, actions: list[Action]) -> Collaboration:
    """A ``Collaboration`` for ``who`` acting through ``AGENT``, whose ceiling is ``actions``."""
    document = PolicyDocument(roles=[], agents=[AgentCeiling(agent=AGENT, actions=actions)])
    return Collaboration(
        session,
        view=VIEW,
        policy=AccessPolicy.from_document(document).with_rules(world.rules),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(VIEW),
        workflows=world.workflows,
        caller=caller(principal=PRINCIPAL_OF[who]).model_copy(update={"agent": AGENT}),
        access=access_for(who),
        access_of=reads,
    )


# (id, to, comment, ceiling, refused): the librarian's move from in_review, through an agent
MOVES = [
    ("read-only-ceiling-cannot-move", "accepted", None, [READ], True),
    ("modify-ceiling-moves", "accepted", None, [READ, MODIFY], False),
    ("comment-needs-annotate-in-the-ceiling", "draft", "needs work", [READ, MODIFY], True),
    (
        "modify-and-annotate-move-with-a-comment",
        "draft",
        "needs work",
        [READ, MODIFY, ANNOTATE],
        False,
    ),
]


@pytest.mark.spec(*CEILING_SPEC)
@pytest.mark.parametrize(
    ("to", "comment", "ceiling", "refused"), [m[1:] for m in MOVES], ids=[m[0] for m in MOVES]
)
async def test_a_move_by_an_agent_needs_modify_and_a_comment_annotate_in_its_ceiling(
    world, open_session, to, comment, ceiling, refused
):
    session = open_session
    held_version = await in_review(world, session)
    agent = by_agent(world, session, LIBRARIAN, ceiling)
    move = agent.transition(B, to, if_version=held_version, comment=comment)
    if refused:
        with pytest.raises(Forbidden, match="ceiling"):
            await move
        assert await version_of(session, B) == held_version, "a refused move stores nothing"
    else:
        await move
        assert await version_of(session, B) != held_version, "the move was stored"


# (id, who, stored, wanted, ceiling, refused): the changes of assignees through an agent
CHANGES = [
    ("read-only-ceiling-cannot-assign", LIBRARIAN, NONE, TWO, [READ], True),
    ("modify-ceiling-assigns", LIBRARIAN, NONE, TWO, [READ, MODIFY], False),
    ("read-only-ceiling-cannot-take-the-work", REVIEWER, ONE, frozenset({P1, RITA}), [READ], True),
    ("modify-ceiling-takes-the-work", REVIEWER, ONE, frozenset({P1, RITA}), [READ, MODIFY], False),
    ("read-only-ceiling-cannot-drop-oneself", REVIEWER, frozenset({P1, RITA}), ONE, [READ], True),
    ("modify-ceiling-drops-oneself", REVIEWER, frozenset({P1, RITA}), ONE, [READ, MODIFY], False),
]


@pytest.mark.spec(*CEILING_SPEC)
@pytest.mark.parametrize(
    ("who", "stored", "wanted", "ceiling", "refused"),
    [c[1:] for c in CHANGES],
    ids=[c[0] for c in CHANGES],
)
async def test_a_change_of_assignees_by_an_agent_needs_modify_in_its_ceiling(
    world, open_session, who, stored, wanted, ceiling, refused
):
    session = open_session
    held_version = await in_review(world, session, stored)
    change = by_agent(world, session, who, ceiling).assign(
        B, sorted(wanted), if_version=held_version
    )
    if refused:
        with pytest.raises(Forbidden, match="ceiling"):
            await change
        assert await assignees_of(session) == stored, "a refused change stores nothing"
    else:
        await change
        assert await assignees_of(session) == wanted, "the change was stored"


# -- Take and drop (collaboration-for-clients D-1) ---------------------------------------------------

TAKE_SPEC = ("rp-workflow", "A caller takes or drops an aggregate in one request")
WITH_RITA = frozenset({P1, RITA})

# (id, take, who, stored, result, written): the set the caller leaves, and whether a version was stored
TAKES = [
    ("take-adds-the-caller", True, REVIEWER, ONE, WITH_RITA, True),
    ("take-twice-writes-once", True, REVIEWER, WITH_RITA, WITH_RITA, False),
    ("drop-removes-the-caller", False, REVIEWER, WITH_RITA, ONE, True),
    ("drop-when-absent-writes-nothing", False, REVIEWER, ONE, ONE, False),
]


@pytest.mark.spec(*TAKE_SPEC, "take work without reading the set")
@pytest.mark.spec(*TAKE_SPEC, "taking twice writes once")
@pytest.mark.spec(*TAKE_SPEC, "drop work without reading the set")
@pytest.mark.parametrize(
    ("take", "who", "stored", "result", "written"),
    [t[1:] for t in TAKES],
    ids=[t[0] for t in TAKES],
)
async def test_take_and_drop_change_only_the_callers_own_place_in_the_set(
    world, open_session, take, who, stored, result, written
):
    session = open_session
    held_version = await in_review(world, session, stored)
    member = assigner(world, session, who)
    new = await (member.take(B) if take else member.drop(B))
    assert await assignees_of(session) == result, "the set holds the caller as asked"
    assert (new != held_version) is written, "a version is stored only for a change"
    assert new == await version_of(session, B), "the version returned is the stored one"
    assert len(await member.assignments(B)) == int(written), "one record for a change, none else"


async def lose_races(session, losing: set[int]) -> None:
    """Let another writer add an assignee just before the ``n``th read of the book, for each ``n`` in ``losing``."""
    original = session.stored_graph
    reads_made = 0

    async def racing(iri: str):
        nonlocal reads_made
        reads_made += 1
        if reads_made in losing:
            others = await assignees_of(session)
            rival = frozenset({f"https://example.org/people/rival{reads_made}"})
            await replace(session, a_book(others | rival), allowing=others | rival)
        return await original(iri)

    session.stored_graph = racing  # X2: an interleaved write no port can be made to produce on cue


@pytest.mark.spec(*TAKE_SPEC, "a write between the read and the store")
async def test_a_take_that_lost_a_race_reads_again_and_stores_once_more(world, open_session):
    session = open_session
    await in_review(world, session, ONE)
    await lose_races(
        session, {2}
    )  # change_self reads (1); the rival writes before assign reads (2)
    await assigner(world, session, REVIEWER).take(B)
    held = await assignees_of(session)
    assert RITA in held, "the caller joined the set it found the second time"
    assert P1 in held, "and the assignee already there stayed"
    assert any(p.endswith("rival2") for p in held), "and the rival's addition was kept"


@pytest.mark.spec(*TAKE_SPEC, "a write between the read and the store")
async def test_two_lost_races_in_a_row_are_a_conflict(world, open_session):
    session = open_session
    await in_review(world, session, ONE)
    await lose_races(session, {2, 4})
    with pytest.raises(Conflict):
        await assigner(world, session, REVIEWER).take(B)
    assert RITA not in await assignees_of(session), "nothing of the caller was stored"


@pytest.mark.spec(*TAKE_SPEC, "a caller who may not be assigned")
@pytest.mark.parametrize(
    ("take", "who", "stored", "error", "bans"),
    [
        (True, READER, ONE, Forbidden, None),
        (False, REVIEWER, WITH_RITA, Forbidden, [ban(Action.MODIFY, TENANT, RITA)]),
        (True, STRANGER, ONE, NotFound, None),
    ],
    ids=["a-reader-with-no-edge-role-may-not-take", "a-prohibited-modify-refuses-a-drop", "unseen"],
)
async def test_take_and_drop_are_refused_as_assign_refuses(
    world, open_session, take, who, stored, error, bans
):
    session = open_session
    held_version = await in_review(world, session, stored)
    member = assigner(world, session, who, bans=bans)
    with pytest.raises(error):
        await (member.take(B) if take else member.drop(B))
    assert await version_of(session, B) == held_version, "nothing was stored"
