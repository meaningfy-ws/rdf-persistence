"""The keyword that names the records a remove drops is ``dependent_records`` (BREAKING rename of ``dependents``)."""

import pytest

from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import TENANT

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "Deleting a whole deletes its dependent parts", confidence="medium"
)

ME = Principal(id="http://example.org/people/me")


@pytest.mark.parametrize(
    ("keyword", "accepted"),
    [("dependents", False), ("dependent_records", True)],
    ids=["old keyword refused", "new keyword opens"],
)
async def test_open_session_takes_dependent_records_not_dependents(keyword, accepted):
    options = {keyword: ()}
    if accepted:
        async with open_session(
            FakeStore(), database=FAKE_DATABASE, tenant_iri=TENANT, principal=ME, **options
        ) as session:
            assert session is not None, "the session opens with the new keyword"
    else:
        with pytest.raises(TypeError, match=keyword):
            async with open_session(
                FakeStore(), database=FAKE_DATABASE, tenant_iri=TENANT, principal=ME, **options
            ):
                pass
