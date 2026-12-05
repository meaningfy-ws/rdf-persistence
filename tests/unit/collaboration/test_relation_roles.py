"""A role that holds only for the aggregate's assignees reaches the workflow and the roles a caller holds (enforcement-in-the-core D-9).

The toy ``reviewer`` is granted on the tenant with ``relation: assignee``; the edge ``draft`` to
``in_review`` names it. Bob reads and reviews: he may make the move, and holds the role, only while
he is among the book's assignees.
"""

import pytest
from rdflib import URIRef

from rdf_persistence import Action, generated_models
from rdf_persistence.access.domain.generated.rp_access import (
    RelationCondition,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.access.services.access import AccessRules, load_role_definitions
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.workflows import Workflows, load_workflow
from rdf_persistence.core.domain.exceptions import Forbidden
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services import vocabulary as v
from tests.toy import (
    BOB,
    MODULES,
    REVIEW_WORKFLOW,
    ROLES,
    caller,
    dune,
    held,
    role,
    toy_mapper,
)
from tests.unit.collaboration.collaboration_data import (
    B1,
    IN_REVIEW,
    VIEW,
    opened,
    put,
    status_of,
    version,
)

REVIEWER = RoleDefinition(
    role="reviewer",
    level=RoleLevel.TENANT,
    actions=[Action.ANNOTATE],
    relation=RelationCondition.ASSIGNEE,
)


@pytest.fixture
def rules() -> AccessRules:
    return AccessRules([*load_role_definitions(ROLES), REVIEWER])


@pytest.fixture
def by_reviewers(tmp_path, rules) -> Workflows:
    """The review workflow with the first edge in the reviewer's hands."""
    text = REVIEW_WORKFLOW.read_text().replace(
        "to_state: in_review\n  transition_roles:\n  - librarian",
        "to_state: in_review\n  transition_roles:\n  - reviewer",
    )
    assert "- reviewer" in text, "the generated workflow's first edge is rewritten"
    path = tmp_path / "review.workflow.yaml"
    path.write_text(text)
    return Workflows([load_workflow(path)], VIEW, rules)


async def bob_reviewing(store, now, rules, session, workflows, *, assigned: bool) -> Collaboration:
    """A collaboration for bob, a reader and reviewer, over a draft book that is, or is not, assigned to him."""
    await put(session, dune(B1))
    if (
        assigned
    ):  # a session with no guard writes the assignee the way the release and the assign do
        async with opened(store, now, BOB, rules, guarded=False) as raw:
            graph, _, stored = await raw.get_graph(B1)
            added = [(URIRef(B1), v.WORKFLOW_ASSIGNEES, URIRef(BOB))]
            await raw.replace_graph(B1, [*graph, *added], stored)
    return Collaboration(
        session,
        view=VIEW,
        policy=AccessPolicy.from_rules(rules),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(VIEW),
        workflows=workflows,
        caller=caller(principal=BOB),
        access=held(role("reader", who=BOB), role("reviewer", who=BOB)),
    )


@pytest.mark.parametrize(
    ("assigned", "moves"), [(True, True), (False, False)], ids=["assignee", "not-assignee"]
)
@pytest.mark.spec(
    "rp-access", "A role may hold only for the aggregate's assignees", "only the assignee approves"
)
async def test_only_the_assignee_makes_a_move_that_names_a_relation_role(
    store, now, rules, session, by_reviewers, assigned, moves
):  # D-9, "only the assignee approves"
    collaboration = await bob_reviewing(store, now, rules, session, by_reviewers, assigned=assigned)
    move = collaboration.transition(B1, "in_review", if_version=await version(session, B1))
    if moves:
        await move
        assert await status_of(session, B1) == [IN_REVIEW], "the assignee's move was stored"
    else:
        with pytest.raises(Forbidden, match="reviewer"):
            await move
        assert await status_of(session, B1) != [IN_REVIEW], "a refused move stores nothing"


@pytest.mark.parametrize(
    ("assigned", "expected"),
    [(True, {"reader", "reviewer"}), (False, {"reader"})],
    ids=["assignee", "not-assignee"],
)
@pytest.mark.spec(
    "rp-access",
    "A role may hold only for the aggregate's assignees",
    "roles held name the condition",
)
async def test_the_roles_held_name_the_relation_role_only_for_an_assignee(
    store, now, rules, session, by_reviewers, assigned, expected
):  # D-9, "roles held name the condition"
    collaboration = await bob_reviewing(store, now, rules, session, by_reviewers, assigned=assigned)
    assert await collaboration.roles_held(B1) == expected, "the roles bob holds on the book"
