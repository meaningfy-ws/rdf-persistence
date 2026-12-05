"""A pytest plugin that stops a wide single-process run outside make (PD-4, DEC-5).

A consumer project enables it in its root conftest::

    pytest_plugins = ["rdf_persistence_test_control.wide_run"]

and may set the limit in its ini file (default 300)::

    [pytest]
    rp_wide_run_limit = 300

After collection and deselection, the session stops with exit code 4 (usage error), before any
test runs, when all hold: ``MAKELEVEL`` is unset, ``CI`` is unset, ``RP_WIDE_RUN`` is not ``1``,
the process is not an xdist worker, fewer than two xdist workers are asked for (or xdist is not
loaded), the run is not ``--collect-only``, and more tests than the limit remain.
"""

import os

import pytest

DEFAULT_LIMIT = 300
ALLOW = "1"  # the value of RP_WIDE_RUN that lets a wide run through
PARALLEL = 2  # xdist workers from which a run is no longer one process
MESSAGE = (
    "{n} tests on one process outside make. Narrow to one test file, or run make test-changed; "
    "RP_WIDE_RUN=1 runs it anyway."
)


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register the ini option holding the largest run allowed on one process."""
    parser.addini(
        "rp_wide_run_limit",
        help="most tests one process may run outside make, CI and RP_WIDE_RUN=1",
        default=str(DEFAULT_LIMIT),
    )


def _workers(config: pytest.Config) -> int:
    """The xdist worker count asked for; ``None``, 0 and 1 (or no xdist) count as one."""
    return max(int(config.getoption("numprocesses", default=None) or 0), 1)


def _stop_if_wide(config: pytest.Config, count: int) -> None:
    """Exit with the usage error when ``count`` tests would run on one process outside make."""
    environ = os.environ  # noqa: TID251 -- a pytest switch of the test process, not service config
    if (
        environ.get("MAKELEVEL")
        or environ.get("CI")
        or environ.get("RP_WIDE_RUN") == ALLOW
        or _workers(config) >= PARALLEL
        or config.getoption("collectonly", default=False)
    ):
        return
    if count > int(config.getini("rp_wide_run_limit")):
        pytest.exit(MESSAGE.format(n=count), returncode=pytest.ExitCode.USAGE_ERROR)


def pytest_collection_finish(session: pytest.Session) -> None:
    """Stop a plain single-process session (no xdist controller) that is too wide."""
    if hasattr(session.config, "workerinput"):
        return
    if session.config.pluginmanager.has_plugin("dsession"):
        return  # `-n 1`: the controller collects nothing, `_ControllerCount` counts instead
    _stop_if_wide(session.config, len(session.items))


class _ControllerCount:
    """Under ``-n 1`` the xdist controller learns the count from its one worker."""

    def __init__(self, config: pytest.Config) -> None:
        self._config = config

    def pytest_xdist_node_collection_finished(self, node: object, ids: list[str]) -> None:
        _stop_if_wide(self._config, len(ids))


def pytest_configure(config: pytest.Config) -> None:
    """Count at the xdist controller, the one place that sees a ``-n 1`` run's tests."""
    if config.pluginmanager.has_plugin("xdist") and not hasattr(config, "workerinput"):
        config.pluginmanager.register(_ControllerCount(config), "rp_wide_run_controller_count")
