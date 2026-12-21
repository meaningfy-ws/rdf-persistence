"""A declared extension of the comment, at run time: the toy's ``ReviewComment`` (model-extension D-9, TC-3.4-3 to -8)."""

from uuid import UUID

import pytest
from rdflib import Namespace, URIRef

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.domain.generated.rp_discussion import Comment, Motivation
from rdf_persistence.core.domain.exceptions import InvalidBody
from tests.fixtures.library.domain.generated.library import ReviewComment, Severity
from tests.toy import ROLES, TENANT, graph_of, toy_mapper
from tests.unit.activity_helpers import stored_graph
from tests.unit.collaboration.collaboration_data import B1, B2, IN_REVIEW, go

pytestmark = pytest.mark.spec(
    "rp-discussion",
    "A declared extension of the comment adds the consumer's slots",
    "a severity on a comment",
)

LIB = Namespace("https://example.org/ns/library#")
SEVERITY = LIB.severity


@pytest.fixture(scope="module")
def rules() -> AccessRules:
    return AccessRules(load_role_definitions(ROLES))


async def test_a_comment_with_fields_is_stored_and_read_as_the_extension(
    ada, session, store, books
):  # TC-3.4-3
    iri = await ada.comment(B1, "x", fields={"severity": "major"})
    [read] = await ada.thread(B1)
    assert type(read) is ReviewComment, "read as the extension"
    assert read.severity == Severity.MAJOR, "with its value"
    graph = await stored_graph(store, URIRef(graph_of(iri)))
    assert list(graph.objects(URIRef(iri), SEVERITY)) == [LIB.major], "the triple is stored"


async def test_a_comment_stored_before_the_extension_reads_with_no_severity(
    ada, session, books
):  # TC-3.4-4
    old = Comment(
        id=f"{TENANT}/comments/{UUID(int=7)}",
        has_target=B1,
        body_value="old",
        motivated_by=Motivation.COMMENTING,
    )
    await session.add_graph(old.id, toy_mapper().to_triples(old))
    [read] = await ada.thread(B1)
    assert type(read) is ReviewComment, "read as the extension"
    assert (read.id, read.body_value, read.severity) == (old.id, "old", None), "its own slot empty"


@pytest.mark.spec(
    "rp-discussion",
    "A declared extension of the comment adds the consumer's slots",
    "a toolkit field sent as an extension value",
)
async def test_a_toolkit_field_sent_as_an_extension_value_is_refused_by_name(
    ada, books
):  # TC-3.4-5
    with pytest.raises(InvalidBody, match="body_value"):
        await ada.comment(B1, "x", fields={"body_value": "y"})
    assert await ada.thread(B1) == [], "nothing is stored"


async def test_a_comment_with_a_reference_posts_with_fields(ada, books):
    await ada.comment(B1, "x", references=[B2], fields={"severity": "minor"})
    [read] = await ada.thread(B1)
    assert (read.comment_references, read.severity) == ([B2], Severity.MINOR), "both kinds of slot"


async def test_a_transition_comment_reads_back_as_the_extension(ada, session, books):  # TC-3.4-8
    await go(ada, session, "in_review", comment="ready")
    [posted] = await ada.thread(B1)
    assert type(posted) is ReviewComment, "read as the extension"
    assert (posted.body_value, posted.to_state_iri, posted.severity) == (
        "ready",
        IN_REVIEW,
        None,
    ), "the transition's comment, its own slot empty"
