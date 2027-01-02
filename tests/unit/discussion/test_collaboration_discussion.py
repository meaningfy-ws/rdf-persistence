"""Collaboration.comment and .thread: remarks on an aggregate, who sees them, what a delete takes (PD-12 to PD-15, #81).

The toy library has the roles ``librarian`` and ``reader``; this file adds ``commenter`` (read and
annotate). Ada is a librarian and a commenter, bob a reader and a commenter, unless a test says otherwise.
"Another writer" is a second session on the same fake store, made to act at a stated moment by
wrapping one operation of the store (``before``).
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from rdflib import RDF, Literal, URIRef

from rdf_persistence import Action, generated_models
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.services.aggregate_validators import DeleteValidators
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.exceptions import (
    Conflict,
    Forbidden,
    InvalidBody,
    InvalidIri,
    NotFound,
    UnknownRole,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.discussion.domain.generated.rp_discussion import (
    Anchor,
    Comment,
    Motivation,
    PostComment,
    PostReply,
    TextPositionSelector,
    TextQuoteSelector,
)
from rdf_persistence.discussion.services.discussion import dependent_records
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore, fake_session
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.fixtures.library.domain.generated.books import Book
from tests.toy import (
    ADA,
    BOB,
    MODULES,
    ROLES,
    TENANT,
    TOY_SCHEMA,
    ban,
    book_iri,
    caller,
    direct,
    dune,
    graph_of,
    held,
    role,
    shelf,
    shelf_iri,
    toy_mapper,
)
from tests.unit.activity_helpers import stored_graph, stored_records
from tests.unit.collaboration.collaboration_data import OA, RP, annotation, has_entry

pytestmark = pytest.mark.spec("rp-discussion", "A comment can be posted on any aggregate")

B1, B2, B3 = (book_iri(n) for n in (1, 2, 3))
S1 = shelf_iri(1)
VIEW = load_schema(TOY_SCHEMA)
T0 = datetime(2026, 11, 14, 9, tzinfo=UTC)
PROVENANCE = URIRef(DEFAULT_IRIS.provenance(TENANT))
NEW_ACTIVITY = "urn:uuid:5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c0aa"


@pytest.fixture(scope="module")
def rules(tmp_path_factory: pytest.TempPathFactory) -> AccessRules:
    path = tmp_path_factory.mktemp("roles") / "roles.yaml"
    path.write_text(
        ROLES.read_text()
        + "- {role: commenter, level: tenant, actions: [read, annotate]}\n"
        + "- {role: proofreader, level: aggregate, actions: [read]}\n"
    )
    return AccessRules(load_role_definitions(path))


@pytest.fixture
def now() -> dict[str, datetime]:
    """The time the session's clock tells; a test moves it."""
    return {"t": T0}


@pytest.fixture
async def store() -> FakeStore:
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    return fake


@asynccontextmanager
async def opened_session(store: FakeStore, now: dict[str, datetime]) -> AsyncIterator[Session]:
    """A session the way the kit opens one: write guards, and a remove that drops the comments."""
    listings = Listings(VIEW)
    async with fake_session(
        store,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        clock=lambda: now["t"],
        listings=listings,
        guards=WriteGuards(toy_mapper(), generated_models(*MODULES), listings),
        dependent_records=dependent_records(VIEW),
    ) as opened:
        yield opened


@pytest.fixture
async def session(store: FakeStore, now: dict[str, datetime]) -> AsyncIterator[Session]:
    async with opened_session(store, now) as opened:
        yield opened


def collab(rules: AccessRules, session: Session, who: str, **access) -> Collaboration:
    return Collaboration(
        session,
        view=VIEW,
        policy=AccessPolicy.from_rules(rules),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(VIEW),
        caller=caller(*access.get("roles", ()), principal=who),
        access=held(*access.get("grants", ()), bans=access.get("bans")),
    )


@pytest.fixture
def ada(rules, session) -> Collaboration:
    return collab(rules, session, ADA, grants=[role("librarian"), role("commenter")])


@pytest.fixture
def bob(rules, session) -> Collaboration:
    return collab(rules, session, BOB, grants=[role("reader", who=BOB), role("commenter", who=BOB)])


async def put(session: Session, model: Book) -> None:
    await session.add_graph(model.id, toy_mapper().to_triples(model))


@pytest.fixture
async def books(session: Session) -> None:
    for iri in (B1, B2, B3):
        await put(session, dune(iri, chapters=1))


async def version(session: Session, iri: str) -> str:
    return (await session.get_graph(iri))[2]


async def comments_on(session: Session, iri: str) -> list[str]:
    return sorted(await session.graphs_with(v.HAS_TARGET, URIRef(iri)))


def before(store: FakeStore, operation: str, action, when: str = "") -> None:
    """Await ``action()`` once, just before the next call of ``operation`` whose text holds ``when``."""
    original = getattr(store, operation)
    done = False

    async def wrapped(dataset, text):
        nonlocal done
        if not done and when in text:
            done = True
            await action()
        return await original(dataset, text)

    setattr(store, operation, wrapped)


