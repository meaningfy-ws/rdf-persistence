"""The unit of work decides a version on the stored graph, not on the caller's view (fine-grained-access DD-3).

``commit(batches=True)`` skips a root already stored as it would be written. That comparison is internal:
a caller who may not read ``published`` must still see it, or an unchanged root looks changed.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.toy import ADA, TENANT, TOY_SCHEMA, book_iri, caller, dune, held, role, toy_mapper

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

SLOTS_POLICY = Path(__file__).parents[2] / "fixtures" / "library" / "library.slots.policy.yaml"
POLICY = AccessPolicy.from_document(load_policy(SLOTS_POLICY)).with_slot_rules(
    load_schema(TOY_SCHEMA)
)
B1 = book_iri(1)


def session_of(store: FakeStore, guard: CallerGuard | None) -> Session:
    return Session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        clock=lambda: datetime(2026, 11, 9, tzinfo=UTC),
        iris=DEFAULT_IRIS,
        guard=guard,
    )


@pytest.mark.parametrize(
    ("role_name", "published", "equal"),
    [
        pytest.param("reader", "2020-01-01", True, id="reader-hidden-slot-equal"),
        pytest.param("librarian", "2020-01-01", True, id="librarian-equal"),
        pytest.param("librarian", "2021-01-01", False, id="librarian-changed"),
    ],
)
async def test_the_version_decision_compares_the_stored_graph_whatever_the_caller_reads(
    role_name: str, published: str, equal: bool
) -> None:
    """An equal root is taken at its stored version, a changed one goes to the write (here a Conflict: it is added as new)."""
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    mapper = toy_mapper()
    stored_version = await session_of(store, None).add_graph(
        B1, mapper.to_triples(dune(B1, chapters=0, published="2020-01-01"))
    )
    guard = CallerGuard(POLICY, caller(), held(role(role_name)))
    work = UnitOfWork(session_of(store, guard), mapper)
    work.add(dune(B1, chapters=0, published=published))
    before = len(store.sent("update"))

    if equal:
        await work.commit(batches=True)
        assert len(store.sent("update")) == before, "no write for an equal root"
        assert work.version(B1) == stored_version, "the stored version is taken as committed"
    else:
        with pytest.raises(Conflict):
            await work.commit(batches=True)
