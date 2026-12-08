"""The React layer's component tests, run by Vitest over the toy's generated ``rp_react/`` (react-layer D-3, D-10).

Needs Node 20 and ``make web-deps``; ``make test-client`` runs this folder.
"""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
WEB = ROOT / "tests" / "fixtures" / "library" / "web"
TIMEOUT = 280  # seconds, under the 300 s test timeout

SPEC = ("rp-react-layer", "The layer reads the model from the service")


def run_vitest(path: str | None = None) -> str:
    """Run ``npx --prefix <web project> vitest run`` once; fail without Node or on a failing test."""
    env = None if path is None else {"PATH": path}
    try:
        done = subprocess.run(
            ["npx", "--prefix", str(WEB), "vitest", "run", "--reporter=verbose"],
            cwd=WEB,  # the web project's own config decides which tests Vitest collects
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=TIMEOUT,
        )
    except FileNotFoundError:
        pytest.fail("npx is not on PATH: install Node 20 or later to run the component tests")
    output = done.stdout + done.stderr
    assert done.returncode == 0, f"the component tests failed:\n{output}"
    return output


@pytest.mark.spec(*SPEC)
@pytest.mark.spec(*SPEC, "a field added to the model")  # form.test.tsx, TC-2.3-7
@pytest.mark.spec(*SPEC, "two terms for one property")  # shapes.test.ts, TC-1.4-4
@pytest.mark.spec(
    "rp-react-layer", "Forms keep the service's rules", "an edit keeps what the form does not show"
)
@pytest.mark.spec(
    "rp-react-layer", "Screens show only what the caller may do", "a reader opens a book"
)
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_the_component_tests_pass() -> None:
    output = run_vitest()
    assert "layer-tests/shapes.test.ts" in output, f"the layer's tests did not run:\n{output}"
    assert "tests/client" not in output, f"Vitest collected the typed client's tests:\n{output}"


@pytest.mark.spec(*SPEC)
def test_a_missing_node_is_a_failure_that_says_to_install_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(pytest.fail.Exception, match="install Node 20"):
        run_vitest(path=str(tmp_path))
