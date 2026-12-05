"""Moved to ``rdf_persistence_test_control.selection_data``; this path goes in the next minor release."""

from rdf_persistence.testkit._moved import moved, run_as_main

with moved("selection_data"):
    from rdf_persistence_test_control.selection_data import *  # noqa: F403

if __name__ == "__main__":
    run_as_main("selection_data")
