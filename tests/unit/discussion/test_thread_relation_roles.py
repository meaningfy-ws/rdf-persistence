"""Who sees a comment addressed to a role that holds only for the aggregate's assignees (graphql-rest-coverage D-77).

The toy ``reviewer`` is granted on the tenant with ``relation: assignee``. Ada, a librarian, writes;
bob, a reader, sees what is addressed to reviewers only on a book assigned to bob now.
"""

import pytest
from rdflib import URIRef

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.schema.services import vocabulary as v
from tests.toy import BOB, ROLES, book_iri, dune, role
from tests.unit.collaboration.collaboration_data import B1, B2, collab, opened, put

THREAD = (
    "rp-discussion",
    "A role held as an assignee counts for the comments of the assigned aggregate",
)
AS_ASSIGNEE = pytest.mark.spec(*THREAD, "an audience the caller is in only as an assignee")
FORMER = pytest.mark.spec(*THREAD, "a former assignee")
NO_SCENARIO = pytest.mark.spec(*THREAD)
B3 = book_iri(3)
READER = (role("reader", who=BOB),)
REVIEWER = (*READER, role("reviewer", who=BOB))


@pytest.fixture(scope="module")
def rules() -> AccessRules:
    return AccessRules(load_role_definitions(ROLES))  # the toy's reviewer holds for assignees only


@pytest.fixture
def assign(store, now, rules):
    """Makes bob an assignee of a stored book, or no longer one, past the workflow's checks."""

    async def change(iri: str, *, assigned: bool = True) -> None:
        link = (URIRef(iri), v.WORKFLOW_ASSIGNEES, URIRef(BOB))
        async with opened(store, now, BOB, rules, guarded=False) as raw:
            graph, _, version = await raw.get_graph(iri)
            kept = [triple for triple in graph if triple != link]
            await raw.replace_graph(iri, [*kept, link] if assigned else kept, version)

    return change


@pytest.mark.parametrize(
    ("audience", "grants", "steps", "seen"),
    [
        pytest.param("reviewer", REVIEWER, [(B1, True)], True, marks=AS_ASSIGNEE, id="assignee"),
        pytest.param(
            "reviewer", REVIEWER, [(B2, True)], False, marks=AS_ASSIGNEE, id="of-another-book"
        ),
        pytest.param(
            "reviewer", REVIEWER, [(B1, True), (B1, False)], False, marks=FORMER, id="former"
        ),
        pytest.param(
            "reviewer", READER, [(B1, True)], False, marks=NO_SCENARIO, id="without-the-role"
        ),
        pytest.param(
            "librarian", REVIEWER, [(B1, True)], False, marks=NO_SCENARIO, id="for-another-role"
        ),
    ],
)
async def test_a_role_bound_to_the_assignees_counts_on_the_assigned_book_only(
    rules, session, ada, books, assign, audience, grants, steps, seen
):
    comment = await ada.comment(B1, "for some", audience=[audience])
    for iri, assigned in steps:
        await assign(iri, assigned=assigned)
    thread = await collab(rules, session, BOB, *grants).thread(B1)
    assert [c.id for c in thread] == ([comment] if seen else []), "what bob sees on the book"


@AS_ASSIGNEE
async def test_an_assignee_replies_to_the_comment_it_sees_and_to_no_other(
    rules, session, ada, books, assign
):
    for_reviewers = await ada.comment(B1, "please check", audience=["reviewer"])
    for_librarians = await ada.comment(B1, "between us", audience=["librarian"])
    await assign(B1)
    bob = collab(rules, session, BOB, *REVIEWER)
    reply = await bob.comment(B1, "checked", reply_to=for_reviewers)
    assert reply in {c.id for c in await bob.thread(B1)}, "the reply is stored under its parent"
    with pytest.raises(NotFound, match="no comment"):
        await bob.comment(B1, "me too", reply_to=for_librarians)


@pytest.mark.spec(*THREAD, "a comment for assignees among the referrers")
async def test_the_referrers_and_the_hidden_count_follow_the_thread_of_each_comment(
    rules, session, ada, books, assign
):
    await put(session, dune(B3))
    on_b1, _ = [
        await ada.comment(iri, "see book 3", audience=["reviewer"], references=[B3])
        for iri in (B1, B2)
    ]
    await assign(B1)
    listed = await collab(rules, session, BOB, *REVIEWER).referrers(B3)
    assert [r.referrer for r in listed.referrers or []] == [on_b1], "the one on the assigned book"
    assert listed.hidden_count == 1, "the one on the other book is counted, not named"


@pytest.mark.parametrize(
    ("grants", "reads"),
    [
        pytest.param(REVIEWER, 1, id="a-grant-names-a-relation-role"),
        pytest.param(READER, 0, id="no-grant-does"),
    ],
)
@NO_SCENARIO
async def test_a_thread_reads_the_assignees_only_when_a_grant_names_a_relation_role(
    rules, session, store, books, grants, reads
):
    before = len(store.sent("query"))
    await collab(rules, session, BOB, *grants).thread(B1)
    asked = [q for q in store.sent("query")[before:] if str(v.WORKFLOW_ASSIGNEES) in q]
    assert len(asked) == reads, "the reads of the assignees"
