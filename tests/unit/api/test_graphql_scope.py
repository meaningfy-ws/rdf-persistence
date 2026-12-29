"""The scope of one GraphQL request on its own: what it counts, and what it reads by id and class."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any, cast

import pytest

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.graphql_scope import RequestScope
from rdf_persistence.core.domain.exceptions import QueryRefused
from tests.scene import Scene
from tests.toy_service import ADA, principal_of
from tests.unit.api.graphql_writes import library, settings

AROUND = "GraphQL reads what hangs on an aggregate"
IN_BUDGET = pytest.mark.spec("rp-graphql-surface", AROUND, "ten lists in one request")

ADA_CALLER = VerifiedCaller(principal=principal_of(ADA), agent=None, global_roles=None)


class SharedCall:
    """A fake toolkit read: it notes when it starts and ends, and answers its name."""

    def __init__(self, name: str, log: list[str]) -> None:
        self.name, self.log = name, log

    async def __call__(self, *_given: Any) -> str:
        self.log.append(f"{self.name} starts")
        await asyncio.sleep(0)
        self.log.append(f"{self.name} ends")
        return self.name


def bare_scope(budget: int) -> RequestScope:
    """A scope that may read ``budget`` aggregates, over no store."""
    kit = SimpleNamespace(
        toolkit=settings(max_aggregates=budget), documents=SimpleNamespace(aggregates={})
    )
    return RequestScope(cast(ServiceKit, kit), ADA_CALLER, cast(Any, None), cast(Any, None))


@asynccontextmanager
async def reading(budget: int) -> AsyncIterator[tuple[Scene, RequestScope]]:
    """The scene (one book) and the scope of a request of ada's that may read ``budget`` aggregates."""
    async with library(max_aggregates=budget) as scene:
        kit = scene.service.kit
        access = await kit.gate.entry(ADA_CALLER, scene.tenant_iri.rsplit("/", 1)[-1])
        async with kit.checked_session(ADA_CALLER, access) as session:
            yield scene, RequestScope(kit, ADA_CALLER, access, session)


@IN_BUDGET
async def test_a_run_counts_one_and_is_refused_before_its_call_past_the_budget() -> None:
    log: list[str] = []
    scope = bare_scope(2)
    answers = [await scope.run(SharedCall(name, log), {}) for name in ("a", "b")]
    assert answers == ["a", "b"], "each run answers its call's value and counts one"
    with pytest.raises(QueryRefused, match="more than 2 aggregates"):
        await scope.run(SharedCall("c", log), {})
    assert "c starts" not in log, "the refused call is not made"


@IN_BUDGET
async def test_runs_of_sibling_fields_go_one_after_the_other() -> None:
    log: list[str] = []
    scope = bare_scope(2)
    await asyncio.gather(scope.run(SharedCall("a", log), {}), scope.run(SharedCall("b", log), {}))
    assert log == ["a starts", "a ends", "b starts", "b ends"], "one lock holds both"


@IN_BUDGET
@pytest.mark.parametrize("by_iri", [False, True], ids=["class-name", "class-iri"])
async def test_an_aggregate_is_read_by_its_id_and_class_and_counted(by_iri: bool) -> None:
    async with reading(1) as (scene, scope):
        stated = scene.service.kit.view.get_uri("Book", expand=True) if by_iri else "Book"
        found = await scope.aggregate_at(scene.book_iri, stated)
        assert found is not None, "a served class holds it"
        assert (found["id"], found["label"]) == (scene.book_iri, "Dune"), "the book as served"
        with pytest.raises(QueryRefused):
            await scope.run(SharedCall("next", []), {})


@pytest.mark.spec("rp-graphql-surface", AROUND)
@pytest.mark.parametrize(
    "stated",
    ["Chapter", "Nothing", "https://example.org/ns/none#Nothing"],
    ids=["not-served", "unknown-name", "unknown-iri"],
)
async def test_an_item_of_no_served_class_is_none_with_nothing_read(stated: str) -> None:
    async with reading(1) as (scene, scope):
        before = len(scene.service.store.sent("query"))
        assert await scope.aggregate_at(scene.book_iri, stated) is None, "no served class holds it"
        assert len(scene.service.store.sent("query")) == before, "the store is not asked"
        assert await scope.run(SharedCall("next", []), {}) == "next", "nothing was counted"
