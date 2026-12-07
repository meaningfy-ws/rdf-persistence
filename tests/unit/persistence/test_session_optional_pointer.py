"""A part whose pointer slot is optional (#909): with no pointer it stands alone, its pointer stays
fixed on replace, and no cascade reaches it; a required pointer left empty is still refused."""

import pytest

from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody
from tests.unit.persistence.dependent_helpers import (
    A1,
    LINK,
    OF_AUDIT,
    R1,
    R2,
    audit,
    is_stored,
    new_store,
    opened,
    result,
)

pytestmark = pytest.mark.spec(
    "rp-aggregate-store", "A dependent part is written only while its whole exists"
)

OPTIONAL = LINK.model_copy(update={"pointer_optional": True})


@pytest.fixture
async def store():
    return await new_store()


@pytest.mark.spec(
    "rp-aggregate-store",
    "A dependent part is written only while its whole exists",
    "a part with no whole",
)
async def test_a_part_with_no_whole_is_stored_and_no_whole_is_read(store):
    async with opened(store, links=(OPTIONAL,)) as session:
        asks = len(store.sent("query"))
        await session.add_graph(R1, result(R1))
        sent = store.sent("query")[asks:] + store.sent("update")
        assert not [s for s in sent if "/audits/" in s], "no whole was asked for or guarded"
        assert await is_stored(session, R1), "the part stands alone"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A dependent part is written only while its whole exists",
    "a required pointer left empty",
)
async def test_a_required_pointer_left_empty_is_invalid(store):
    async with opened(store) as session:
        with pytest.raises(InvalidBody):
            await session.add_graph(R1, result(R1))
        assert not await is_stored(session, R1), "nothing was written"


@pytest.mark.spec(
    "rp-aggregate-store",
    "A dependent part is written only while its whole exists",
    "the pointer cannot be added later",
)
@pytest.mark.parametrize("direction", ["none-to-one", "one-to-none"])
async def test_the_pointer_cannot_be_added_or_dropped_later(store, direction):
    async with opened(store, links=(OPTIONAL,)) as session:
        await session.add_graph(A1, audit(A1))
        before, after = (result(R1), result(R1, A1))
        if direction == "one-to-none":
            before, after = after, before
        version = await session.add_graph(R1, before)
        with pytest.raises(Conflict, match=str(OF_AUDIT)):
            await session.replace_graph(R1, after, version)
        graph, _, stored = await session.get_graph(R1)
        assert (stored, set(graph) >= set(before)) == (version, True), "R1 is unchanged"


async def test_a_standalone_part_is_replaced_still_standing_alone(store):
    async with opened(store, links=(OPTIONAL,)) as session:
        version = await session.add_graph(R1, result(R1))
        assert await session.replace_graph(R1, result(R1), version) != version, "replaced"


@pytest.mark.spec(
    "rp-aggregate-store",
    "Deleting a whole deletes its dependent parts",
    "a standalone part keeps out of the cascade",
)
async def test_a_standalone_part_keeps_out_of_the_cascade(store):
    async with opened(store, links=(OPTIONAL,)) as session:
        a1 = await session.add_graph(A1, audit(A1))
        await session.add_graph(R1, result(R1))
        await session.add_graph(R2, result(R2, A1))
        await session.remove(A1, a1)
        assert [await is_stored(session, r) for r in (R1, R2)] == [True, False], (
            "R2 went with A1 and R1 remains"
        )
