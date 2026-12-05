"""Moved to ``rdf_persistence_test_control.changed_tests``; this path goes in the next minor release."""

from rdf_persistence.testkit._moved import moved, run_as_main

with moved("changed_tests"):
    from rdf_persistence_test_control.changed_tests import *  # noqa: F403

if __name__ == "__main__":
    run_as_main("changed_tests")
