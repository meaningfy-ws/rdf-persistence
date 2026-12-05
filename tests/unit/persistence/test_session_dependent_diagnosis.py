"""The diagnosis of a refused commit names a gone whole or a late part, before anything else
(dependent-aggregates PD-3, PD-7, PD-11; A-5): gone whole, then late part, then the versions, then
the store's other causes. Each test asserts the exception type and what it names.
"""

import pytest

from rdf_persistence.core.domain.exceptions import Conflict, NotFound
from tests.unit.persistence.dependent_helpers import (
    A1,
    A2,
    A3,
    O1,
    OTHER,
    R1,
    R2,
    R3,
    audit,
    is_stored,
    names,
    new_store,
    opened,
    result,
)

pytestmark = pytest.mark.spec(
    "rp-aggregate-store",
    "A dependent part is written only while its whole exists",
    confidence="medium",
)


@pytest.fixture
async def store():
    return await new_store()


async def test_a_gone_whole_is_named_before_a_stale_replace(store):
    async with opened(store) as session, opened(store, "ben") as other:
        await session.add_graph(A1, audit(A1))
        old = await session.add_graph(O1, audit(O1, OTHER))
        _, _, a1_version = await other.get_graph(A1)

        async def overtake() -> None:
            await other.remove(A1, a1_version)
            await other.replace_graph(O1, audit(O1, OTHER), old)

        with pytest.raises(NotFound) as error:
            async with session.transaction() as transaction:
                await transaction.replace_graph(O1, audit(O1, OTHER), old)
                await transaction.add_graph(R1, result(R1, A1))
                store.before_update = overtake
        assert names(error.value, A1), "the NotFound names the whole, not the stale replace"
        assert not await is_stored(session, R1), "the part was not written"


@pytest.mark.spec("rp-aggregate-store", "A dependent part is written only while its whole exists")
async def test_a_whole_that_changed_class_is_not_found(store):
    async with opened(store) as session, opened(store, "ben") as other:
        await session.add_graph(A1, audit(A1))
        _, _, a1_version = await other.get_graph(A1)

        async def change_class() -> None:
            await other.replace_graph(A1, audit(A1, OTHER), a1_version)

        store.before_update = change_class
        with pytest.raises(NotFound) as error:
            await session.add_graph(R1, result(R1, A1))
        assert names(error.value, A1), "the NotFound names the whole of the wrong class"


@pytest.mark.spec(
    "rp-aggregate-store",
    "Deleting a whole deletes its dependent parts",
    "a part written during the delete",
)
async def test_a_part_added_after_the_delete_was_collected_is_a_conflict_naming_the_whole(store):
    async with opened(store) as session, opened(store, "ben") as other:
        version = await session.add_graph(A1, audit(A1))

        async def add_part() -> None:  # after the cascade read the parts of A1
            await other.add_graph(R2, result(R2, A1))

        store.before_update = add_part
        with pytest.raises(Conflict) as error:
            async with session.transaction() as transaction:
                await transaction.remove(A1, version)
        assert error.value.iris == (A1,), "the Conflict names the removed root"
        assert "lost a race" not in str(error.value), "it is no generic lost race"
        assert await is_stored(session, A1), "nothing was removed"


@pytest.mark.spec(
    "rp-aggregate-store", "Deleting a whole deletes its dependent parts", confidence="medium"
)
async def test_a_removal_with_no_part_written_since_goes_through(store):
    async with opened(store) as session:
        version = await session.add_graph(A1, audit(A1))
        await session.remove(A1, version)
        assert not await is_stored(session, A1), "the whole was removed"


