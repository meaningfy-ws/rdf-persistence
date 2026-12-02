"""The race helper counts the whole race against one deadline (frame-race-deadline PD-1, #703)."""

import threading

from tests.pyld_race import RACE_TIMEOUT, race


def test_a_thread_still_running_at_the_deadline_is_reported_with_where_it_waits() -> None:
    released = threading.Event()
    try:
        failures = race(released.wait, threads=2, calls=1, timeout=0)
    finally:
        released.set()
    assert [type(failure) for failure in failures] == [TimeoutError, TimeoutError], (
        "each thread alive at the deadline is one TimeoutError"
    )
    assert "in wait" in str(failures[0]), (
        "the report shows the threads' stacks, so a hang names where it waits"
    )


def test_a_race_that_ends_within_the_deadline_reports_nothing() -> None:
    failures = race(lambda: None, threads=2, calls=3, timeout=RACE_TIMEOUT)
    assert failures == [], "no call failed, no thread outlived the race"
