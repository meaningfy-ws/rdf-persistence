"""``ServiceKit`` refuses an activity template that a schema root's IRIs fall inside (activity-iri-policy PD-3c)."""

import pytest

from rdf_persistence.core.domain.exceptions import InvalidIri
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec("rp-iri-policy", "The activity template is checked")


@pytest.mark.spec(
    "rp-iri-policy",
    "The activity template is checked",
    "an aggregate path inside the activity template",
)
def test_a_kit_whose_schema_root_is_minted_inside_the_activity_template_does_not_start():
    with pytest.raises(InvalidIri, match=r"IRIs of 'book' fall inside the activity_template"):
        ToyService(iri_policy=IriPolicy(activity_template="{tenant}/books/{id}"))


@pytest.mark.parametrize(
    "template",
    [
        pytest.param("{tenant}/{id}", id="flat-under-the-tenant"),
        pytest.param("{base}{tenant_id}/books/{id}", id="application-only"),
    ],
)
def test_a_kit_refuses_what_a_tenancy_built_directly_accepts(template):
    with pytest.raises(InvalidIri, match="fall inside the activity_template"):
        ToyService(iri_policy=IriPolicy(activity_template=template))


@pytest.mark.spec(
    "rp-iri-policy",
    "The comment activity graph is named from the provenance graph",
    "a name that meets another graph",
)
@pytest.mark.spec(
    "rp-iri-policy",
    "The comment activity graph is named from the provenance graph",
    "a provenance template ending in the suffix",
)
@pytest.mark.parametrize(
    ("policy", "named"),
    [
        pytest.param(
            IriPolicy(meta_template="{tenant}/provenance/comments"),
            "comment activity graph has the same IRI as the meta",
            id="another-graph",
        ),
        pytest.param(
            IriPolicy(provenance_template="{tenant}/comments"),
            "provenance_template",
            id="provenance-ends-with-the-suffix",
        ),
    ],
)
def test_a_kit_whose_policy_meets_the_comment_activity_graph_does_not_start(policy, named):
    with pytest.raises(InvalidIri, match=named):
        ToyService(iri_policy=policy)


def test_a_kit_whose_activity_segment_no_root_uses_starts():
    kit = ToyService(iri_policy=IriPolicy(activity_template="{tenant}/activity/{id}")).kit
    assert kit.iris.is_activity(
        None, f"{kit.iris.application}/activity/{'0' * 8}-0000-4000-8000-{'0' * 12}"
    ), "the kit's Iris reads the template"
