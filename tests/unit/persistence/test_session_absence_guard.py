"""The absence guard of a transaction: ``GuardContext.rely_on_absent`` (floor-behaviour-fixes PD-12).

The commit fails, with no root named, when a stored aggregate graph the transaction does not write
holds a root of the class stating every given ``(predicate, object)`` as the request starts.
"""

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.persistence.services.guard_port import GuardContext, _unwired_absence_guard
from tests.unit.persistence.dependent_helpers import (
    A1,
    A2,
    AUDIT,
    LIB,
    O1,
    OTHER,
    audit,
    is_stored,
    new_store,
    opened,
)

pytestmark = pytest.mark.spec(
    "rp-aggregate-store",
    "A write guard's context checks what it is given",
    "a transaction's context takes an absence guard",
    part=True,
)

FLAG = URIRef(LIB + "flag")
MARK = URIRef(LIB + "mark")
FLAGGED = [(FLAG, Literal(True))]


def flagged(root: str, cls: URIRef = AUDIT) -> list:
    """A root of ``cls`` stating ``FLAG`` true."""
    return [*audit(root, cls), (URIRef(root), FLAG, Literal(True))]


@pytest.fixture
async def store():
    return await new_store()


@pytest.mark.spec(
    "rp-aggregate-store",
    "A write guard's context checks what it is given",
    "a transaction's context takes an absence guard",
)
async def test_the_guard_fails_a_commit_when_a_stored_graph_matches(store):
    async with opened(store) as session:
        await session.add_graph(A1, flagged(A1))
        with pytest.raises(Conflict) as lost:
            async with session.transaction() as t:
                await t.add_graph(O1, audit(O1, OTHER))
                t._ledger.guard_context().rely_on_absent(str(AUDIT), FLAGGED)
        assert "lost a race" in str(lost.value), "the text is the race's, with no cause found"
        assert lost.value.iris == (), "no root is named"
        assert not await is_stored(session, O1), "nothing was written"


@pytest.mark.parametrize(
    ("stored", "statements"),
    [
        pytest.param(audit(A1), FLAGGED, id="no-statement"),
        pytest.param(flagged(A1, OTHER), FLAGGED, id="other-class"),
        pytest.param(flagged(A1), [(FLAG, Literal(True)), (MARK, Literal(True))], id="one-of-two"),
    ],
)
async def test_the_guard_passes_when_no_stored_graph_matches(store, stored, statements):
    async with opened(store) as session:
        await session.add_graph(A1, stored)
        async with session.transaction() as t:
            await t.add_graph(O1, audit(O1, OTHER))
            t._ledger.guard_context().rely_on_absent(str(AUDIT), statements)
        assert await is_stored(session, O1), "the commit went through"


@pytest.mark.spec(
    "rp-aggregate-store", "A write guard's context checks what it is given", confidence="medium"
)
async def test_the_guard_passes_when_the_matching_graph_is_one_the_transaction_writes(store):
    async with opened(store) as session:
        version = await session.add_graph(A1, flagged(A1))
        async with session.transaction() as t:
            await t.replace_graph(A1, audit(A1), version)
            t._ledger.guard_context().rely_on_absent(str(AUDIT), FLAGGED)
        assert await is_stored(session, A1), "the replace went through"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A write guard's context checks what it is given",
    "a transaction's context takes an absence guard",
    confidence="medium",
    part=True,
)
async def test_two_absence_guards_of_one_commit_do_not_join(store):
    """The first matches only A1, which the commit writes; the second matches A2, which it does not."""
    async with opened(store) as session:
        version = await session.add_graph(A1, flagged(A1))
        await session.add_graph(A2, [*audit(A2, OTHER), (URIRef(A2), MARK, Literal(True))])
        with pytest.raises(Conflict):
            async with session.transaction() as t:
                await t.replace_graph(A1, audit(A1), version)
                context = t._ledger.guard_context()
                context.rely_on_absent(str(AUDIT), FLAGGED)
                context.rely_on_absent(str(OTHER), [(MARK, Literal(True))])
        assert (await session.get_graph(A1))[2] == version, "nothing was written"


async def test_a_transaction_passes_its_own_absence_guard_not_the_default(store):
    async with opened(store) as session, session.transaction() as t:
        assert t._ledger.guard_context().rely_on_absent != _unwired_absence_guard, (
            "the default would fail"
        )


@pytest.mark.spec(
    "rp-aggregate-store",
    "A write guard's context checks what it is given",
    "a context built by hand refuses an absence guard",
)
def test_a_context_built_outside_a_transaction_fails_closed_on_an_absence_guard():  # T7
    context = GuardContext(collected={}, rely_on=lambda iri, version: None)
    with pytest.raises(
        RuntimeError,
        match="use the context the transaction hands the guard, or pass `rely_on_absent=` in a test",
    ):
        context.rely_on_absent(str(AUDIT), FLAGGED)