@pytest.mark.spec("rp-access", "Commenting is its own action", "a reviewer role")
async def test_a_reviewer_comments_but_may_not_modify(rules, session, books):  # TC-49
    who = collab(rules, session, BOB, grants=[role("commenter", who=BOB)])
    stored = await who.comment(B1, "see chapter 3")
    assert stored in await comments_on(session, B1), "the comment is stored"
    with pytest.raises(Forbidden):
        rules.require(caller(principal=BOB), held(role("commenter", who=BOB)), B1, Action.MODIFY)


@pytest.mark.spec(
    "rp-discussion", "A comment can be posted on any aggregate", "a reader who may annotate"
)
async def test_a_comment_leaves_the_target_untouched_and_is_tracked(
    session, ada, books, now
):  # TC-50
    before_version = await version(session, B1)
    now["t"] = T0 + timedelta(minutes=5)
    c = await ada.comment(B1, "nice", references=[B2])
    assert await version(session, B1) == before_version, "b1 is not written"
    [stored] = await ada.thread(B1)
    assert stored.id == c, "the thread holds the comment that was posted"
    assert stored.body_value == "nice", "with its text"
    assert stored.has_target == B1, "on the aggregate it was posted on"
    assert stored.motivated_by == Motivation.COMMENTING, "a first comment is a comment, not a reply"
    assert stored.comment_references == [B2], "with its references"
    assert stored.creator == ADA, "the session's principal is the author"
    assert stored.created == now["t"], "and the session's clock the time"


@pytest.mark.spec(
    "rp-discussion", "A comment can be posted on any aggregate", "no annotate permission"
)
async def test_a_reader_may_not_comment_and_nothing_is_stored(rules, session, books):  # TC-51
    reader = collab(rules, session, BOB, grants=[role("reader", who=BOB)])
    with pytest.raises(Forbidden):
        await reader.comment(B1, "hello")
    assert await comments_on(session, B1) == [], "no comment graph was written"


@pytest.mark.spec("rp-messages", "Every commit records one activity with its PROV events")
async def test_a_comment_is_recorded_as_a_post_comment(ada, books, store):  # TC-90
    comment = await ada.comment(B1, "hi")

    graph = await stored_records(store, PROVENANCE)
    [post] = graph.subjects(RDF.type, v.POST_COMMENT)
    assert set(graph.objects(post, RDF.type)) == {v.POST_COMMENT, v.ACTIVITY}, (
        "also a prov:Activity"
    )
    assert list(graph.objects(post, v.USED)) == [URIRef(B1)], "it used the aggregate"
    [generation] = graph.objects(post, v.HAS_GENERATION)
    assert list(graph.objects(generation, v.ENTITY)) == [URIRef(comment)], (
        "it generated the comment"
    )
    assert list(graph.objects(post, v.HAS_INVALIDATION)) == [], "and invalidated nothing"
    assert Literal("hi") not in set(graph.objects()), "the text stays in the comment"


@pytest.mark.spec("rp-messages", "Every commit records one activity with its PROV events")
async def test_a_reply_is_recorded_as_a_post_reply(ada, books, store):  # TC-91
    first = await ada.comment(B1, "hi")
    reply = await ada.comment(B1, "hello", reply_to=first)

    graph = await stored_records(store, PROVENANCE)
    [post] = graph.subjects(RDF.type, v.POST_REPLY)
    assert set(graph.objects(post, RDF.type)) == {v.POST_REPLY, v.POST_COMMENT, v.ACTIVITY}, (
        "the reply is typed as a reply, a comment and an activity"
    )
    assert list(graph.objects(post, v.REPLIES_TO)) == [URIRef(first)], "it names the comment"
    [generation] = graph.objects(post, v.HAS_GENERATION)
    assert list(graph.objects(generation, v.ENTITY)) == [URIRef(reply)], "and generated the reply"
    assert len(list(graph.subjects(RDF.type, v.POST_COMMENT))) == 2, "a reply is a post too"


@pytest.mark.spec("rp-messages", confidence="medium")
async def test_a_given_command_is_stored_with_the_target_it_is_for(ada, books, store):
    forged = PostComment(id=NEW_ACTIVITY, used_resource=B2, body_value="not stored")

    await ada.comment(B1, "hi", command=forged)

    graph = await stored_records(store, PROVENANCE)
    assert list(graph.objects(URIRef(NEW_ACTIVITY), v.USED)) == [URIRef(B1)], (
        "the target is the one commented on, whatever the command said"
    )


@pytest.mark.spec("rp-messages", confidence="medium")
async def test_a_reply_command_without_a_parent_is_refused_and_nothing_is_stored(
    ada, books, store
):  # D-11 f
    before = await stored_records(store, PROVENANCE)
    forged = PostReply(id=NEW_ACTIVITY, used_resource=B1, replies_to=B2)

    with pytest.raises(InvalidBody, match="reply"):
        await ada.comment(B1, "hi", command=forged)

    assert len(await stored_records(store, PROVENANCE)) == len(before), "nothing was stored"
    assert await ada.thread(B1) == [], "no comment"


