"""``service_rules``: the access rules ``install_service`` hands the kit (public-faces D-8)."""

import logging
from pathlib import Path

import pytest

from rdf_persistence import AccessRules, Action, RoleLevel
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.api.entrypoints.kit_arguments import service_rules
from tests.toy import ROLES, SETTINGS, TENANT, caller, held, role

REQUIREMENT = "The access rules default from the creator role"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a first project with no rules")
def test_no_rules_give_the_creator_role_every_action_and_one_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        rules = service_rules(None, SETTINGS)
    assert isinstance(rules, AccessRules), "the default is one set of access rules"
    assert rules.roles_at(RoleLevel.TENANT) == ["librarian"], (
        "one role, the creator's, at tenant level"
    )
    access = held(role("librarian"))
    assert all(rules.may(caller(), access, TENANT, action) for action in Action), (
        "the creator role holds every action"
    )
    warnings = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert len(warnings) == 1, "one warning that the default rules are in use"
    assert len(caplog.records) == 1, "nothing else is logged"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a project that passes its own")
def test_a_path_gives_the_policy_of_its_file(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        policy = service_rules(Path(ROLES), SETTINGS)
    assert isinstance(policy, AccessPolicy), "a path is read as a policy file"
    assert caplog.records == [], "no warning"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a project that passes its own")
def test_given_rules_are_returned_as_they_are(caplog: pytest.LogCaptureFixture) -> None:
    rules = AccessRules([])
    with caplog.at_level(logging.DEBUG):
        assert service_rules(rules, SETTINGS) is rules, "the same object"
    assert caplog.records == [], "no warning"
