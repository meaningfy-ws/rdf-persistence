"""A marker starts only the containers it needs (PD-16)."""

import pytest

from rdf_persistence.testkit.markers import containers_for

pytestmark = pytest.mark.spec("rp-testkit", "Adapters are tested against real containers")


@pytest.mark.parametrize(
    ("markers", "expected"),
    [
        ([], []),
        (["unit"], []),
        (["integration", "store"], ["fuseki"]),
        (["integration", "identity"], ["zitadel"]),
        (["integration", "events"], ["redis"]),
        (["e2e", "store", "files", "identity"], ["fuseki", "garage", "zitadel"]),
    ],
)
def test_markers_select_containers(markers: list[str], expected: list[str]) -> None:
    assert containers_for(markers) == expected, "the markers select the expected containers"
