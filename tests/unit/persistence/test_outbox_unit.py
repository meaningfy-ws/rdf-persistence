"""The session's outbox: the activities that wait to be relayed (split-the-session D-1)."""

from datetime import UTC, datetime

import pytest

from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.outbox import Outbox
from rdf_persistence.persistence.services.session_scope import SessionScope
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import TENANT

pytestmark = pytest.mark.spec(
    "rp-package-boundaries", "A session's concerns live in their own modules behind one face"
)

NOW = datetime(2026, 11, 28, tzinfo=UTC)


async def test_an_empty_tenant_has_no_pending_activity():  # TC-3.2a
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    scope = SessionScope.of(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id="https://example.org/people/ada"),
        clock=lambda: NOW,
        iris=DEFAULT_IRIS,
        may_read=None,
        catalogue=None,
    )

    pending = await Outbox(scope).pending_activities()

    assert pending == [], f"an empty tenant has pending activities: {pending}"