@pytest.mark.spec("rp-messages", confidence="medium")
async def test_a_comment_command_for_a_reply_is_refused(ada, books):  # D-11 f
    first = await ada.comment(B1, "hi")
    plain = PostComment(id=NEW_ACTIVITY, used_resource=B1)

    with pytest.raises(InvalidBody, match="reply"):
        await ada.comment(B1, "hello", reply_to=first, command=plain)

    assert [c.id for c in await ada.thread(B1)] == [first], "no reply was stored"


@pytest.mark.spec(
    "rp-discussion",
    "A thread shows only what the caller's roles may see",
    "an audience the caller is not in",
)
async def test_a_comment_with_an_audience_is_seen_by_those_in_it_only(ada, bob, books):  # TC-52
    c = await ada.comment(B1, "for librarians", audience=["librarian"])
    assert await bob.thread(B1) == [], "a reader is not in the audience"
    assert [x.id for x in await ada.thread(B1)] == [c], "a librarian is"


async def test_a_reply_names_its_parent_and_is_a_reply(ada, bob, books, now):  # TC-53
    c2 = await bob.comment(B1, "nice")
    now["t"] += timedelta(minutes=1)
    c3 = await ada.comment(B1, "thanks", reply_to=c2)
    parent, reply = await bob.thread(B1)
    assert parent.id == c2, "the older comment comes first"
    assert reply.id == c3, "its reply after it"
    assert reply.replies_to == c2, "the reply names its parent"
    assert reply.motivated_by == Motivation.REPLYING, "and says it replies"
    assert reply.has_target == B1, "a reply targets the aggregate, not the comment"
    assert parent.replies_to is None, "the parent names none"


@pytest.mark.spec("rp-discussion", "A thread shows only what the caller's roles may see")
async def test_a_reply_under_a_hidden_parent_is_hidden_too(ada, bob, books, now):  # TC-54
    hidden = await ada.comment(B1, "librarians only", audience=["librarian"])
    now["t"] += timedelta(minutes=1)
    open_reply = await ada.comment(B1, "and a reply", reply_to=hidden)
    assert await bob.thread(B1) == [], "the reply is hidden with its parent, audience or not"
    assert [c.id for c in await ada.thread(B1)] == [hidden, open_reply], "a librarian sees both"


@pytest.mark.parametrize("reply_to", ["another aggregate", "missing", "hidden"])
async def test_a_reply_to_a_comment_not_in_the_thread_is_not_found(
    reply_to, ada, bob, books
):  # TC-55
    elsewhere = await ada.comment(B2, "on b2")
    hidden = await ada.comment(B1, "librarians only", audience=["librarian"])
    target = {
        "another aggregate": elsewhere,
        "missing": f"{TENANT}/rp-comments/{UUID(int=99)}",
        "hidden": hidden,
    }[reply_to]
    with pytest.raises(NotFound):
        await bob.comment(B1, "reply", reply_to=target)


@pytest.mark.parametrize(
    ("what", "error"),
    [
        ({"text": "  \n"}, InvalidBody),
        ({"audience": ["nobody"]}, UnknownRole),
        ({"audience": ["admin"]}, UnknownRole),
        ({"references": ["https://elsewhere.org/x"]}, InvalidIri),
    ],
    ids=[
        "blank text",
        "undefined audience role",
        "system-level audience role",  # #977: no tenant grants it
        "reference outside the tenant",
    ],
)
async def test_a_comment_that_is_not_valid_is_refused_and_nothing_is_stored(
    what, error, session, ada, books
):  # TC-56
    with pytest.raises(error):
        await ada.comment(B1, **{"text": "fine", **what})
    assert await comments_on(session, B1) == [], "nothing was stored"


async def test_there_is_no_comment_on_a_comment_or_on_the_tenant(ada, books):  # TC-57
    c2 = await ada.comment(B1, "a comment")
    for target in (c2, TENANT):
        with pytest.raises(InvalidIri):
            await ada.comment(target, "no")


ASKED = {
    "history": lambda who, iri: who.history(iri),
    "transitions": lambda who, iri: who.transitions(iri),
    "comment": lambda who, iri: who.comment(iri, "a remark on it"),
}


@pytest.mark.spec(
    "rp-discussion",
    "A comment asked for by its IRI follows its thread",
    "a comment asked for by its IRI",
)
@pytest.mark.parametrize("asked", ASKED.values(), ids=ASKED)
@pytest.mark.parametrize("typed", [v.ANNOTATION, URIRef("http://a.example/Note")])
async def test_a_comment_a_thread_does_not_show_the_caller_is_not_found_as_one_never_stored(
    session, ada, bob, books, asked, typed
):
    limited = await ada.comment(B1, "for librarians", audience=["librarian"])
    below = await ada.comment(B1, "a reply for all", reply_to=limited)
    if typed != v.ANNOTATION:  # the class is known by none: a comment by what it says
        for iri in (limited, below):
            graph, named, held_version = await session.stored_graph(iri)
            graph.remove((named, None, None))  # the tracking statements are the session's
            graph.set((URIRef(iri), RDF.type, typed))
            await session.replace_graph(iri, list(graph), held_version)
    with pytest.raises(NotFound) as absent:
        await asked(bob, book_iri(9))
    for iri in (limited, below):
        with pytest.raises(NotFound) as refused:
            await asked(bob, iri)
        assert str(refused.value) == str(absent.value).replace(book_iri(9), iri)


