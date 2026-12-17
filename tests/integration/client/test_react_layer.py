"""The React layer's component tests, run by Vitest over the toy's generated ``rp_react/`` (react-layer D-3, D-10).

Needs Node 22 and ``make web-deps``; ``make test-client`` runs this folder.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
WEB = ROOT / "tests" / "fixtures" / "library" / "web"
TIMEOUT = 280  # seconds, under the 300 s test timeout

SPEC = ("rp-react-layer", "The layer reads the model from the service")


def run_vitest(path: str | None = None, only: tuple[str, str] | None = None) -> str:
    """Run ``npx --prefix <web project> vitest run`` once; fail without Node or on a failing test.

    ``only`` is a layer-tests file and a test name: Vitest then runs that test alone.
    """
    env = None if path is None else {"PATH": path}
    narrow = [] if only is None else [f"src/layer-tests/{only[0]}", "-t", re.escape(only[1])]
    try:
        done = subprocess.run(
            ["npx", "--prefix", str(WEB), "vitest", "run", "--reporter=verbose", *narrow],
            cwd=WEB,  # the web project's own config decides which tests Vitest collects
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=TIMEOUT,
        )
    except FileNotFoundError:
        pytest.fail("npx is not on PATH: install Node 22 or later to run the component tests")
    output = done.stdout + done.stderr
    assert done.returncode == 0, f"the component tests failed:\n{output}"
    return output


def run_one_vitest_test(file: str, name: str) -> None:
    """Run the one Vitest test; fail unless a test with exactly this title ran and passed.

    ``-t`` matches a substring and a name that matches nothing exits 0, so the verbose lines
    (``✓ file > suite > title 3ms``) are read: the title is the last segment, less the duration.
    """
    output = re.sub(r"\x1b\[[0-9;]*m", "", run_vitest(only=(file, name)))  # Vitest colours on CI
    titles = [
        re.sub(r"\s+\d+ms$", "", line.lstrip()[1:].strip()).split(" > ")[-1]
        for line in output.splitlines()
        if line.lstrip().startswith("✓")
    ]
    assert name in titles, f"{file} has no passing test titled {name!r}:\n{output}"


@pytest.mark.spec(*SPEC)
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_the_component_tests_pass() -> None:
    output = run_vitest()
    assert "layer-tests/shapes.test.ts" in output, f"the layer's tests did not run:\n{output}"
    assert "tests/client" not in output, f"Vitest collected the typed client's tests:\n{output}"


@pytest.mark.spec(*SPEC, "a field added to the model")
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_a_field_added_to_the_model_shows_an_input() -> None:  # TC-2.3-7
    # form.test.tsx's it.each title "shows what the served model holds, %s" with the row
    # ["with a property the model added", true] gives exactly this title.
    run_one_vitest_test(
        "form.test.tsx", "shows what the served model holds, with a property the model added"
    )


@pytest.mark.spec(*SPEC, "the toy's book")
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_the_toys_book_is_read_in_the_models_order() -> None:  # TC-1.4-1
    run_one_vitest_test(
        "shapes.test.ts", "reads the book's fields, with their kinds, in the model's order"
    )


@pytest.mark.spec(none="tooling")
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_a_vitest_test_that_does_not_exist_fails_the_narrow_run() -> None:
    with pytest.raises(AssertionError, match="no passing test titled"):
        run_one_vitest_test("shapes.test.ts", "reads the book's fields")  # a substring, not a title


@pytest.mark.spec(*SPEC, "two terms for one property")
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_two_terms_for_one_property_are_refused() -> None:  # TC-1.4-4
    run_one_vitest_test("shapes.test.ts", "refuses two terms for one path, naming both")


@pytest.mark.spec(
    "rp-react-layer", "Forms keep the service's rules", "an edit keeps what the form does not show"
)
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_an_edit_keeps_what_the_form_does_not_show() -> None:  # TC-2.3-3
    run_one_vitest_test(
        "form.test.tsx",
        "puts the body read with only the edited key replaced, against the version read",
    )


@pytest.mark.spec(
    "rp-react-layer", "Screens show only what the caller may do", "a reader opens a book"
)
@pytest.mark.slow
@pytest.mark.timeout(300)
def test_a_reader_is_offered_neither_edit_nor_delete() -> None:  # TC-2.5-2
    run_one_vitest_test("detail.test.tsx", "offers neither Edit nor Delete to a reader")


@pytest.mark.spec(*SPEC)
def test_a_missing_node_is_a_failure_that_says_to_install_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(pytest.fail.Exception, match="install Node 22"):
        run_vitest(path=str(tmp_path))
