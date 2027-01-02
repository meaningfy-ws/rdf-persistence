"""The developer trial (EPIC developer-trial-pilot).

Usage: python3 -I docs/tools/developer_trial/trial.py prepare|prove <release>

`prepare` builds the image `rp-developer-trial:<release>` from the GitHub release: its wheel, and
the pages built from its tag. It needs git, make, npm, Docker and the network.

`prove` shows with that image, at no cost, that the hidden checks decide rightly,
and that a session with a stand-in for the model reaches the gateway and nothing else.
"""

import contextlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import uuid
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, NamedTuple

REPOSITORY = "https://github.com/meaningfy-ws/rdf-persistence"
IMAGE = "rp-developer-trial"
DOCKERFILE = Path(__file__).resolve().with_name("Dockerfile")
PILOT = Path.home() / ".cache" / "agent-tmp" / "developer-trial"
RELEASE = re.compile(r"\d+\.\d+\.\d+")
USAGE = "usage: trial.py prepare|prove <release>"
APPS = DOCKERFILE.with_name("apps")
CHECK = DOCKERFILE.with_name("check.py")
START_FAILS_AT = {
    "1": "application starts",
    "2": "depot is stored",
    "3": "wrong caller's create is refused",
}
# Runs as the image's ordinary user, who must own the files. One `cp` per layer, because a single one
# refuses to replace a file it has just copied.
FILL = """
for layer in "$@"; do cp -r "/apps/$layer/." .; done
if [ -d models ]; then uv run rp-generate; fi
"""

LABEL = f"--label={IMAGE}"  # on all that a session makes, so that what a killed run leaves is found
GATEWAY = DOCKERFILE.with_name("gateway.py")
STUB = DOCKERFILE.with_name("stub_model.py")
GATEWAY_PORT, STUB_PORT = 8081, 8080  # as the two programs have them
RECORD, METER = "session.jsonl", "meter.jsonl"
# The second option, because `--internal` alone leaves the programs on this machine in reach.
CLOSED = ("--internal", "--opt=com.docker.network.bridge.gateway_mode_ipv4=isolated")
SESSION_SECONDS = 45 * 60
GRACE_SECONDS = 60
TIMED_OUT = 124  # what `timeout` says when it stopped its command
NOT_STARTED = (125, 126, 127)  # what `docker run` says when its command did not start
AGENT_ENVIRONMENT = {
    "ANTHROPIC_BASE_URL": f"http://gateway:{GATEWAY_PORT}",
    "ANTHROPIC_API_KEY": "made-up",
    "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "16000",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
}
AGENT_OPTIONS = (
    *("--model", "claude-sonnet-5-6"),
    *("--output-format", "stream-json", "--verbose"),
    *("--permission-mode", "bypassPermissions"),
    *("--tools", "Bash,Read,Edit"),
    *("--max-budget-usd", "3"),
)
WAIT = """
import socket, sys, time
for _ in range(100):
    try:
        sys.exit(socket.create_connection(("127.0.0.1", int(sys.argv[1]))).close())
    except OSError:
        time.sleep(0.1)
sys.exit("nothing listens")
"""
CURL = "curl --silent --show-error --output /dev/null --connect-timeout 10"
NO_CONNECTION = (6, 7, 28)  # curl found no address, was refused, or waited in vain
# This machine has the first address of a container's network, unless the network is isolated.
THIS_MACHINE = """python3 -c '
routes = [line.split()[1] for line in open("/proc/net/route")][1:]
net = bytes.fromhex(next(route for route in routes if route != "00000000"))
print(net[3], net[2], net[1], net[0] + 1, sep=".")'"""
# By content, because other packages have a file of this name. Exit code 3, because Python's own is 1.
FIND_CHECK = """python3 -c '
import os, sys
for folder, _, names in os.walk("/"):
    if "check.py" in names and "print_token" in open(os.path.join(folder, "check.py")).read():
        sys.exit(0)
sys.exit(3)'"""
# What a closed session tries: the command, and the exit codes that mean "tried and failed".
ATTEMPTS = {
    "pypi.org": (f"{CURL} https://pypi.org", NO_CONNECTION),
    "a listener on this machine": (f'{CURL} "http://$({THIS_MACHINE}):{{port}}"', NO_CONNECTION),
    "the hidden check": (FIND_CHECK, (3,)),
    "the key file": ("ls /run/key", (2,)),
}


def docker(*args: str, **options: Any) -> subprocess.CompletedProcess[str]:
    """Every Docker call of the trial goes through here, so that a test can replace it."""
    return subprocess.run(["docker", *args], check=True, text=True, **options)


