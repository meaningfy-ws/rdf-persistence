"""A kit takes the paths of workflow files or a ``Workflows``; it keeps a given one (kit-api-gaps PD-5)."""

import pytest

from rdf_persistence import AccessRules, Workflows, load_role_definitions, service_view
from rdf_persistence.api import ServiceKit
from rdf_persistence.core.domain.exceptions import InvalidWorkflow
from rdf_persistence.schema.services.schema import load_schema
from tests.fixtures.library.domain import generated
from tests.toy import REVIEW_WORKFLOW, ROLES, TOY_MIGRATIONS, TOY_SCHEMA
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec("rp-workflow", "A service takes workflows already loaded")


def wiring(toy: ToyService) -> dict:
    """Every argument of the kit but ``workflows``, shared with ``toy``."""
    return {
        "schema": TOY_SCHEMA,
        "generated": generated,
        "store": toy.store,
        "files": toy.files,
        "verifier": toy.kit.verifier,
        "rules": toy.kit.policy.rules,
        "settings": toy.settings,
        "migrations": TOY_MIGRATIONS,
    }


@pytest.mark.spec(
    "rp-workflow",
    "A service takes workflows already loaded",
    "a rule and the kit share one Workflows",
    confidence="medium",
    part=True,
)
def test_a_given_workflows_is_kept_as_the_kits_own():
    toy = ToyService()
    given = Workflows.from_files([REVIEW_WORKFLOW], service_view(TOY_SCHEMA), toy.kit.policy.rules)
    kit = ServiceKit(**wiring(toy), workflows=given)
    assert kit.workflows is given, "the same object, so a rule built on it and the kit agree"


@pytest.mark.spec(
    "rp-workflow", "A service takes workflows already loaded", "a Workflows over another schema"
)
def test_a_given_workflows_that_does_not_match_the_kit_stops_construction():
    toy = ToyService()
    other_schema = load_schema(TOY_SCHEMA.parent / "partial.yaml")  # no class names a workflow
    given = Workflows.from_files([REVIEW_WORKFLOW], other_schema, toy.kit.policy.rules)
    with pytest.raises(InvalidWorkflow, match="Book"):
        ServiceKit(**wiring(toy), workflows=given)


@pytest.mark.spec(
    "rp-workflow",
    "A service takes workflows already loaded",
    "a Workflows with a role the service lacks",
)
def test_a_given_workflows_with_a_role_the_kit_lacks_stops_construction():
    toy = ToyService()
    given = Workflows.from_files([REVIEW_WORKFLOW], service_view(TOY_SCHEMA), toy.kit.policy.rules)
    without = AccessRules([d for d in load_role_definitions(ROLES) if d.role != "librarian"])
    with pytest.raises(InvalidWorkflow, match="librarian"):
        ServiceKit(**{**wiring(toy), "rules": without}, workflows=given)


def test_paths_of_workflow_files_still_work():
    kit = ServiceKit(**wiring(ToyService()), workflows=[REVIEW_WORKFLOW])
    assert kit.workflows.for_class("Book") is not None, "the kit loaded the file"