async def test_a_gone_whole_is_named_before_a_late_part(store):
    async with opened(store) as session, opened(store, "ben") as other:
        await session.add_graph(A1, audit(A1))
        a2_version = await session.add_graph(A2, audit(A2))
        _, _, a1_version = await other.get_graph(A1)

        async def remove_whole_and_add_part() -> None:  # after the cascade read the parts of A2
            await other.remove(A1, a1_version)
            await other.add_graph(R2, result(R2, A2))

        with pytest.raises(NotFound) as error:
            async with session.transaction() as transaction:
                await transaction.add_graph(R1, result(R1, A1))
                await transaction.remove(A2, a2_version)
                store.before_update = remove_whole_and_add_part
        assert names(error.value, A1), "the gone whole comes first"


@pytest.mark.spec(
    "rp-aggregate-store", "Deleting a whole deletes its dependent parts", confidence="medium"
)
async def test_a_late_part_is_named_before_a_stale_replace(store):
    async with opened(store) as session, opened(store, "ben") as other:
        a1_version = await session.add_graph(A1, audit(A1))
        old = await session.add_graph(O1, audit(O1, OTHER))
        await other.replace_graph(O1, audit(O1, OTHER), old)

        async def add_part() -> None:  # after the cascade read the parts of A1
            await other.add_graph(R2, result(R2, A1))

        store.before_update = add_part
        with pytest.raises(Conflict) as error:
            async with session.transaction() as transaction:
                await transaction.replace_graph(O1, audit(O1, OTHER), old)
                await transaction.remove(A1, a1_version)
        assert error.value.iris == (A1,), "the late part comes before the stale replace"


def after_versions(store) -> list[str]:
    """The queries the diagnosis sent after it read the versions of the graphs (PD-2 of
    session-and-converter-structure): one per diagnosis, whatever the number of roots or wholes."""
    queries = store.sent("query")
    last = max(i for i, text in enumerate(queries) if text.startswith("SELECT ?g ?version"))
    return queries[last + 1 :]


@pytest.mark.spec(
    "rp-aggregate-store", "Deleting a whole deletes its dependent parts", confidence="medium"
)
async def test_late_parts_of_three_roots_are_diagnosed_by_one_query_naming_the_first_reported(
    store,
):
    async with opened(store) as session, opened(store, "ben") as other:
        versions = {a: await session.add_graph(a, audit(a)) for a in (A1, A2, A3)}

        async def add_parts() -> None:  # the store reports the second and the third root only
            await other.add_graph(R2, result(R2, A2))
            await other.add_graph(R3, result(R3, A3))

        with pytest.raises(Conflict) as error:
            async with session.transaction() as transaction:
                for root, version in versions.items():
                    await transaction.remove(root, version)
                store.before_update = add_parts
        assert error.value.iris == (A2,), "the first root, in sorted order, the store reports"
        assert len(after_versions(store)) == 1, "one query serves all the roots"


async def test_gone_wholes_needing_the_class_check_are_diagnosed_by_one_query(store):
    async with opened(store) as session, opened(store, "ben") as other:
        await session.add_graph(A1, audit(A1))
        await session.add_graph(A2, audit(A2))
        _, _, a2_version = await other.get_graph(A2)

        async def change_class() -> None:  # A2 is of no whole class now, A1 still is
            await other.replace_graph(A2, audit(A2, OTHER), a2_version)

        with pytest.raises(NotFound) as error:
            async with session.transaction() as transaction:
                await transaction.add_graph(R1, result(R1, A1))
                await transaction.add_graph(R2, result(R2, A2))
                store.before_update = change_class
        assert names(error.value, A2), "the first whole the store does not hold names the error"
        assert len(after_versions(store)) == 1, "one query serves all the wholes"


async def test_a_whole_gone_by_version_sends_no_diagnosis_query(store):
    async with opened(store) as session, opened(store, "ben") as other:
        await session.add_graph(A1, audit(A1))
        _, _, a1_version = await other.get_graph(A1)

        async def remove_whole() -> None:
            await other.remove(A1, a1_version)

        with pytest.raises(NotFound):
            async with session.transaction() as transaction:
                await transaction.add_graph(R1, result(R1, A1))
                store.before_update = remove_whole
        assert after_versions(store) == [], "no version, no class check"
