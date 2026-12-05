"""The reaper removes the stacks of dead runs (PD-7, DEC-6; TC-7, TC-8). No docker: ``run`` is a fake."""

import re
import subprocess

import pytest

from rdf_persistence.testkit.reaper import dead, parse, reap, stack_name

pytestmark = pytest.mark.spec("rp-testkit", "A container session removes the stacks of dead runs")

BOOT = "c66c7870"
NS = 4026531836
LABEL = "com.docker.compose.project"


def _name(boot: str = BOOT, ns: int = NS, pid: int = 100, tail: str = "ab12") -> str:
    return f"rp-test-{boot}-{ns}-{pid}-{tail}"


def test_stack_name_is_a_valid_compose_project_that_parses_back() -> None:
    name = stack_name()
    assert re.fullmatch(r"[a-z0-9-]+", name), f"{name} is not a valid compose project name"
    assert len(name) < 45, f"{name} is {len(name)} characters, over the limit"
    assert parse(name) is not None, f"{name} does not parse back"


# TC-7
@pytest.mark.parametrize(
    ("project", "boot", "ns", "expected"),
    [
        pytest.param(_name(pid=100), BOOT, NS, True, id="dead pid of our boot and namespace"),
        pytest.param(_name(pid=200), BOOT, NS, False, id="live pid"),
        pytest.param(_name(boot="deadbeef"), BOOT, NS, False, id="other boot"),
        pytest.param(_name(ns=4026532999), BOOT, NS, False, id="other namespace"),
        pytest.param(_name(boot="0", ns=0), "0", 0, False, id="no /proc: our boot is 0"),
        pytest.param("rp-test-1a2b3c4d", BOOT, NS, False, id="old-style name"),
        pytest.param("other-project", BOOT, NS, False, id="foreign project"),
    ],
)
def test_dead_names_only_the_dead_stacks_of_this_boot_and_namespace(
    project: str, boot: str, ns: int, expected: bool
) -> None:
    result = dead([project], boot, ns, alive=lambda pid: pid == 200)
    assert (result == [project]) is expected, f"{project}: got {result}"


class FakeDocker:
    """A fake of ``subprocess.run``: scripted answers by command prefix, every call recorded."""

    def __init__(self, ps: str = "", fail: dict[str, Exception | int] | None = None) -> None:
        self.ps = ps
        self.fail = fail or {}
        self.calls: list[tuple[list[str], object]] = []

    def __call__(self, cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append((cmd, kwargs.get("timeout")))
        key = " ".join(cmd[1:3])
        outcome = self.fail.get(key, 0)
        if isinstance(outcome, Exception):
            raise outcome
        out = {"ps -a": self.ps, "volume ls": "vol1\n", "network ls": "net1\n"}.get(key, "")
        return subprocess.CompletedProcess(cmd, outcome, stdout=out, stderr="boom")


def _reap(run: FakeDocker) -> None:
    reap(run, boot=BOOT, ns=NS, alive=lambda pid: pid == 200)


# TC-8
@pytest.mark.spec(
    "rp-testkit",
    "A container session removes the stacks of dead runs",
    "a killed run's stack",
    part=True,
)
def test_reap_removes_each_dead_stack_with_a_timeout_on_every_call() -> None:
    gone, kept = _name(pid=100), _name(pid=200)
    docker = FakeDocker(ps=f"{gone}\n{gone}\n{kept}\n")
    _reap(docker)
    commands = [" ".join(cmd) for cmd, _ in docker.calls]
    assert commands == [
        f'docker ps -a --filter label={LABEL} --format {{{{.Label "{LABEL}"}}}}',
        f"docker compose -p {gone} down -v --remove-orphans",
        f"docker volume ls -q --filter label={LABEL}={gone}",
        "docker volume rm vol1",
        f"docker network ls -q --filter label={LABEL}={gone}",
        "docker network rm net1",
    ], f"unexpected calls: {commands}"
    assert all(timeout == 30 for _, timeout in docker.calls), "a call has no 30 s timeout"


@pytest.mark.spec(
    "rp-testkit", "A container session removes the stacks of dead runs", "Docker absent or refusing"
)
@pytest.mark.parametrize(
    ("fail", "named"),
    [
        pytest.param({"ps -a": FileNotFoundError("docker")}, "stacks", id="docker absent"),
        pytest.param(
            {"ps -a": subprocess.TimeoutExpired("docker", 30)}, "stacks", id="listing times out"
        ),
        pytest.param({"ps -a": 1}, "stacks", id="listing fails"),
        pytest.param({"compose -p": 1}, _name(pid=100), id="down fails"),
        pytest.param(
            {"compose -p": subprocess.TimeoutExpired("docker", 30)},
            _name(pid=100),
            id="down times out",
        ),
    ],
)
def test_reap_warns_and_goes_on_when_docker_fails(
    fail: dict[str, Exception | int], named: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _reap(FakeDocker(ps=_name(pid=100), fail=fail))
    err = capsys.readouterr().err
    assert f"could not reap {named}: " in err, f"no warning naming {named}: {err!r}"
