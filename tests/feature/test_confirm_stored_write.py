"""Steps of ``confirm_stored_write.feature``: a replacement whose confirming read meets a store fault,
over the toy service (confirm-stored-write 1.3).

The world and the relay's waiting are those of ``test_testkit_faults``.
"""

import pytest
from pytest_bdd import given, scenarios, then, when

from rdf_persistence.core.domain.exceptions import StoreUnavailable
from rdf_persistence.testkit import wait_until_async
from tests.feature.test_testkit_faults import RELAY_TIMEOUT, Faults
from tests.toy_service import ADA, DUNE_BODY, assert_problem

REQUIREMENT = (
    "rp-aggregate-store",
    "A commit that cannot be confirmed is not reported as a store fault",
)
SPEC_SCENARIOS = {
    "The store fails once after the write": pytest.mark.spec(*REQUIREMENT, "a fault at one moment"),
    "The store keeps failing after the write": pytest.mark.spec(*REQUIREMENT, "over the HTTP API"),
}

scenarios("confirm_stored_write.feature")

LABEL = "Dune Messiah"


@pytest.fixture
def faults():
    made = Faults()
    yield made
    made.close()


@given("a service over the fake store with its relay running")
def _service(faults):
    faults.run(faults.open())


async def replace_with_faulting_reads(faults: Faults, times: int) -> None:
    """``PUT`` the book while the first ``times`` reads after its update fail, then ``GET`` it."""
    scene = faults.scene
    store = scene.service.store

    async def fail() -> None:
        store.after_update = None
        store.on("query", StoreUnavailable("down"), times=times)

    async with faults.kit.relay.paused():
        before = await faults.pending()
        store.after_update = fail
        faults.answers.append(
            await scene.http.put(
                scene.book,
                json={**DUNE_BODY, "label": LABEL},
                headers=scene.headers(ADA, **{"If-Match": scene.book_etag}),
            )
        )
        faults.answers.append(await scene.http.get(scene.book, headers=scene.headers(ADA)))
        faults.unrelayed = list((await faults.pending()) - before)
        # an unconfirmed commit wakes nobody: ask for the round the interval would bring in 5 s
        faults.kit.relay.wake()


@when(
    "inside a paused relay the store is told to fail the first read after the next update and a book is replaced"
)
def _fails_once(faults):
    faults.run(replace_with_faulting_reads(faults, times=1))


@when(
    "inside a paused relay the store is told to fail the first two reads after the next update and a book is replaced"
)
def _keeps_failing(faults):
    faults.run(replace_with_faulting_reads(faults, times=2))


@then(
    "the replacement is answered 200 with a new version and a read of the book shows the new label"
)
def _answered_200(faults):
    put, got = faults.answers
    assert put.status_code == 200, put.text
    assert put.headers["etag"] != faults.scene.book_etag, "a new version"
    assert got.headers["etag"] == put.headers["etag"], "the answered version is the stored one"
    assert got.json()["label"] == LABEL, "the new label is stored"


@then(
    "the replacement is answered 503 unavailable, a read of the book shows the new label at a new version and, after the block, its activity is relayed"
)
def _answered_503(faults):
    put, got = faults.answers
    assert_problem(put, 503, "unavailable")
    assert got.json()["label"] == LABEL, "the new label is stored"
    assert got.headers["etag"] != faults.scene.book_etag, "at a new version"
    [activity] = faults.unrelayed  # pending while the relay was kept out

    async def none_pending() -> bool:
        return not await faults.pending()

    faults.run(wait_until_async(none_pending, "the relay marks it", timeout=RELAY_TIMEOUT))
    assert faults.run(faults.relayed(activity)), "its activity is relayed"
