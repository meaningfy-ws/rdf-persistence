"""Moved to ``rdf_persistence_test_control.run_queue``; this path goes in the next minor release."""

from rdf_persistence.testkit._moved import moved, run_as_main

with moved("run_queue"):
    from rdf_persistence_test_control.run_queue import *  # noqa: F403

if __name__ == "__main__":
    run_as_main("run_queue")