@pytest.mark.spec(
    "rp-discussion",
    "A comment asked for by its IRI follows its thread",
    "a comment asked for by its IRI",
)
async def test_a_comment_a_thread_shows_the_caller_answers_for_its_iri(ada, bob, books):
    limited = await ada.comment(B1, "for librarians", audience=["librarian"])
    for_all = await ada.comment(B1, "for all")
    for who, iri in ((ada, limited), (ada, for_all), (bob, for_all)):
        assert len((await who.history(iri)).history_activities) == 1, "its post"
        assert await who.transitions(iri) == []
        with pytest.raises(InvalidIri, match="takes no comment"):
            await who.comment(iri, "a remark on it")


PAGE = "https://pages.example/1"


async def annotated(session: Session, target: str, *more: tuple) -> str:
    """The IRI of an ``oa:Annotation`` on ``target`` that the application stored itself."""
    iri = str(DEFAULT_IRIS.mint_aggregate(TENANT, "remark", "remarks"))
    said = annotation(
        iri,
        (v.HAS_TARGET, URIRef(target)),
        (OA.bodyValue, Literal("noted")),
        (OA.motivatedBy, OA.commenting),
        *more,
    )
    await session.add_graph(iri, said)
    return iri


@pytest.mark.spec(
    "rp-discussion",
    "A comment asked for by its IRI follows its thread",
    "an annotation on what is no aggregate of the tenant",
)
async def test_an_annotation_on_what_is_no_aggregate_answers_every_reader(session, ada, bob, books):
    iri = await annotated(session, PAGE)
    for who in (ada, bob):
        assert len((await who.history(iri)).history_activities) == 1, "its add"
        assert await who.transitions(iri) == []
        with pytest.raises(InvalidIri, match="takes no comment"):
            await who.comment(iri, "a remark on it")


@pytest.mark.spec(
    "rp-discussion",
    "A comment asked for by its IRI follows its thread",
    "a comment asked for by its IRI",
)
@pytest.mark.parametrize("asked", ASKED.values(), ids=ASKED)
async def test_an_annotation_no_thread_can_show_is_not_found(session, ada, bob, books, asked):
    elsewhere = await ada.comment(B2, "on another book")
    refused = {
        "for librarians": await annotated(session, PAGE, (RP.audience, Literal("librarian"))),
        "a reply": await annotated(session, PAGE, (v.REPLIES_TO, URIRef(elsewhere))),
        "on a passage of a book": await annotated(session, f"{B1}#page=2"),
        "on a part of one not stored": await annotated(session, f"{book_iri(9)}/parts/1"),
        "a reply to a comment on another book": await annotated(
            session, B1, (v.REPLIES_TO, URIRef(elsewhere))
        ),
    }
    for case, iri in refused.items():
        with pytest.raises(NotFound):
            await asked(bob, iri)
            pytest.fail(case)


@pytest.mark.spec(
    "rp-discussion",
    "A comment asked for by its IRI follows its thread",
    "a comment asked for by its IRI",
)
@pytest.mark.parametrize("asked", ASKED.values(), ids=ASKED)
@pytest.mark.parametrize("target", [B1, book_iri(9)], ids=["stored", "not stored"])
async def test_an_annotation_on_a_book_the_caller_may_not_read_is_not_found(
    rules, session, books, asked, target
):
    iri = await annotated(session, target)
    denied = [ban(Action.READ, graph_of(target), who=BOB)]
    who = collab(rules, session, BOB, grants=[role("commenter", who=BOB)], bans=denied)
    with pytest.raises(NotFound):
        await asked(who, iri)


async def test_a_reference_is_checked_for_its_shape_and_not_for_existence(ada, books):
    """Pinned (PD-30 item 10): an IRI the policy mints, of an aggregate never stored, is accepted and kept."""
    never_stored = book_iri(99)
    await ada.comment(B1, "see a book not written yet", references=[never_stored])
    [found] = await ada.thread(B1)
    assert found.comment_references == [never_stored], "the reference is stored as given"


@pytest.mark.spec(
    "rp-discussion", "Comments are found through what they reference", confidence="medium"
)
async def test_removing_a_comment_keeps_its_replies_stored_and_hidden(session, ada, books):
    """Pinned (PD-30 item 10): a remove through a session takes the comments on its target, not the replies."""
    parent = await ada.comment(B1, "the parent")
    reply = await ada.comment(B1, "the reply", reply_to=parent)
    await session.remove(parent, await version(session, parent))
    assert [str(h.head_iri) for h in await session.heads([reply])] == [reply], "the reply is stored"
    assert await ada.thread(B1) == [], "but its parent is gone, so no thread shows it"


