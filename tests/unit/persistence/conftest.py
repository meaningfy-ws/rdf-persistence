"""Fixtures the persistence unit tests share."""

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.commit_state import Ledger
from rdf_persistence.persistence.services.session_scope import CommitRules, SessionScope
from rdf_persistence.persistence.services.stored_triples import new_marker
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import TENANT

NOW = datetime(2026, 11, 28, tzinfo=UTC)
COMMIT_DATABASE = "db"


@pytest.fixture
async def store() -> FakeStore:
    """A fake store holding the one empty dataset the sessions open."""
    fake = FakeStore()
    await fake.create_dataset(FAKE_DATABASE)
    return fake


@dataclass(frozen=True)
class CommitParts:
    """The scope, rules and empty ledger a commit part is built from, over one fake store."""

    store: FakeStore
    scope: SessionScope
    rules: CommitRules
    ledger: Ledger


@pytest.fixture
async def commit_parts() -> CommitParts:
    """A scope on ``COMMIT_DATABASE`` (its empty dataset created), plain rules and a ledger."""
    fake = FakeStore()
    await fake.create_dataset(COMMIT_DATABASE)
    scope = SessionScope.of(
        fake,
        database=COMMIT_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id="https://example.org/people/ada"),
        clock=lambda: NOW,
        iris=DEFAULT_IRIS,
        may_read=None,
        catalogue=None,
    )
    rules = CommitRules(
        keys=(),
        guards=None,
        dependent_records=(),
        refused_types=frozenset(),
        allowed_types=None,
        record_activities=True,
        on_commit=None,
        removals=None,
        dependence=(),
        max_roots=10,
        comment_classes=frozenset(),
    )
    ledger = Ledger(scope, rules, served=None, refusing=frozenset(), marker=new_marker(NOW))
    return CommitParts(fake, scope, rules, ledger)
