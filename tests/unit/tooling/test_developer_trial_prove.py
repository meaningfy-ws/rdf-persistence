"""The proof of the checks, `docs/tools/developer_trial/trial.py prove`, with its one Docker function
replaced by a fake (developer-trial-pilot D-3)."""

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-developer-trial",
    "A hidden check decides by what a client sees",
    "The checks are proven without a model",
)

_SPEC = importlib.util.spec_from_file_location(
    "developer_trial",
    Path(__file__).resolve().parents[3] / "docs/tools/developer_trial/trial.py",
)
assert _SPEC, "the trial script was found"
assert _SPEC.loader, "the trial script has a loader"
trial = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(trial)

_RELEASE = "1.2.3"
_IMAGE = f"rp-developer-trial:{_RELEASE}"


def _verdict(failed_step: str | None) -> str:
    return json.dumps({"done": failed_step is None, "failed_step": failed_step}) + "\n"


class FakeDocker:
    """Holds volumes and containers, and answers a check by the layers the volume was filled with."""

    def __init__(self, images=(_IMAGE,), **checks):
        self.images = images
        self.checks = {
            "solution_1": _verdict(None),
            "start_1": _verdict("application starts"),
            "solution_2": _verdict(None),
            "start_2": _verdict("depot is stored"),
            "solution_3": _verdict(None),
            "start_3": _verdict("wrong caller's create is refused"),
        } | checks
        self.volumes: dict[str, list[str]] = {}
        self.containers: set[str] = set()
        self.runs: list[tuple[str, ...]] = []

    def __call__(self, *args, **_options):
        output = ""
        match args:
            case ["version"]:
                pass
            case ["image", "inspect", image]:
                self._require(image in self.images, 1, args)
            case ["volume", "create", name]:
                self.volumes[name] = []
            case ["volume", "rm", "--force", name]:
                self._require(not self.containers, 1, args)
                del self.volumes[name]
            case ["rm", "--force", name]:
                self.containers.discard(name)
            case ["run", *_]:
                output = self._run(args)
            case _:
                pytest.fail(f"an unexpected Docker call: {args}")
        return subprocess.CompletedProcess(args, 0, output)

    def _run(self, args):
        self.runs.append(args)
        (name,) = self.volumes
        self.containers.add(name)  # stays when the command fails, as after an interruption
        output = ""
        if "/check.py" in args:
            kind = "solution" if args[-1] in self.volumes[name] else "start"
            output = self.checks[f"{kind}_{args[-1]}"]
            self._require(isinstance(output, str), output, args)
        else:
            self.volumes[name] = list(args[args.index("fill") + 1 :])
        self.containers.discard(name)
        return output

    @staticmethod
    def _require(holds, code, args):
        if not holds:
            raise subprocess.CalledProcessError(code, args)


@pytest.fixture
def prove(monkeypatch, tmp_path):
    """Run the command on a fake, with layers that exist; returns the message it stopped with."""
    for layer in "0123":
        (tmp_path / layer).mkdir()
    monkeypatch.setattr(trial, "APPS", tmp_path)

    def run(docker):
        monkeypatch.setattr(trial, "docker", docker)
        try:
            trial.main(["prove", _RELEASE])
        except SystemExit as stop:
            return stop.code
        return None

    return run


def test_proof_names_each_solution_and_the_step_of_each_start(prove, capsys):
    stopped = prove(FakeDocker())

    assert stopped is None, "right answers of all checks are a proof"
    assert capsys.readouterr().out.splitlines() == [
        "task 1 passes on our solution",
        "task 1 fails on the start at application starts",
        "task 2 passes on our solution",
        "task 2 fails on the start at depot is stored",
        "task 3 passes on our solution",
        "task 3 fails on the start at wrong caller's create is refused",
    ], "each task has its two lines"


@pytest.mark.parametrize(
    ("checks", "message"),
    [
        pytest.param(
            {"solution_2": _verdict("depot is stored")},
            "task 2 fails on our solution at depot is stored",
            id="a solution fails",
        ),
        pytest.param(
            {"start_3": _verdict(None)},
            "task 3 passes on the start, and should fail at wrong caller's create is refused",
            id="a start passes",
        ),
        pytest.param(
            {"start_2": _verdict("token is printed")},
            "task 2 fails on the start at token is printed, and should fail at depot is stored",
            id="a start fails at another step",
        ),
        pytest.param(
            {"start_1": 2},
            "the check of task 1 gave no verdict: exit code 2",
            id="the check has an error of its own",
        ),
        pytest.param(
            {"start_1": ""},
            "the check of task 1 gave no verdict: ''",
            id="the check prints no line",
        ),
    ],
)
def test_proof_stops_at_the_first_wrong_answer_and_leaves_nothing_behind(prove, checks, message):
    docker = FakeDocker(**checks)

    assert prove(docker) == f"trial: {message}", "the line says which check went wrong, and how"
    assert not docker.volumes, "the volume is removed"
    assert not docker.containers, "the container is removed"


def test_proof_without_the_image_runs_nothing(prove):
    docker = FakeDocker(images=())

    assert prove(docker) == (
        f"trial: the image {_IMAGE} is missing; `trial.py prepare {_RELEASE}` builds it"
    ), "the line says what to do"
    assert not docker.runs, "no container started"


def test_proof_without_a_layer_names_it(prove, tmp_path):
    (tmp_path / "2").rmdir()

    assert prove(FakeDocker()) == f"trial: the layer {tmp_path / '2'} is missing", (
        "a layer that is not written yet is named"
    )


def test_containers_have_no_network_and_only_the_checks_hold_the_check(prove):
    docker = FakeDocker()
    prove(docker)
    checks = [args for args in docker.runs if "/check.py" in args]
    others = [args for args in docker.runs if "/check.py" not in args]

    assert all("--network=none" in args for args in docker.runs), "no container has a network"
    assert len(checks) == 6, "each task is checked on its solution and on its start"
    assert all(
        any("check.py,target=/check.py,readonly" in arg for arg in args) for args in checks
    ), "the check is mounted read-only"
    assert not any("check.py" in arg for args in others for arg in args), (
        "the container that fills the volume does not hold the check"
    )