async def test_an_annotation_the_application_wrote_takes_a_comment_but_a_comment_does_not(
    session, ada, books
):
    """PD-30 item 7: only what decodes as a toolkit comment refuses one; the workflow records add to that."""
    theirs = (
        f"{TENANT}/rp-comments/{UUID(int=7)}"  # typed oa:Annotation, with no text and no motivation
    )
    await session.add_graph(theirs, [(URIRef(theirs), RDF.type, v.ANNOTATION)])
    c = await ada.comment(theirs, "a remark on an annotation")
    assert [x.id for x in await ada.thread(theirs)] == [c], (
        "the application's annotation has a thread"
    )
    with pytest.raises(InvalidIri, match="comment"):
        await ada.comment(c, "a remark on a comment")


@pytest.mark.spec("rp-discussion", "A comment can be posted on any aggregate", confidence="medium")
async def test_a_comment_on_a_missing_aggregate_is_not_found(ada, books):
    with pytest.raises(NotFound):
        await ada.comment(book_iri(9), "no one there")


@pytest.mark.spec(
    "rp-discussion",
    "Comments are found through what they reference",
    "a comment that mentions another book",
)
async def test_a_comment_that_references_an_aggregate_is_one_of_its_referrers(ada, books):  # TC-58
    c = await ada.comment(B1, "see b2", references=[B2])
    [found] = (await ada.referrers(B2)).referrers or []
    assert found.referrer == c, "the referrer is the comment"
    assert found.referrer_class == "ReviewComment", "of the toy's extension of Comment"
    assert found.referrer_slot == "comment_references", "by the slot of its references"


@pytest.mark.spec(
    "rp-reverse-references", "Referrers the caller may not read are counted, not listed"
)
async def test_a_comment_outside_the_audience_is_counted_and_not_named(ada, bob, books):  # TC-59
    await ada.comment(B1, "see b2", audience=["librarian"], references=[B2])
    found = await bob.referrers(B2)
    assert found.referrers is None, "a reader is not in the audience, so nothing is named"
    assert found.hidden_count == 1, "but the comment is counted"


@pytest.mark.spec(
    "rp-reverse-references", "Referrers the caller may not read are counted, not listed"
)
async def test_a_comment_on_an_aggregate_the_caller_may_not_read_is_counted_and_not_named(
    rules, session, ada, books
):  # TC-59a
    c = await ada.comment(B2, "see b1", references=[B1])
    bob = collab(
        rules,
        session,
        BOB,
        grants=[role("reader", who=BOB)],
        bans=[ban(Action.READ, graph_of(B2), BOB)],
    )
    found = await bob.referrers(B1)
    assert found.referrers is None, f"{c} is not listed"
    assert found.hidden_count == 1, "but it is counted"


@pytest.mark.spec(
    "rp-reverse-references", "Referrers the caller may not read are counted, not listed"
)
async def test_the_replies_to_a_hidden_comment_are_counted_and_not_named(ada, bob, books):
    """PD-30 item 2: a reply refers to its parent by ``replies_to``, and is judged as a comment too."""
    hidden = await ada.comment(B1, "for librarians", audience=["librarian"])
    await ada.comment(B1, "a reply with no audience of its own", reply_to=hidden)
    found = await bob.referrers(hidden)
    assert found.referrers is None, "the reply is under a parent that bob does not see"
    assert found.hidden_count == 1, "and it is counted"


@pytest.mark.spec(
    "rp-reverse-references", "Referrers the caller may not read are counted, not listed"
)
async def test_a_comment_the_caller_sees_in_the_thread_is_listed_without_the_right_to_read_it(
    rules, session, ada, books
):
    """PD-30 item 2: the thread's rule alone decides for a comment, not the read right on its own IRI."""
    c = await ada.comment(B1, "see b2", references=[B2])
    limited = collab(
        rules,
        session,
        BOB,
        grants=[direct(Action.READ, graph_of(B1), BOB), direct(Action.READ, graph_of(B2), BOB)],
    )
    assert [x.id for x in await limited.thread(B1)] == [c], "the caller sees c in b1's thread"
    assert not rules.may(
        caller(principal=BOB), held(direct(Action.READ, graph_of(B1), BOB)), c, Action.READ
    ), "yet it holds no right on the comment's own IRI"
    found = await limited.referrers(B2)
    assert [r.referrer for r in found.referrers or []] == [c], "so c is a listed referrer of b2"
    assert found.hidden_count == 0, "and not a hidden one"


@pytest.mark.spec(
    "rp-discussion", "A thread shows only what the caller's roles may see", confidence="medium"
)
async def test_a_comment_removed_between_the_rows_and_the_comments_breaks_no_read(
    store, session, ada, books
):
    gone = await ada.comment(B1, "see b2", references=[B2])
    kept = await ada.comment(B3, "see b2 too", references=[B2])

    async def remove() -> None:
        await session.remove(gone, await version(session, gone))

    before(store, "query", remove, when="SELECT DISTINCT ?root")  # the read of the comments
    found = await ada.referrers(B2)
    assert kept in [r.referrer for r in found.referrers or []], "the comment that stayed is listed"