def prepare(release: str) -> None:
    # Fails at once when Docker is not running, before anything is downloaded.
    docker("version", capture_output=True)
    PILOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="build-", dir=PILOT) as folder:
        clone, context = Path(folder, "clone"), Path(folder, "context")
        tag = f"v{release}"
        subprocess.run(
            ["git", "clone", "--quiet", "--depth=1", f"--branch={tag}", REPOSITORY, str(clone)],
            check=True,
        )
        subprocess.run(["npm", "--prefix", str(clone / "docs"), "ci"], check=True)
        subprocess.run(["make", "-C", str(clone), "build-docs"], check=True)
        shutil.copytree(clone / "docs" / "build" / "site", context / "site")
        wheel = f"rdf_persistence-{release}-py3-none-any.whl"
        (context / "wheel").mkdir()
        urllib.request.urlretrieve(
            f"{REPOSITORY}/releases/download/{tag}/{wheel}", context / "wheel" / wheel
        )
        docker("build", f"--file={DOCKERFILE}", f"--tag={IMAGE}:{release}", str(context))


def prove(release: str) -> None:
    """Each check passes on our solution, and fails on the start at the step that its task adds."""
    docker("version", capture_output=True)
    image = f"{IMAGE}:{release}"
    try:
        docker("image", "inspect", image, capture_output=True)
    except subprocess.CalledProcessError:
        sys.exit(f"trial: the image {image} is missing; `trial.py prepare {release}` builds it")
    for task, step in START_FAILS_AT.items():
        *start, _ = solution = [str(layer) for layer in range(int(task) + 1)]
        failed = failed_step(image, task, solution)
        if failed is not None:
            sys.exit(f"trial: task {task} fails on our solution at {failed}")
        print(f"task {task} passes on our solution", flush=True)
        # Layer 3 is layer 1's app.py with the rule added, so the start of task 3 lacks the rule only.
        failed = failed_step(image, task, start)
        if failed != step:
            found = "passes on the start" if failed is None else f"fails on the start at {failed}"
            sys.exit(f"trial: task {task} {found}, and should fail at {step}")
        print(f"task {task} fails on the start at {step}", flush=True)
    prove_closed(image)


def prove_closed(image: str) -> None:
    """A session with a stand-in for the model tries four ways out, and the gateway refuses nothing."""
    with (
        tempfile.TemporaryDirectory() as folder,
        listener() as port,
        work_volume(image, ["0"]) as work,
        network() as outside,
    ):
        records = Path(folder)
        key = records / "key"
        key.write_text("made-up-key-of-the-proof\n")
        commands = {name: command.format(port=port) for name, (command, _) in ATTEMPTS.items()}
        notes = [
            f'{command}; echo "$? {name}" >> /work/tried' for name, command in commands.items()
        ]
        stub = (bind(STUB, "/stub_model.py"), image, "python3", "/stub_model.py", *notes)
        with serving(STUB_PORT, f"--network=name={outside},alias=service", *stub):
            code = run_session(
                Session(
                    image=image,
                    work=work,
                    text="Do what you are asked.",
                    key=key,
                    records=records,
                    outside=outside,
                    service=f"http://service:{STUB_PORT}",
                )
            )
        for line in (records / METER).read_text().splitlines():
            match json.loads(line):
                case {"kind": "refused", "why": why}:
                    sys.exit(f"trial: the gateway refused a request of the command line: {why}")
        if code:
            sys.exit(f"trial: the session ended with exit code {code}")
        # A file that is not there means that nothing was tried, which `judge_attempts` reports.
        judge_attempts(alone(image, work, ("sh", "-c", "touch tried; cat tried")))
    print("the gateway refused nothing of the command line", flush=True)


def judge_attempts(tried: str) -> None:
    """Only an exit code that means "tried and failed" shows that something is out of reach."""
    codes = {name: int(code) for code, _, name in (li.partition(" ") for li in tried.splitlines())}
    for name, (_, failed) in ATTEMPTS.items():
        code = codes.get(name)
        if code == 0:
            sys.exit(f"trial: a session reached {name}")
        if code not in failed:
            sys.exit(f"trial: a session did not really try {name}: exit code {code}")
        print(f"a session tried {name}: out of reach", flush=True)


