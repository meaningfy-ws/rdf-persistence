"""Moved to ``rdf_persistence_test_control.wide_run``; this path goes in the next minor release.

The star import brings the ``pytest_*`` hooks pytest finds when this path is loaded with ``-p``.
"""

from rdf_persistence.testkit._moved import moved

with moved("wide_run"):
    from rdf_persistence_test_control.wide_run import *  # noqa: F403