@pytest.mark.spec("rp-reverse-references", "A session lists the referrers of a resource")
async def test_the_comments_on_an_aggregate_are_not_its_referrers(session, ada, books):  # TC-60
    await ada.comment(B1, "one")
    await ada.comment(B1, "two", references=[B3])
    await put(session, dune(book_iri(4), chapters=1).model_copy(update={"sequel_of": B1}))
    found = await ada.referrers(B1)
    assert [r.referrer for r in found.referrers or []] == [book_iri(4)], "only the sequel"
    assert found.hidden_count == 0, "and no comment is a hidden referrer"


@pytest.mark.spec(
    "rp-discussion", "Comments are found through what they reference", "deleting the target"
)
async def test_removing_an_aggregate_removes_the_comments_on_it_and_keeps_the_others(
    store, session, ada, books
):  # TC-61
    on_b1 = await ada.comment(B1, "see b2", references=[B2])
    on_b2 = await ada.comment(B2, "about b2")
    await session.remove(B2, await version(session, B2))
    assert await session.heads([on_b2]) == [], "the comment on b2 is gone"
    assert not await has_entry(store, on_b2), "with its registry entry"
    assert [h.head_iri for h in await session.heads([on_b1])] == [on_b1], "the other stays"


@pytest.mark.spec("rp-service-api", "A consumer refuses the delete of a root")
async def test_removing_a_commented_root_runs_its_delete_rule_once_and_none_for_its_comments(
    rules, store, now
):  # TC-9, E18, D-8
    ran: list[str] = []

    def watch(old: Book, who: Principal, reader: AggregateReader) -> None:
        ran.append(old.id)

    listings = Listings(VIEW)
    guards = WriteGuards(
        toy_mapper(),
        generated_models(*MODULES),
        listings,
        delete_validators=DeleteValidators(VIEW, {"Book": [watch]}, TOY_SCHEMA.parent),
    )
    async with fake_session(
        store,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        clock=lambda: now["t"],
        listings=listings,
        guards=guards,
        dependent_records=dependent_records(VIEW),
    ) as session:
        await put(session, dune(B1, chapters=1))
        on_b1 = await collab(rules, session, ADA, grants=[role("commenter")]).comment(B1, "on b1")
        await session.remove(B1, await version(session, B1))
        assert await session.heads([on_b1]) == [], "the comment went with its target"
    assert ran == [B1], "the book's rule ran once, and no rule ran for the comment record"


@pytest.mark.spec("rp-discussion", "Comments are found through what they reference")
async def test_a_cascade_removes_the_comments_on_its_members(session, ada, books):  # D-7 item 4
    await put(session, shelf(S1).model_copy(update={"has_part": [B1]}))
    on_member = await ada.comment(B1, "on a member")
    on_other = await ada.comment(B2, "on a book that stays")
    await ada.delete_cascade(S1, await version(session, S1))
    assert await session.heads([on_member]) == [], "the member's comment went with it"
    kept = [h.head_iri for h in await session.heads([on_other])]
    assert kept == [on_other], "the comment on the book that stays is untouched"


@pytest.mark.spec("rp-discussion", "Comments are found through what they reference")
async def test_a_reference_to_a_removed_aggregate_stays(session, ada, books):
    c = await ada.comment(B1, "see b2", references=[B2])
    await session.remove(B2, await version(session, B2))
    assert [x.id for x in await ada.thread(B1)] == [c], "the comment keeps its dangling reference"


async def test_a_comment_races_the_removal_of_its_target_and_loses(
    store, session, ada, books
):  # TC-62
    async def gone() -> None:
        async with fake_session(store, tenant_iri=TENANT) as other:
            await other.remove(B1, await version(other, B1))

    before(store, "update", gone)
    with pytest.raises(Conflict) as refused:
        await ada.comment(B1, "too late")
    assert refused.value.iris == (B1,), "the removed target is named"
    assert await comments_on(session, B1) == [], "the comment was not stored"


@pytest.mark.spec("rp-discussion", "Comments are found through what they reference")
@pytest.mark.slow  # 27 s alone, minutes on a hosted runner
@pytest.mark.timeout(600)
async def test_a_target_with_many_comments_is_removed_with_them_in_one_request(
    store, session, ada, books
):  # TC-63
    ids = []
    for batch in range(12):  # 12 requests of 50 to set up: ``comment`` 600 times takes a minute
        async with session.transaction() as t:
            for n in range(50):
                minted = str(DEFAULT_IRIS.mint_aggregate(TENANT, "rp-comment", "rp-comments"))
                model = Comment(
                    id=minted,
                    has_target=B1,
                    body_value=f"remark {batch * 50 + n}",
                    motivated_by=Motivation.COMMENTING,
                )
                await t.add_graph(minted, toy_mapper().to_triples(model))
                ids.append(minted)
    assert len(await session.heads(ids)) == 600, "the comments are stored"
    work = UnitOfWork(session, toy_mapper())
    work.remove(await work.get(Book, B1))
    sent = len(store.sent("update"))
    await work.commit()  # a commit of more than the root limit would raise CommitTooLarge
    assert len(store.sent("update")) == sent + 1, "one update request"
    assert await session.heads(ids) == [], "no comment graph is left"
    assert await session.graphs_with(v.HAS_TARGET) == {}, "no stored root targets anything"


