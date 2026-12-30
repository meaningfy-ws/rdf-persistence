"""Steps of ``testkit_faults.feature``: an aimed fault and a held write, over the toy service (consumer-test-gaps 1.1).

Both scenarios belong to the requirements of ``rp-testkit`` named in the feature's ``# spec:`` lines. The
toy service's client skips the app's lifespan, so each scenario enters it itself: only then the relay
runs, and only then is there something for ``kit.relay.paused()`` to keep out. Nothing sleeps.
"""

import pytest
from pytest_bdd import given, scenarios, then, when

from tests.feature.faults_steps import RUNS, Faults
from tests.toy_service import ADA, assert_problem

pytestmark = pytest.mark.spec(
    "rp-testkit", "A fault test can keep the relay out", "the request takes the armed fault"
)
SPEC_SCENARIOS = {
    "Two writers at one version": pytest.mark.spec(
        "rp-testkit", "A test can hold concurrent writes", "two writers at one version"
    ),
    "A change planted between a read and a write": pytest.mark.spec(
        "rp-testkit",
        "A test can plant a change between a read and a write",
        "a change planted after a read",
    ),
}

scenarios("testkit_faults.feature")


@pytest.fixture
def faults():
    made = Faults()
    yield made
    made.close()


@given("a service over the fake store with its relay running")
def _service(faults):
    faults.run(faults.open())


@when(
    "inside a paused relay a commit leaves an activity pending, the store is told to fail and a book is posted, twenty times"
)
def _aimed(faults):
    faults.run(faults.aim_a_fault())


@then(
    "every post is answered 503 unavailable and, after the block, each pending activity is relayed"
)
def _answered_503(faults):
    assert len(faults.answers) == RUNS, "every run posted"
    for answer in faults.answers:
        assert_problem(answer, 503, "unavailable")
    assert faults.unrelayed == [], "every activity pending in the block was relayed after it"


@when(
    "inside a paused relay another user's replacement of a book is planted after its read, the book is read and then replaced at the version read, twenty times"
)
def _planted(faults):
    faults.run(faults.plant_a_change())


@then("every replacement is answered 409 conflict")
def _every_replacement_conflicts(faults):
    assert len(faults.answers) == RUNS, "every run replaced"
    for answer in faults.answers:
        assert_problem(answer, 409, "conflict")


@when(
    "two requests replace the same book at the same version at once, the relay paused and the store's update held"
)
def _two_writers(faults):
    faults.run(faults.replace_twice())


@then("one is answered 200 and the other 409 conflict, and the stored book is the winner's")
def _one_wins(faults):
    won, lost = sorted(faults.answers, key=lambda a: a.status_code)
    assert (won.status_code, lost.status_code) == (200, 409), "one commits, the other conflicts"
    assert_problem(lost, 409, "conflict")

    async def stored():
        scene = faults.scene
        return await scene.http.get(scene.book, headers=scene.headers(ADA))

    kept = faults.run(stored())
    assert kept.headers["etag"] == won.headers["etag"], "the stored version is the winner's"
    assert kept.json()["label"] == won.json()["label"], "the stored book is the winner's"