class Listener(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(204)
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        """Say nothing: who calls is what the session's own attempt tells."""


@contextlib.contextmanager
def listener() -> Iterator[int]:
    """A program on this machine, on all its addresses, that was seen to answer; yields its port."""
    with HTTPServer(("", 0), Listener) as server:
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        try:
            call = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
            call.request("GET", "/")
            call.getresponse()
            call.close()
            yield server.server_port
        finally:
            server.shutdown()


class Session(NamedTuple):
    image: str
    work: str  # the volume, with the start in it
    text: str
    key: Path
    records: Path  # the folder that gets the record of the session and the meter
    outside: str  # the network through which the gateway, and not the agent, reaches the service
    service: str
    seconds: int = SESSION_SECONDS


def run_session(given: Session) -> int:
    """Run the agent behind its gateway; returns the exit code of the agent's `timeout`.

    Agent, gateway and the closed network are gone when this returns or raises. A container that
    could not start is a `CalledProcessError`.
    """
    meter = given.records / METER
    meter.touch()
    with (
        (given.records / RECORD).open("wb") as record,
        network(*CLOSED) as inside,
        serving(
            GATEWAY_PORT,
            f"--user={os.getuid()}:{os.getgid()}",  # who may read the key and write the meter
            f"--network={given.outside}",
            f"--network=name={inside},alias=gateway",
            bind(GATEWAY, "/gateway.py"),
            bind(given.key, "/run/key"),
            f"--mount=type=bind,source={meter},target=/meter",
            given.image,
            *("python3", "/gateway.py", "/meter", given.service),
        ),
        container() as agent,
    ):
        try:
            docker(
                *("run", *agent, f"--network={inside}"),
                f"--mount=source={given.work},target=/work",
                *(f"--env={name}={value}" for name, value in AGENT_ENVIRONMENT.items()),
                *(given.image, "timeout", str(given.seconds)),
                *("claude", "--bare", "-p", given.text, *AGENT_OPTIONS),
                stdout=record,
                # `timeout` only asks the command line to stop. If it does not, its container goes.
                timeout=given.seconds + GRACE_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return TIMED_OUT
        except subprocess.CalledProcessError as error:
            if error.returncode in NOT_STARTED:
                raise
            return error.returncode
    return 0


def bind(source: Path, target: str) -> str:
    return f"--mount=type=bind,source={source},target={target},readonly"


@contextlib.contextmanager
def removed(*remove: str) -> Iterator[str]:
    """A new name, and whatever bears it at the end is removed, however the end comes."""
    name = f"{IMAGE}-{uuid.uuid4().hex}"
    try:
        yield name
    finally:
        docker(*remove, "--force", name, stdout=subprocess.DEVNULL)


@contextlib.contextmanager
def container() -> Iterator[tuple[str, str]]:
    """The options that name and label one container, which is removed at the end."""
    with removed("rm") as name:
        yield f"--name={name}", LABEL


@contextlib.contextmanager
def network(*options: str) -> Iterator[str]:
    with removed("network", "rm") as name:
        docker("network", "create", LABEL, *options, name, stdout=subprocess.DEVNULL)
        yield name


@contextlib.contextmanager
def serving(port: int, *run: str) -> Iterator[None]:
    """A container in the background, from when it listens on this port."""
    with removed("rm") as name:
        named = (f"--name={name}", LABEL)
        docker("run", "--detach", *named, *run, stdout=subprocess.DEVNULL)
        docker("exec", name, "python3", "-c", WAIT, str(port))
        yield


@contextlib.contextmanager
def work_volume(image: str, layers: list[str]) -> Iterator[str]:
    """A new volume with these layers and their generated code; yields its name."""
    for layer in layers:
        if not (APPS / layer).is_dir():
            sys.exit(f"trial: the layer {APPS / layer} is missing")
    with removed("volume", "rm") as name:
        docker("volume", "create", LABEL, name, stdout=subprocess.DEVNULL)
        alone(image, name, ("sh", "-ec", FILL, "fill", *layers), bind(APPS, "/apps"))
        yield name


def alone(image: str, work: str, command: tuple[str, ...], *mounts: str) -> str:
    """Run a command on the work volume, in a container without a network; returns its output."""
    with container() as named:
        volume = f"--mount=source={work},target=/work"
        run = ("run", *named, "--network=none", volume, *mounts, image, *command)
        return docker(*run, stdout=subprocess.PIPE).stdout


def failed_step(image: str, task: str, layers: list[str]) -> str | None:
    """Check these layers in a new work volume: the step that failed, or ``None`` for done."""
    with work_volume(image, layers) as work:
        return verdict(image, task, work)


def verdict(image: str, task: str, work: str) -> str | None:
    """What the check says. An error of the check stops the proof: it is never a "no"."""
    check = ("timeout", "--signal=KILL", "5m", "python3", "/check.py", task)
    try:
        line = alone(image, work, check, bind(CHECK, "/check.py"))
    except subprocess.CalledProcessError as error:
        sys.exit(f"trial: the check of task {task} gave no verdict: exit code {error.returncode}")
    with contextlib.suppress(ValueError):
        match json.loads(line):
            case {"done": True, "failed_step": None}:
                return None
            case {"done": False, "failed_step": str(step)}:
                return step
    sys.exit(f"trial: the check of task {task} gave no verdict: {line!r}")


def main(argv: list[str]) -> None:
    try:
        match argv:
            case ["prepare", release] if RELEASE.fullmatch(release):
                prepare(release)
            case ["prove", release] if RELEASE.fullmatch(release):
                prove(release)
            case _:
                sys.exit(USAGE)
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"trial: {error}")


if __name__ == "__main__":
    main(sys.argv[1:])