@pytest.mark.spec("rp-discussion", "A thread shows only what the caller's roles may see")
async def test_a_thread_is_oldest_first_and_ties_go_by_iri(ada, books, now):  # TC-64
    ids = []
    for minutes in (2, 1, 1):
        now["t"] = T0 + timedelta(minutes=minutes)
        ids.append(await ada.comment(B1, f"at {minutes}"))
    late, early_a, early_b = ids
    assert [c.id for c in await ada.thread(B1)] == [*sorted([early_a, early_b]), late], (
        "the two at minute 1 by IRI, then the one at minute 2"
    )


@pytest.mark.spec("rp-discussion", "A thread shows only what the caller's roles may see")
async def test_the_author_does_not_see_its_comment_outside_its_audience(bob, books):  # Q-1
    await bob.comment(B1, "for librarians", audience=["librarian"])
    assert await bob.thread(B1) == [], "the audience is a role bob does not hold"


@pytest.mark.spec("rp-discussion", "A thread shows only what the caller's roles may see")
async def test_a_thread_needs_read_on_the_aggregate(rules, session, books):
    outsider = collab(
        rules,
        session,
        BOB,
        grants=[role("reader", who=BOB)],
        bans=[ban(Action.READ, graph_of(B2), BOB)],
    )
    with pytest.raises(Forbidden):
        await outsider.thread(B2)


@pytest.mark.spec("rp-discussion", confidence="medium")
async def test_comments_on_a_schema_without_the_module_are_a_lookup_error(
    rules: AccessRules, session: Session, books: None
):
    view = load_schema(Path(TOY_SCHEMA).parent / "partial.yaml")
    build = Collaboration(
        session,
        view=view,
        policy=AccessPolicy.from_rules(rules),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(view),
        caller=caller(principal=ADA),
        access=held(role("librarian"), role("commenter")),
    )
    with pytest.raises(LookupError, match="rp_discussion"):
        await build.comment(B1, "x")
    with pytest.raises(LookupError, match="rp_discussion"):
        await build.thread(B1)
    assert await build.roles_held(B1) == {"librarian", "commenter"}, (
        "the roles need no discussion"
    )  # T11


@pytest.mark.spec("rp-access", "A caller learns the roles it holds on an aggregate")
@pytest.mark.parametrize(
    ("grants", "bans", "refusal"),
    [
        ([], None, NotFound),
        ([role("reader", who=BOB)], [ban(Action.READ, graph_of(B1), BOB)], Forbidden),
    ],
    ids=["nothing visible", "visible but not readable"],
)
async def test_roles_held_refuses_a_caller_who_may_not_read_as_the_thread_does(
    rules, session, books, grants, bans, refusal
):  # T11, E10
    who = collab(rules, session, BOB, grants=grants, bans=bans)
    with pytest.raises(refusal):
        await who.thread(B1)
    with pytest.raises(refusal):
        await who.roles_held(B1)


@pytest.mark.spec("rp-access", "A caller learns the roles it holds on an aggregate")
async def test_roles_held_answers_the_roles_in_scope_only(rules, session, books):  # T11
    grants = [
        role("reader", who=BOB),
        role("commenter", graph_of(B2), BOB),  # on another aggregate: not held on B1
    ]
    who = collab(rules, session, BOB, grants=grants, roles=("admin", "ghost"))
    assert await who.roles_held(B1) == {"reader", "admin"}, (
        "grants in scope and defined token roles"
    )


# The roles a tenant can grant; a system-level role (admin, app-editor) is refused as an audience (#977).
GRANTABLE = ["librarian", "reader", "commenter", "proofreader"]


@pytest.mark.spec(
    "rp-access",
    "A caller learns the roles it holds on an aggregate",
    "roles held decide the audience",
)
@settings(max_examples=25, deadline=None)
@given(
    tenant_roles=st.sets(st.sampled_from(["librarian", "commenter"])),
    book_roles=st.sets(st.sampled_from(["proofreader"])),
    token_roles=st.sets(st.sampled_from(["admin", "app-editor", "librarian", "ghost"])),
    audiences=st.lists(st.sets(st.sampled_from(GRANTABLE), min_size=1), min_size=1, max_size=3),
)
def test_a_comment_is_in_the_thread_if_and_only_if_its_audience_meets_the_roles_held(
    rules, tenant_roles, book_roles, token_roles, audiences
):  # T10
    async def scenario() -> list[tuple[set[str], bool, frozenset[str]]]:
        store = FakeStore()
        await store.create_dataset(FAKE_DATABASE)
        async with opened_session(store, {"t": T0}) as session:
            await put(session, dune(B1, chapters=1))
            author = collab(rules, session, ADA, grants=[role("librarian"), role("commenter")])
            posted = {
                await author.comment(B1, "for some", audience=sorted(audience)): audience
                for audience in audiences
            }
            grants = [role("reader", who=BOB)]
            grants += [role(name, who=BOB) for name in tenant_roles]
            grants += [role(name, graph_of(B1), BOB) for name in book_roles]
            viewer = collab(rules, session, BOB, grants=grants, roles=sorted(token_roles))
            seen = {c.id for c in await viewer.thread(B1)}
            held_now = await viewer.roles_held(B1)
            return [(posted[iri], iri in seen, held_now) for iri in posted]

    for audience, was_seen, held_now in asyncio.run(scenario()):
        assert was_seen is bool(audience & held_now), (
            f"audience {audience} for roles held {held_now}"
        )


