"""``Iris.effective_policy`` and ``policy_differences``: what the start-up guard compares (PD-14b)."""

import pytest

from rdf_persistence.iris.domain.layout import policy_record_iri, stamps_graph_iri
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.iri_policy import DEFAULT_ALPHABET, policy_differences
from rdf_persistence.iris.services.iris import Iris

pytestmark = pytest.mark.spec("rp-iri-policy", "The policy is fixed once a deployment has data")

SETTINGS = ServiceSettings(
    base="https://example.org/library/",
    prefix="lib",
    tenant_segment="libraries",
    creator_role="librarian",
    roles_claim="urn:zitadel:iam:org:project:42:roles",
)


def effective(policy: IriPolicy | None, **more) -> IriPolicy:
    return Iris(SETTINGS.model_copy(update={"iri_policy": policy, **more})).effective_policy


def test_the_settings_are_written_into_the_templates():
    policy = effective(None)
    assert policy.tenant_template == f"{SETTINGS.base}{SETTINGS.tenant_segment}/{{tenant_id}}", (
        "the base and tenant segment are written into the tenant template"
    )


def test_a_deployment_in_a_template_is_written_in():
    policy = effective(
        IriPolicy(tenant_template="{base}{deployment}/{tenant_id}"), deployment="dep1"
    )
    assert policy.tenant_template == f"{SETTINGS.base}dep1/{{tenant_id}}", (
        "the deployment is written into the tenant template"
    )


def test_unset_and_empty_parts_get_their_defaults():
    unset = effective(None)
    assert unset == effective(IriPolicy(access_template=None)), (
        "unset parts get the same policy as defaults"
    )
    assert unset.tenant_id == IdSpec(kind=IdKind.UUID4), "an unset tenant id is a uuid4"
    assert unset.object_id == IdSpec(kind=IdKind.UUID4), "an unset object id is a uuid4"


def test_a_random_id_without_an_alphabet_has_the_default_one():
    spec = IdSpec(kind=IdKind.RANDOM, length=13, alphabet=None)
    assert effective(IriPolicy(object_id=spec)).object_id.alphabet == DEFAULT_ALPHABET, (
        "a random id without an alphabet gets the default alphabet"
    )


def test_differences_are_dotted_field_names():
    one = effective(IriPolicy(object_id=IdSpec(kind=IdKind.RANDOM, length=8)))
    other = effective(
        IriPolicy(object_id=IdSpec(kind=IdKind.RANDOM, length=9), meta_template="{tenant}/m")
    )
    assert policy_differences(one, other) == ["meta_template", "object_id.length"], (
        "differences are named by dotted field paths"
    )


def test_a_part_set_in_one_policy_and_unset_in_the_other_is_one_difference():
    """Fails if a dict on one side only is walked into (``and`` read as ``or``) instead of compared."""
    spec = IdSpec(kind=IdKind.RANDOM, length=8)
    assert policy_differences(IriPolicy(object_id=spec), IriPolicy()) == ["object_id"], (
        "an id spec in the stored policy only is one difference"
    )
    assert policy_differences(IriPolicy(), IriPolicy(object_id=spec)) == ["object_id"], (
        "an id spec in the configured policy only is one difference"
    )


@pytest.mark.spec(
    "rp-iri-policy",
    "Activities follow the activity template",
    "a policy recorded before the activity template",
    part=True,
)
def test_a_policy_recorded_before_the_activity_template_is_the_default():
    recorded = IriPolicy.model_validate_json('{"meta_template": "{tenant}/meta"}')
    made_effective = effective(recorded)
    assert made_effective.activity_template == "urn:uuid:{id}", (
        "a policy recorded without the slot has the default activity template"
    )
    assert made_effective == effective(None), "and equals the effective default policy"


# Class: every base (the IRI is the base plus a fixed segment).
BASE = "https://a.example/"


@pytest.mark.spec(
    "rp-iri-policy", "The policy is fixed once a deployment has data", confidence="medium"
)
def test_the_record_iri_is_under_the_toolkit_segment():
    assert str(policy_record_iri(BASE)) == f"{BASE}toolkit/iri-policy", (
        "the policy record sits under the toolkit segment"
    )


@pytest.mark.spec("rp-schema-migrations", confidence="medium")
def test_the_stamps_graph_is_under_the_toolkit_segment():
    assert str(stamps_graph_iri(BASE)) == f"{BASE}toolkit/schema-stamps", (
        "the schema stamps graph sits under the toolkit segment"
    )
