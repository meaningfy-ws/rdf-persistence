"""The runner docs/tools/check_example.py: the comparison of the story's output (masked UUIDs) and
the six steps, with `subprocess.run` replaced by a fake (toy-library-example D-2)."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-developer-checks",
    "The first tutorial's example runs as the page shows it, at the PR and at its pinned release",
)

_SPEC = importlib.util.spec_from_file_location(
    "check_example", Path(__file__).resolve().parents[3] / "docs/tools/check_example.py"
)
assert _SPEC, "the runner script was found"
assert _SPEC.loader, "the runner script has a loader"
check_example = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_example)

_UUID_A = "87cdd271-0000-4000-8000-000000000001"
_UUID_B = "11111111-2222-4333-8444-555555555555"
_EXPECTED = "library 201 /libraries/<uuid>\nada: in_review 200\nbook done\n"


@pytest.mark.spec(
    "rp-developer-checks",
    "The toy-library example runs as its tutorial shows it",
    "a run that differs only in its identifiers",
)
@pytest.mark.parametrize(
    ("expected", "actual", "message"),
    [
        (_EXPECTED, _EXPECTED.replace("<uuid>", _UUID_A), None),
        (_EXPECTED.replace("<uuid>", _UUID_A), _EXPECTED.replace("<uuid>", _UUID_B), None),
        (
            _EXPECTED,
            _EXPECTED.replace("<uuid>", _UUID_A).replace("in_review 200", "in_review 404"),
            "line 2: expected 'ada: in_review 200', got 'ada: in_review 404'",
        ),
        (
            _EXPECTED,
            "library 201 /libraries/<uuid>\nada: in_review 200\n",
            "line 3: expected 'book done', got nothing",
        ),
        (
            _EXPECTED,
            _EXPECTED + "extra\n",
            "line 4: expected nothing, got 'extra'",
        ),
    ],
)
def test_first_difference_masks_uuids_and_names_the_first_changed_line(expected, actual, message):
    assert check_example.first_difference(expected, actual) == message, (
        "only a UUID may differ; any other change names its line"
    )


class FakeRun:
    """Stands for `subprocess.run`: records each call, answers from a script by command."""

    def __init__(self, answers):
        self.answers = answers
        self.calls = []
        self.sources = []  # the example's pyproject.toml as each call saw it

    def __call__(self, cmd, **kwargs):
        self.calls.append((tuple(cmd), kwargs))
        pyproject = Path(kwargs["cwd"]) / "pyproject.toml"
        self.sources.append(pyproject.read_text() if pyproject.exists() else "")
        for tail, (code, out, err) in self.answers.items():
            if tuple(cmd[-len(tail) :]) == tail and len(cmd) >= len(tail):
                return subprocess.CompletedProcess(cmd, code, out, err)
        return subprocess.CompletedProcess(cmd, 0, "", "")


_SYNC = ("sync", "--locked")
_TRY_IT = ("python", "try_it.py")
_SIGN = ("python", "sign_token.py", "ada")
_ACCEPT = ("python", "-", "TOKEN")


def _green():
    return {
        _TRY_IT: (0, _EXPECTED.replace("<uuid>", _UUID_A), ""),
        _SIGN: (0, "TOKEN\n", ""),
        _ACCEPT: (0, "201\n", ""),
    }


def _run(tmp_path, monkeypatch, capsys, answers, *flags, pyproject=None):
    (tmp_path / "try_it.expected").write_text(_EXPECTED)
    if pyproject is not None:
        (tmp_path / "pyproject.toml").write_text(pyproject)
    fake = FakeRun(answers)
    monkeypatch.setattr(check_example.subprocess, "run", fake)
    code = check_example.main(["check_example.py", str(tmp_path), *flags])
    return code, capsys.readouterr().out, fake


_GIT_SOURCE = (
    'rdf-persistence = { git = "https://example.org/rp", tag = "v1.2.3" }'
    "  # x-release-please-version"
)
_GIT_PYPROJECT = f"[tool.uv.sources]\n{_GIT_SOURCE}\n"
_CONFIGURED = (
    '[tool.uv.sources]\nrdf-persistence = { path = "../..", editable = true }\n'
    + '[tool.check-example]\nkey_file = "first-key.pem"\n'
    + '[tool.check-example.token_check]\npath = "/shelves"\nbody = { label = "A" }\nstatus = 200\n'
)
_REPO_ROOT = Path(check_example.__file__).resolve().parents[2]


@pytest.mark.spec(
    "rp-developer-checks",
    "The toy-library example runs as its tutorial shows it",
    "a token from another process",
)
def test_all_steps_green_prints_passed(tmp_path, monkeypatch, capsys):
    (tmp_path / "toy-key.pem").write_text("stale")

    code, out, fake = _run(tmp_path, monkeypatch, capsys, _green())

    assert code == 0, out
    assert out.strip() == "check-example: passed", "success is one line"
    assert not (tmp_path / "toy-key.pem").exists(), "the stale key is deleted"
    assert all(kw["cwd"] == tmp_path for _, kw in fake.calls), "every step runs in the example"
    assert fake.calls[0][0] == ("uv", "sync", "--locked"), "a path example syncs locked"
    accept = fake.calls[-1]
    assert "/libraries" in accept[1]["input"], "step 6 feeds the default request on stdin"
    assert "201" not in accept[1]["input"], "the status is compared by the runner, not the program"


@pytest.mark.spec(
    "rp-developer-checks",
    "The first tutorial's example runs as the page shows it, at the PR and at its pinned release",
    "the example in step with both",
)
@pytest.mark.parametrize(
    ("flags", "rewritten"),
    [((), True), (("--against=tree",), True), (("--against=release",), False)],
)
def test_a_git_source_runs_in_a_copy_unlocked_and_only_tree_mode_rewrites_it(
    tmp_path, monkeypatch, capsys, flags, rewritten
):
    code, out, fake = _run(
        tmp_path, monkeypatch, capsys, _green(), *flags, pyproject=_GIT_PYPROJECT
    )

    assert code == 0, out
    assert all(kw["cwd"] != tmp_path for _, kw in fake.calls), "the original is left alone"
    assert (tmp_path / "pyproject.toml").read_text() == _GIT_PYPROJECT, "the original is unchanged"
    assert all("--locked" not in cmd for cmd, _ in fake.calls), "a git example has no lock"
    local = f'rdf-persistence = {{ path = "{_REPO_ROOT}", editable = true }}'
    assert (local in fake.sources[0]) is rewritten, "tree mode points the source at this checkout"
    assert (_GIT_SOURCE in fake.sources[0]) is not rewritten, "release mode keeps the tag"


def test_tree_mode_fails_when_the_source_line_cannot_be_matched(tmp_path, monkeypatch, capsys):
    table_form = (
        '[tool.uv.sources.rdf-persistence]\ngit = "https://example.org/rp"\ntag = "v1.2.3"\n'
    )

    code, out, fake = _run(
        tmp_path, monkeypatch, capsys, _green(), "--against=tree", pyproject=table_form
    )

    assert code == 1, "an unmatched source exits 1"
    assert out.splitlines()[0].startswith("check-example: tree mode: "), "the step is named"
    assert "single-line" in out.splitlines()[0], "the reason names the single-line source"
    assert not fake.calls, "no uv step ran against the pinned release"


def test_release_mode_refuses_a_path_example(tmp_path, monkeypatch, capsys):
    code, out, fake = _run(tmp_path, monkeypatch, capsys, _green(), "--against=release")

    assert code == 1, "a refusal exits 1"
    assert "release mode needs a git-tag source" in out.splitlines()[0], "the reason is stated"
    assert out.startswith("check-example: "), "the line names the runner"
    assert not fake.calls, "nothing ran"


def test_the_example_configures_its_key_file_and_token_request(tmp_path, monkeypatch, capsys):
    answers = _green()
    answers[_ACCEPT] = (0, "200\n", "")
    (tmp_path / "first-key.pem").write_text("stale")
    (tmp_path / "toy-key.pem").write_text("not ours")

    code, out, fake = _run(tmp_path, monkeypatch, capsys, answers, pyproject=_CONFIGURED)

    assert code == 0, out
    assert not (tmp_path / "first-key.pem").exists(), "the configured key file is deleted"
    assert (tmp_path / "toy-key.pem").exists(), "the default key file is left alone"
    program = fake.calls[-1][1]["input"]
    assert "/shelves" in program, "the configured path is requested"
    assert '"label": "A"' in program, "the configured body is sent"
    assert "/libraries" not in program, "the default request is replaced"


@pytest.mark.spec(
    "rp-developer-checks",
    "The first tutorial's example runs as the page shows it, at the PR and at its pinned release",
    "the page teaches what the release lacks",
)
def test_a_failing_step_in_release_mode_names_the_step(tmp_path, monkeypatch, capsys):
    answers = _green()
    answers[_SIGN] = (1, "", "boom")

    code, out, _ = _run(
        tmp_path, monkeypatch, capsys, answers, "--against=release", pyproject=_GIT_PYPROJECT
    )

    assert code == 1, "the failing step exits 1"
    assert out.splitlines()[0] == "check-example: sign_token.py: exit 1", "the step is named"


@pytest.mark.spec(
    "rp-developer-checks",
    "The toy-library example runs as its tutorial shows it",
    "a toolkit change breaks the tutorial",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "The first tutorial's example runs as the page shows it, at the PR and at its pinned release",
    "a toolkit change breaks the first hour",
)
def test_a_failing_try_it_reports_the_difference_first_then_the_stderr_tail(
    tmp_path, monkeypatch, capsys
):
    stderr = "\n".join(f"trace {i}" for i in range(30))
    answers = _green()
    answers[_TRY_IT] = (1, f"library 201 /libraries/{_UUID_A}\nada: in_review 404\n", stderr)

    code, out, _ = _run(tmp_path, monkeypatch, capsys, answers)

    assert code == 1, "a failing story exits 1"
    first = out.splitlines()[0]
    assert first == (
        "check-example: try_it.py: line 2: expected 'ada: in_review 200', got 'ada: in_review 404'"
    ), "the difference comes before the exit code"
    assert "trace 29" in out, "the stderr tail is shown"
    assert "trace 10" in out, "the tail reaches back 20 lines"
    assert "trace 9\n" not in out, "only the last 20 lines are shown"


@pytest.mark.spec(
    "rp-developer-checks",
    "The toy-library example runs as its tutorial shows it",
    "a stale example lock",
)
@pytest.mark.parametrize(
    ("step", "answer", "expected_text"),
    [
        (_SYNC, (1, "", "lock stale"), "run make lock"),
        (_ACCEPT, (0, "401\n", ""), "401"),
    ],
)
def test_a_failing_step_is_named_and_exits_1(
    tmp_path, monkeypatch, capsys, step, answer, expected_text
):
    answers = _green()
    answers[step] = answer

    code, out, _ = _run(tmp_path, monkeypatch, capsys, answers)

    assert code == 1, "the first failing step exits 1"
    assert out.startswith("check-example: "), "the failure line names the runner"
    assert expected_text in out.splitlines()[0], "the reason says what to do or what came back"
