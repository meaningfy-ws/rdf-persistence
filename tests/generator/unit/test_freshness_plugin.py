"""The pytest plugin that stops a session on stale or hand-edited generated output (PD-26)."""

import os
import shutil
import sys
from pathlib import Path

import pytest

from rdf_persistence_generation.cli import main
from rdf_persistence_generation.testkit import freshness
from tests.generator.unit.golden import (
    DEFAULT_HINT,
    INI,
    NAMED,
    PYPROJECT,
    SCHEMA,
    TEST,
    make_project,
)

pytestmark = pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")

CONFTEST = 'pytest_plugins = ["rdf_persistence_generation.testkit.freshness"]\n'


@pytest.fixture(scope="session")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The project, generated once per process before any ``pytester`` (#505).

    ``pytester`` takes the modules out of ``sys.modules`` that a test imported first, and the
    generator imports linkml's modules lazily; generating inside its window leaves a later run mixing
    two copies of a linkml module. A session fixture is set up before a function one.
    """
    return make_project(tmp_path_factory.mktemp("generated"))


@pytest.fixture
def session(pytester: pytest.Pytester, generated: Path) -> pytest.Pytester:
    """A rootdir with a generated project, the plugin enabled and one passing test."""
    shutil.copytree(generated, pytester.path, dirs_exist_ok=True)
    pytester.makeconftest(CONFTEST)
    pytester.makepyfile(test_it=TEST)
    return pytester


@pytest.mark.slow
def test_a_fresh_project_lets_the_tests_run(session: pytest.Pytester) -> None:
    session.runpytest().assert_outcomes(passed=1)


@pytest.mark.spec(
    "rp-generation",
    "Stale or edited generated output is detected",
    "a schema changed without regenerating",
)
@pytest.mark.slow
def test_a_schema_changed_without_regenerating_stops_the_session_before_any_test(
    session: pytest.Pytester,
) -> None:
    schema = session.path / "m.yaml"
    schema.write_text(SCHEMA + "# changed\n", encoding="utf-8")
    result = session.runpytest()
    assert result.ret == 1, "the session did not stop with exit code 1"
    result.stdout.fnmatch_lines(["*m.yaml*", f"*{DEFAULT_HINT}*"])
    assert "test_it" not in result.stdout.str(), "a test ran in a stale session"


@pytest.mark.slow
def test_a_hand_edited_generated_file_stops_the_session_and_is_named(
    session: pytest.Pytester,
) -> None:
    output = session.path / "app/domain/generated/m.py"
    output.write_text(output.read_text() + "# by hand\n", encoding="utf-8")
    result = session.runpytest()
    assert result.ret == 1, "the session did not stop with exit code 1"
    result.stdout.fnmatch_lines(["*app/domain/generated/m.py*"])


@pytest.mark.slow
def test_every_listed_project_is_checked(session: pytest.Pytester) -> None:
    other = make_project(session.path / "other")
    (other / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    session.makeini(INI)
    result = session.runpytest()
    assert result.ret == 1, "a stale second project did not stop the session"
    result.stdout.fnmatch_lines(["*other*m.yaml*"])


@pytest.mark.slow
def test_a_listed_project_without_targets_stops_the_session(session: pytest.Pytester) -> None:
    session.makeini(INI)
    result = session.runpytest()
    assert result.ret == 1, "a listed project that cannot be read did not stop the session"
    assert "other/pyproject.toml: no [tool.rp-generate]" in result.stdout.str(), (
        "the unreadable project is not named"
    )


def stop_text(session: pytest.Pytester) -> str:
    result = session.runpytest()
    assert result.ret == 1, "the session did not stop"
    return result.stdout.str()


@pytest.mark.spec(
    "rp-generation",
    "Stale or edited generated output is detected",
    "an application that names its own command",
)
@pytest.mark.slow
def test_an_entry_names_its_own_command_in_the_hint(session: pytest.Pytester) -> None:
    (session.path / "pyproject.toml").write_text(PYPROJECT + NAMED, encoding="utf-8")
    assert main(["--project", str(session.path / "pyproject.toml")]) == 0, (
        "a project with its own command in the hint is judged fresh"
    )
    (session.path / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    text = stop_text(session)
    assert "run `make generate-models` to regenerate, then commit the result" in text, (
        "the entry's command is not named"
    )
    assert "`rp-generate`" not in text, "the default is named beside the entry's command"


@pytest.mark.slow
def test_several_stale_projects_print_one_hint_naming_each_command_once(
    session: pytest.Pytester,
) -> None:
    other = make_project(session.path / "other")
    (other / "pyproject.toml").write_text(PYPROJECT + NAMED, encoding="utf-8")
    assert main(["--project", str(other / "pyproject.toml")]) == 0, (
        "the other project is judged fresh"
    )
    for folder in (session.path, other):
        (folder / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    session.makeini(INI)
    text = stop_text(session)
    assert text.count("to regenerate, then commit the result") == 1, "not exactly one hint"
    assert (
        "run `rp-generate` or `make generate-models` to regenerate, then commit the result" in text
    ), "a command is missing"


@pytest.mark.slow
def test_a_stale_project_and_a_configuration_error_hint_only_the_stale_command(
    session: pytest.Pytester,
) -> None:
    other = make_project(session.path / "other")
    (other / "pyproject.toml").write_text(PYPROJECT + "colour = 'red'\n", encoding="utf-8")
    (session.path / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    session.makeini(INI)
    text = stop_text(session)
    assert "colour" in text, "the configuration error is not named"
    assert text.count("to regenerate") == 1, "not exactly one hint"
    assert DEFAULT_HINT in text, "the stale project's command is not hinted"


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", "a configuration error"
)
@pytest.mark.slow
def test_a_configuration_error_beside_a_fresh_project_stops_the_session_without_a_hint(
    session: pytest.Pytester,
) -> None:
    other = make_project(session.path / "other")
    (other / "pyproject.toml").write_text(PYPROJECT + "colour = 'red'\n", encoding="utf-8")
    session.makeini(INI)
    text = stop_text(session)
    assert "colour" in text, "the configuration error is not named"
    assert "to regenerate" not in text, "a fresh project and an error suggest regenerating"


@pytest.mark.spec(
    "rp-generation", "Stale or edited generated output is detected", "a configuration error"
)
@pytest.mark.slow
def test_a_non_string_command_stops_the_session_naming_the_toml_key(
    session: pytest.Pytester,
) -> None:
    (session.path / "pyproject.toml").write_text(PYPROJECT + "regenerate-command = 3\n", "utf-8")
    text = stop_text(session)
    assert "regenerate-command" in text, "the TOML key is not named"
    assert "to regenerate" not in text, "a configuration error suggests regenerating"


@pytest.mark.spec(
    "rp-generation",
    "The freshness check runs once per parallel session",
    "a fresh tree on several workers",
)
def test_an_xdist_worker_does_not_check_again() -> None:
    """The controller checked before any worker started (PD-7), so a worker returns at once."""

    class Config:
        workerinput = {"workerid": "gw0"}

        def getini(self, name: str) -> list[str]:
            raise AssertionError(f"a worker read the ini option {name!r}")

    class Session:
        config = Config()

    freshness.pytest_sessionstart(Session())  # type: ignore[arg-type]


@pytest.mark.spec(
    "rp-generation",
    "The freshness check runs once per parallel session",
    "a stale tree on several workers",
)
@pytest.mark.slow
def test_a_stale_project_on_several_workers_stops_the_session_once(
    session: pytest.Pytester,
) -> None:
    (session.path / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    result = session.runpytest_subprocess("-n", "2")
    assert result.ret == 1, "the session did not stop with exit code 1"
    out = result.stdout.str()
    assert out.count("generated code is not fresh") == 1, f"not stopped exactly once:\n{out}"
    assert "gw0" not in out + result.stderr.str(), "a worker started on a stale tree"
    assert "test_it" not in out, "a test ran in a stale session"


COUNTING_CONFTEST = (
    CONFTEST
    + """
import os
from pathlib import Path

from rdf_persistence_generation import manifest
from rdf_persistence_generation.testkit import freshness

_checked = freshness._project_report


def _counted(project):
    log_dir = Path(__file__).parent / "logs"  # a folder of its own: the project folder is watched
    log_dir.mkdir(exist_ok=True)
    with (log_dir / "checks.log").open("a") as log:
        log.write(f"{project}\\n")
    return _checked(project)


freshness._project_report = _counted
if os.environ.get("RP_FAKE_LINKML"):
    manifest.linkml_version = freshness.linkml_version = lambda: os.environ["RP_FAKE_LINKML"]
"""
)


@pytest.mark.spec(
    "rp-generation",
    "The freshness check runs once per parallel session",
    "a fresh tree on several workers",
)
@pytest.mark.slow
def test_a_fresh_project_on_several_workers_is_checked_once(session: pytest.Pytester) -> None:
    session.makeconftest(COUNTING_CONFTEST)
    result = session.runpytest_subprocess("-n", "2")
    result.assert_outcomes(passed=1)
    checks = (session.path / "logs" / "checks.log").read_text().splitlines()
    assert len(checks) == 1, f"one listed project must be checked once in all, got {checks}"


SNAPSHOT = ".pytest_cache/rp-freshness.json"
FAKE_LINKML = "RP_FAKE_LINKML"


def checks_run(session: pytest.Pytester) -> int:
    """Run the session in a subprocess and count the full checks it made (the log is then emptied)."""
    # not runpytest_subprocess: it adds a numbered folder to the rootdir at each run, a watched folder
    result = session.run(sys.executable, "-m", "pytest")
    assert result.ret in (0, 1), f"the session crashed:\n{result.stdout.str()}"
    log = session.path / "logs" / "checks.log"
    count = len(log.read_text().splitlines()) if log.exists() else 0
    log.unlink(missing_ok=True)
    return count


@pytest.fixture
def warm(session: pytest.Pytester) -> pytest.Pytester:
    """A counting session whose snapshot is settled (the first run adds folders the next one sees)."""
    session.makeconftest(COUNTING_CONFTEST)
    for _ in range(2):
        checks_run(session)
    # TC-7's "unchanged files skip the check": every case below starts from this proof.
    assert checks_run(session) == 0, "a settled session still ran the check"
    return session


def touch(session: pytest.Pytester, _: pytest.MonkeyPatch) -> None:
    schema = session.path / "m.yaml"
    stat = schema.stat()
    os.utime(schema, ns=(stat.st_atime_ns, stat.st_mtime_ns + 5_000_000_000))


def add_file(session: pytest.Pytester, _: pytest.MonkeyPatch) -> None:
    (session.path / "added.yaml").write_text("x: 1\n", encoding="utf-8")


def delete_output(session: pytest.Pytester, _: pytest.MonkeyPatch) -> None:
    (session.path / "app/domain/generated/m.py").unlink()


def other_linkml(_: pytest.Pytester, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FAKE_LINKML, "0.0.1")


@pytest.mark.spec(
    "rp-generation",
    "The freshness check is skipped when nothing it reads changed",
    "nothing changed",
    part=True,
)
@pytest.mark.slow
@pytest.mark.parametrize(
    ("change", "checks"),
    [
        pytest.param(touch, 1, id="a touched input runs it"),
        pytest.param(add_file, 1, id="a file added beside an input runs it"),
        pytest.param(delete_output, 1, id="a deleted output runs it"),
        pytest.param(other_linkml, 1, id="another linkml version runs it"),
    ],
)
def test_the_check_runs_only_when_something_it_reads_changed(
    warm: pytest.Pytester,
    monkeypatch: pytest.MonkeyPatch,
    change: object,
    checks: int,
) -> None:
    change(warm, monkeypatch)  # type: ignore[operator]
    assert checks_run(warm) == checks, f"wrong number of full checks after: {change.__name__}"  # type: ignore[attr-defined]


@pytest.mark.spec(
    "rp-generation",
    "The freshness check is skipped when nothing it reads changed",
    "an input changed",
    part=True,
)
@pytest.mark.slow
def test_a_stale_tree_still_stops_a_session_with_a_snapshot(warm: pytest.Pytester) -> None:
    (warm.path / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    result = warm.runpytest_subprocess()
    assert result.ret == 1, "the stale session did not stop"
    result.stdout.fnmatch_lines(["*generated code is not fresh*", "*m.yaml*"])


@pytest.mark.spec("rp-generation", "The freshness check is skipped when nothing it reads changed")
@pytest.mark.slow
def test_a_failed_check_writes_no_snapshot(session: pytest.Pytester) -> None:
    (session.path / "m.yaml").write_text(SCHEMA + "# changed\n", encoding="utf-8")
    assert session.runpytest_subprocess().ret == 1, "the stale session did not stop"
    assert not (session.path / SNAPSHOT).exists(), "a failed check wrote a snapshot"


@pytest.mark.spec("rp-generation", "The freshness check is skipped when nothing it reads changed")
@pytest.mark.slow
def test_a_corrupt_snapshot_runs_the_check_and_is_replaced(warm: pytest.Pytester) -> None:
    (warm.path / SNAPSHOT).write_text("{not json", encoding="utf-8")
    assert checks_run(warm) == 1, "a corrupt snapshot did not run the check"
    assert checks_run(warm) == 0, "the corrupt snapshot was not replaced"
