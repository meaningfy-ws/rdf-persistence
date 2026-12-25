"""The Hypothesis profiles the root conftest registers."""

import pytest
from hypothesis import settings


@pytest.mark.spec(
    "rp-developer-checks", "A tester profile explores the properties widely", "a wide run by hand"
)
def test_the_tester_profile_draws_a_thousand_examples():
    assert settings.get_profile("tester").max_examples == 1000
