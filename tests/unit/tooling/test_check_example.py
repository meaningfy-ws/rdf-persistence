"""The runner docs/tools/check_example.py: the comparison of the story's output (masked UUIDs) and
the six steps, with `subprocess.run` replaced by a fake (toy-library-example D-2)."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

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

    def __call__(self, cmd, **kwargs):
        self.calls.append((tuple(cmd), kwargs))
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


def _run(tmp_path, monkeypatch, capsys, answers):
    (tmp_path / "try_it.expected").write_text(_EXPECTED)
    fake = FakeRun(answers)
    monkeypatch.setattr(check_example.subprocess, "run", fake)
    code = check_example.main(["check_example.py", str(tmp_path)])
    return code, capsys.readouterr().out, fake


def test_all_steps_green_prints_passed(tmp_path, monkeypatch, capsys):
    (tmp_path / "toy-key.pem").write_text("stale")

    code, out, fake = _run(tmp_path, monkeypatch, capsys, _green())

    assert code == 0, out
    assert out.strip() == "check-example: passed", "success is one line"
    assert not (tmp_path / "toy-key.pem").exists(), "the stale key is deleted"
    assert all(kw["cwd"] == tmp_path for _, kw in fake.calls), "every step runs in the example"
    accept = fake.calls[-1]
    assert accept[1]["input"] == check_example.ACCEPTS_TOKEN, "step 6 feeds the program on stdin"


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
