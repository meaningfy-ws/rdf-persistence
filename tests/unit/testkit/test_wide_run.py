"""The wide-run guard stops a big single-process run outside make (TC-6, PD-4, DEC-5)."""

import pytest

pytestmark = pytest.mark.spec(
    "rp-testkit", "The testkit stops a wide run on one process outside make"
)

MESSAGE = (
    "{n} tests on one process outside make. Narrow to one test file, or run make test-changed; "
    "RP_WIDE_RUN=1 runs it anyway."
)
OK = "ok"
STOP = "stop"
OUTER_VARIABLES = ("MAKELEVEL", "CI", "RP_WIDE_RUN")


def _write_tests(pytester: pytest.Pytester, count: int, ini_limit: int | None) -> None:
    pytester.makeconftest('pytest_plugins = ["rdf_persistence_test_control.wide_run"]\n')
    if ini_limit is not None:
        pytester.makeini(f"[pytest]\nrp_wide_run_limit = {ini_limit}\n")
    pytester.makepyfile(
        test_many="import pytest\n\n"
        f"@pytest.mark.parametrize('i', range({count}))\ndef test_case(i):\n    pass\n"
    )


@pytest.mark.slow
@pytest.mark.parametrize(
    ("count", "ini_limit", "env", "args", "expected"),
    [
        (301, None, {}, [], STOP),
        (301, None, {}, ["-n", "1"], STOP),
        (301, None, {}, ["-p", "no:xdist"], STOP),
        (300, None, {}, [], OK),
        (301, None, {"MAKELEVEL": "1"}, [], OK),
        (301, None, {"CI": "true"}, [], OK),
        (301, None, {"RP_WIDE_RUN": "1"}, [], OK),
        (301, None, {}, ["-n", "2"], OK),
        (301, None, {}, ["--collect-only"], OK),
        (301, None, {}, ["-k", "case and (1 or 2)"], OK),
        (21, 20, {}, [], STOP),
    ],
    ids=[
        "over-limit",
        "n1",
        "no-xdist",
        "at-limit",
        "under-make",
        "in-ci",
        "allowed",
        "two-workers",
        "collect-only",
        "narrowed-by-k",
        "ini-limit-stops",
    ],
)
def test_guard_table(
    pytester: pytest.Pytester,
    monkeypatch: pytest.MonkeyPatch,
    count: int,
    ini_limit: int | None,
    env: dict[str, str],
    args: list[str],
    expected: str,
) -> None:
    for name in OUTER_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    _write_tests(pytester, count, ini_limit)

    result = pytester.runpytest_subprocess("-p", "no:cacheprovider", *args)

    output = result.stdout.str() + result.stderr.str()
    if expected == STOP:
        assert result.ret == 4, f"the run is stopped with the usage-error exit, got {result.ret}"
        assert MESSAGE.format(n=count) in output, "the message gives the count and the way out"
        assert "passed" not in output, "no test ran"
    else:
        assert result.ret in (0,), f"the run is let through, got exit {result.ret}"
        assert "tests on one process outside make" not in output, "no stop message"