# -- anchored comments (model-extension D-2, DEC-3) ---------------------------------------------

ANCHOR_SPEC = ("rp-discussion", "A comment may be anchored to part of its target")
DESCRIPTION = "http://purl.org/dc/terms/description"
QUOTE = TextQuoteSelector(exact_text="a third")


@pytest.mark.spec(*ANCHOR_SPEC, "a quote in a description")
async def test_an_anchored_comment_is_stored_and_the_thread_returns_its_anchor(
    ada, books
):  # TC-1.2-1
    anchor = Anchor(has_source=B1, anchored_property=DESCRIPTION, has_selector=QUOTE)
    await ada.comment(B1, "this", anchor=anchor)
    [stored] = await ada.thread(B1)
    assert stored.anchor == anchor, "the thread returns the anchor as posted"
    assert stored.has_target == B1, "the target stays the aggregate"


@pytest.mark.spec(*ANCHOR_SPEC, "a quote in a description")
async def test_an_anchor_on_a_part_of_the_book_needs_no_property_or_selector(
    ada, books, session
):  # TC-1.2-2
    anchor = Anchor(has_source=(await a_part_of(session, B1)))
    await ada.comment(B1, "this chapter", anchor=anchor)
    [stored] = await ada.thread(B1)
    assert stored.anchor == anchor, "a part of the book's graph is a source"


BIBO_CHAPTER = URIRef("http://purl.org/ontology/bibo/Chapter")


async def a_part_of(session: Session, iri: str) -> str:
    """The IRI of a part (a chapter) stored in the graph of the book ``iri``."""
    graph, _, _ = await session.get_graph(iri)
    chapters = sorted(str(s) for s in graph.subjects(RDF.type, BIBO_CHAPTER))
    assert chapters, "the stored graph holds a chapter"
    return chapters[0]


@pytest.mark.spec(*ANCHOR_SPEC, "the text changes after the comment")
async def test_the_anchor_stays_when_the_description_is_replaced(session, ada, books):  # TC-1.2-9
    anchor = Anchor(has_source=B1, anchored_property=DESCRIPTION, has_selector=QUOTE)
    await ada.comment(B1, "this", anchor=anchor)
    await session.replace_graph(
        B1,
        toy_mapper().to_triples(dune(B1, chapters=1).model_copy(update={"description": "New."})),
        await version(session, B1),
    )
    [stored] = await ada.thread(B1)
    assert stored.anchor == anchor, "the quote stays as it was"


@pytest.mark.spec(*ANCHOR_SPEC)
async def test_a_comment_without_an_anchor_leaves_no_anchor_triple(store, ada, books):  # TC-1.2-10
    comment = await ada.comment(B1, "plain")
    graph = await stored_graph(store, URIRef(graph_of(comment)))
    assert list(graph.objects(None, v.RP.anchor)) == [], "the graph has no rp:anchor"
    [stored] = await ada.thread(B1)
    assert stored.anchor is None, "and the comment has none"


@pytest.mark.spec(*ANCHOR_SPEC, "an anchor the toolkit refuses")
@pytest.mark.parametrize(
    ("anchor", "reply", "named"),
    [
        (Anchor(has_source=B2), False, B2),
        (
            Anchor(has_source=B1, has_selector=QUOTE),
            False,
            "a selector needs the anchored property",
        ),
        (Anchor(has_source=B1, anchored_property="http://example.org/none"), False, "none"),
        (
            Anchor(
                has_source=B1,
                anchored_property=DESCRIPTION,
                has_selector=TextPositionSelector(start_position=5, end_position=2),
            ),
            False,
            "start after end",
        ),
        (
            Anchor(
                has_source=B1,
                anchored_property=DESCRIPTION,
                has_selector=TextQuoteSelector(exact_text="  "),
            ),
            False,
            "the quoted text is blank",
        ),
        (Anchor(has_source=B1), True, "a reply is anchored by the comment it answers"),
    ],
    ids=["other-book", "no-property", "no-text", "start-after-end", "blank-quote", "reply"],
)
async def test_a_refused_anchor_is_an_invalid_body_and_nothing_is_stored(
    session, ada, books, anchor, reply, named
):  # TC-1.2-3 to 8
    parent = await ada.comment(B1, "first") if reply else None
    stored_before = await comments_on(session, B1)
    with pytest.raises(InvalidBody, match=named):
        await ada.comment(B1, "this", anchor=anchor, reply_to=parent)
    assert await comments_on(session, B1) == stored_before, "nothing was stored"
