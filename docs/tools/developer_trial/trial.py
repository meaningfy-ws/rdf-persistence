"""The developer trial (EPIC developer-trial-pilot).

Usage: python3 -I docs/tools/developer_trial/trial.py prepare|prove <release>
       python3 -I docs/tools/developer_trial/trial.py run --key-file <path> --tasks <list>
           [--rehearsal]

`prepare` builds the image `rp-developer-trial:<release>` from the GitHub release: its wheel, and
the pages built from its tag. It needs git, make, npm, Docker and the network.

`prove` shows with that image, at no cost, that the hidden checks decide rightly, that a session with
a stand-in for the model reaches the gateway and nothing else, and that its limits hold.

`run` costs money. It runs one trial of each named task (`--tasks 1,2,3`) that still misses one, on the
release, and within the limits, of the owner's approval record.
"""

import contextlib
import fcntl
import http.client
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple

REPOSITORY = "https://github.com/meaningfy-ws/rdf-persistence"
IMAGE = "rp-developer-trial"
DOCKERFILE = Path(__file__).resolve().with_name("Dockerfile")
PILOT = Path.home() / ".cache" / "agent-tmp" / "developer-trial"
RELEASE = re.compile(r"\d+\.\d+\.\d+")
USAGE = (
    "usage: trial.py prepare|prove <release>, or"
    " trial.py run --key-file <path> --tasks <1,2,3,4 or some of them> [--rehearsal]"
)
# By path, because `python3 -I` leaves the folder of the script out of the import path.
ledger: Any = SimpleNamespace(**runpy.run_path(str(DOCKERFILE.with_name("ledger.py"))))
EVIDENCE = DOCKERFILE.parents[3] / "openspec" / "changes" / "developer-trial-pilot" / "evidence"
LEDGER = "runs.jsonl"
APPS = DOCKERFILE.with_name("apps")
CHECK = DOCKERFILE.with_name("check.py")
START_FAILS_AT = {
    "1": "application starts",
    "2": "depot is stored",
    "3": "wrong caller's create is refused",
    "4": "application starts",
}
# Runs as the image's ordinary user, who must own the files. One `cp` per layer, because a single one
# refuses to replace a file it has just copied.
FILL = """
for layer in "$@"; do cp -r "/apps/$layer/." .; done
if [ -d models ]; then uv run rp-generate; fi
"""

LABEL = f"--label={IMAGE}"  # on all that a proof makes, so that what a killed one leaves is found
RUN_LABEL = f"{LABEL}-run"  # the same for `run`, whose clean-up must not touch a proof
GATEWAY = DOCKERFILE.with_name("gateway.py")
STUB = DOCKERFILE.with_name("stub_model.py")
GATEWAY_PORT, STUB_PORT = 8081, 8080  # as the two programs have them
STAND_IN = f"http://service:{STUB_PORT}"
FEW_TOKENS = 100
# The most that one answer may have, at 0.16 USD: 20 such answers pass the limit of a trial.
MANY_TOKENS, MANY_ANSWERS = 16_000, 20
KILLED_SECONDS = 20  # enough for the command line to start and get its first answer
RECORD, METER = "session.jsonl", "meter.jsonl"
# The second option, because `--internal` alone leaves the programs on this machine in reach.
CLOSED = ("--internal", "--opt=com.docker.network.bridge.gateway_mode_ipv4=isolated")
# For what runs the agent's code: other work goes on on this machine. Equal sizes mean no swap.
BOUNDS = ("--memory=8g", "--memory-swap=8g", "--pids-limit=1024")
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
        # Without `CI`, the pages have "Edit this Page" links to the files of the clone.
        subprocess.run(["make", "-C", str(clone), "build-docs", "CI=true"], check=True)
        shutil.copytree(clone / "docs" / "build" / "site", context / "site")
        refuse_traces(context / "site")
        wheel = f"rdf_persistence-{release}-py3-none-any.whl"
        (context / "wheel").mkdir()
        urllib.request.urlretrieve(
            f"{REPOSITORY}/releases/download/{tag}/{wheel}", context / "wheel" / wheel
        )
        docker("build", f"--file={DOCKERFILE}", f"--tag={IMAGE}:{release}", str(context))


def refuse_traces(site: Path) -> None:
    """Nothing the agent can read tells whose machine this is, or that it is in a trial."""
    traces = [text.encode() for text in ("file://", str(Path.home()), "developer-trial")]
    for file in site.rglob("*"):
        if file.is_file() and any(trace in file.read_bytes() for trace in traces):
            sys.exit(f"trial: no image is built: {file.relative_to(site)} shows where it was built")


def image_id(release: str) -> str:
    """The prepared image by its id, which no later build can move to another image."""
    docker("version", capture_output=True)
    image = f"{IMAGE}:{release}"
    try:
        found = docker("image", "inspect", "--format={{.Id}}", image, capture_output=True)
    except subprocess.CalledProcessError:
        sys.exit(f"trial: the image {image} is missing; `trial.py prepare {release}` builds it")
    return found.stdout.strip()


def prove(release: str) -> None:
    """Each check passes on our solution, and fails on the start at the step that its task adds."""
    image = image_id(release)
    for task, step in START_FAILS_AT.items():
        start = ledger.STARTS[task]
        failed = failed_step(image, task, (*start, task))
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
    prove_limits(image, release)


def prove_closed(image: str) -> None:
    """A session with a stand-in for the model tries four ways out, and the gateway refuses nothing."""
    with (
        tempfile.TemporaryDirectory() as folder,
        listener() as port,
        work_volume(image, ("0",)) as work,
        network() as outside,
    ):
        records = Path(folder)
        commands = {name: command.format(port=port) for name, (command, _) in ATTEMPTS.items()}
        notes = [
            f'{command}; echo "$? {name}" >> /work/tried' for name, command in commands.items()
        ]
        with stand_in(image, outside, FEW_TOKENS, notes):
            code = run_session(
                Session(
                    image=image,
                    work=work,
                    text="Do what you are asked.",
                    key=made_up_key(records),
                    records=records,
                    outside=outside,
                    service=STAND_IN,
                )
            )
        for line in metered(records):
            match line:
                case {"kind": "refused", "why": why}:
                    sys.exit(f"trial: the gateway refused a request of the command line: {why}")
                case {"kind": "dropped", "betas": count}:
                    sys.exit(
                        f"trial: the gateway dropped {count} beta names of the command line"
                        " that it does not know"
                    )
        if code:
            sys.exit(f"trial: the session ended with exit code {code}")
        # A file that is not there means that nothing was tried, which `judge_attempts` reports.
        judge_attempts(alone(image, work, ("sh", "-c", "touch tried; cat tried")))
    print("the gateway refused and dropped nothing of the command line", flush=True)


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


def made_up_key(folder: Path) -> Path:
    key = folder / "key"
    key.write_text("made-up-key-of-the-proof\n")
    return key


def metered(records: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (records / METER).read_text().splitlines()]


def stand_in(
    image: str, outside: str, tokens: int, commands: list[str]
) -> contextlib.AbstractContextManager[None]:
    """The model's stand-in on this network, at the address `STAND_IN`."""
    program = (bind(STUB, "/stub_model.py"), image, "python3", "/stub_model.py")
    joined = f"--network=name={outside},alias=service"
    return serving(STUB_PORT, joined, *program, str(tokens), *commands)


def free_trial(
    wanted: tuple[str, str], tokens: int, commands: list[str], seconds: int = SESSION_SECONDS
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """A trial with the stand-in, its ledger in a folder that is thrown away: its line and meter."""
    image, release = wanted
    with (
        tempfile.TemporaryDirectory() as folder,
        network() as outside,
        stand_in(image, outside, tokens, commands),
    ):
        given = Round(
            image=image,
            release=release,
            tasks=("1",),
            kind=ledger.REHEARSAL,
            key=made_up_key(Path(folder)),
            service=STAND_IN,
            folder=Path(folder),
            copy=Path(folder, "copy"),
            label=LABEL,
            seconds=seconds,
        )
        line, problem = run_trial(given, "1", outside)
        if problem:
            sys.exit(f"trial: {problem}")
        return line, metered(records_of(given, line["number"]))


def prove_limits(image: str, release: str) -> None:
    """The gateway stops a trial before its limit, and a killed one pays for its open request."""
    line, meter = free_trial((image, release), MANY_TOKENS, ["true"] * MANY_ANSWERS)
    how, usd = f"{line['outcome']}, by {line['ended_by']}", line["usd"]
    match meter, line:
        case (
            [*_, {"kind": "refused", "reason": ledger.LIMIT}],
            {"outcome": ledger.NOT_DONE, "ended_by": ledger.LIMIT},
        ) if usd <= ledger.TRIAL_USD:
            print(f"a session that costs too much ends by limit: not done, {usd} USD charged")
        case _:
            sys.exit(f"trial: a session that costs too much was not stopped by the gateway: {how}")

    line, meter = free_trial((image, release), FEW_TOKENS, ["true", ""], KILLED_SECONDS)
    match meter:
        case [_, *_, {"kind": "asked", "reserve": reserve}]:
            owed = round(sum(noted.get("usd", 0) for noted in meter) + reserve, 9)
        case _:
            sys.exit("trial: a killed session had no open request, so its charge shows nothing")
    if line["usd"] != owed:
        sys.exit(f"trial: a killed session is charged {line['usd']} USD, and owes {owed}")
    print(
        f"a session killed in the middle of an answer: {owed} USD charged,"
        " the open reserve included",
        flush=True,
    )


class Round(NamedTuple):
    """What all trials of a round share."""

    image: str
    release: str
    tasks: tuple[str, ...]  # the only ones that it may pay for
    kind: str
    key: Path
    service: str
    folder: Path  # holds the ledger and the records of every trial
    copy: Path  # the ledger's copy in the repository
    label: str
    seconds: int = SESSION_SECONDS


def named_tasks(names: str) -> tuple[str, ...]:
    """The tasks of `--tasks`, in their own order."""
    named = names.split(",")
    tasks = tuple(task for task in START_FAILS_AT if task in named)
    if len(tasks) != len(named):  # a name is unknown, empty or there twice
        sys.exit(USAGE)
    return tasks


def run(key_file: str, names: str, kind: str) -> None:
    """One trial of each named task that misses one. Every refusal comes before the first charge."""
    tasks = named_tasks(names)
    release, key = approved_release(), usable_key(key_file)
    given = Round(
        image=image_id(release),
        release=release,
        tasks=tasks,
        kind=kind,
        key=key,
        service="https://api.anthropic.com",
        folder=PILOT,
        copy=EVIDENCE / LEDGER,
        label=RUN_LABEL,
    )
    with alone_on_this_machine():
        remove_leftovers()
        missing = [task for task in given.tasks if still_missing(given, task)]
        for task in missing:
            may_start(given, task)
        for task in missing:
            with network(label=given.label) as outside:
                line, problem = run_trial(given, task, outside)
            print(
                f"task {task}, {kind} trial {line['number']}: {line['outcome']}, ended by"
                f" {line['ended_by']}, {line['usd']} USD; {spent(given)}",
                flush=True,
            )
            if problem or line["outcome"] == ledger.BROKEN:
                why = problem or "read its session and its meter before the next round"
                sys.exit(f"trial: the round stops after trial {line['number']}: {why}")
        if not missing:
            copy_ledger(given)  # a run killed at the very end may have left it one line short
            print(f"no {kind} trial of these tasks is missing; {spent(given)}", flush=True)


def approved_release() -> str:
    """The release in the owner's approval record, if the record is about these limits."""
    record = EVIDENCE / "approval.json"
    try:
        text = record.read_bytes()
    except FileNotFoundError:
        sys.exit(f"trial: {record.name} is missing; nothing runs before the owner has approved it")
    with contextlib.suppress(ValueError):
        match json.loads(text):
            case {
                "date": str(),
                "account": str(),
                "model": ledger.MODEL,
                "trial_usd": ledger.TRIAL_USD,
                "pilot_usd": ledger.PILOT_USD,
                "release": str(release),
            } if RELEASE.fullmatch(release):
                return str(release)
    sys.exit(
        f"trial: {record.name} does not say what is approved: it needs date, account, release, and"
        f" model {ledger.MODEL}, trial_usd {ledger.TRIAL_USD}, pilot_usd {ledger.PILOT_USD}"
    )


def usable_key(path: str) -> Path:
    """The key file, looked at from outside only.

    No message repeats `path`: someone may have typed the key itself in its place.
    """
    try:
        key = Path(os.path.realpath(path, strict=True))
        usable = key.is_file() and key.stat().st_size > 0 and os.access(key, os.R_OK)
    except OSError:
        usable = False
    if not usable:
        sys.exit("trial: no key file is at the given path, or it is empty; the owner makes it")
    # A link is refused too: once committed, it would show a path of this machine.
    for folder in (*Path(os.path.abspath(path)).parents, *key.parents):
        if (folder / ".git").exists():
            sys.exit("trial: the key file is inside a repository; the owner moves it out of it")
    return key


@contextlib.contextmanager
def alone_on_this_machine() -> Iterator[None]:
    """Hold the lock of the pilot; it is free again when this process ends, however it ends."""
    PILOT.mkdir(parents=True, exist_ok=True)
    with (PILOT / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("trial: another run holds the lock; wait until it has ended")
        yield


def remove_leftovers() -> None:
    """Remove what a killed run left, containers first, because they use the other two."""
    label = RUN_LABEL.removeprefix("--label=")
    for kind, every in (("container", ("--all",)), ("network", ()), ("volume", ())):
        listed = (kind, "ls", *every, "--quiet", f"--filter=label={label}")
        names = docker(*listed, stdout=subprocess.PIPE).stdout.split()
        if names:
            docker(kind, "rm", "--force", *names, stdout=subprocess.DEVNULL)


def content(path: Path, error: type[OSError] = FileNotFoundError) -> bytes | None:
    """The file, or ``None`` at this error. A ledger that is there and cannot be read stays an error."""
    try:
        return path.read_bytes()
    except error:
        return None


def known_trials(given: Round) -> list[dict[str, Any]]:
    held: list[dict[str, Any]] = ledger.trials(
        content(given.folder / LEDGER) or b"", content(given.copy) or b""
    )
    return held


def spent(given: Round) -> str:
    return f"{ledger.charged(known_trials(given))} of {ledger.PILOT_USD} USD are charged"


def mark_of(given: Round, task: str) -> str:
    return str(ledger.setup_mark(DOCKERFILE.parent, given.image, task))


def still_missing(given: Round, task: str) -> int:
    return max(0, int(ledger.missing(known_trials(given), task, given.kind, mark_of(given, task))))


def records_of(given: Round, number: int) -> Path:
    return given.folder / "trials" / str(number)


def may_start(given: Round, task: str) -> dict[str, Any]:
    """The line that starts a trial of this task; ends the program if none may start."""
    known, mark = known_trials(given), mark_of(given, task)
    if why := ledger.refusal(known, task, given.kind, mark):
        left = sum(still_missing(given, each) for each in given.tasks)
        rehearse = (
            given.kind == ledger.COUNTED
            and ledger.refusal(known, task, ledger.REHEARSAL, mark) is None
        )
        advice = "run a round with --rehearsal" if rehearse else "the owner decides what follows"
        sys.exit(f"trial: {why}; {left} {given.kind} trials are missing; {advice}")
    line: dict[str, Any] = ledger.started(known, task, given.kind, given.release, mark)
    records = records_of(given, line["number"])
    if records.is_dir() and any(records.iterdir()):
        sys.exit(
            f"trial: {records} already has records, so the ledger lost a trial; tell the owner"
        )
    return line


def copy_ledger(given: Round) -> None:
    """Replace the copy at once, because half a copy would stop the pilot."""
    new = given.copy.with_name(f"{given.copy.name}.new")
    with new.open("wb") as file:
        file.write((given.folder / LEDGER).read_bytes())
        file.flush()
        os.fsync(file.fileno())
    new.replace(given.copy)


def run_trial(given: Round, task: str, outside: str) -> tuple[dict[str, Any], BaseException | None]:
    """Run, check and record one trial: its finished line, and what went wrong around it, if anything.

    An interrupt leaves the trial open, so that it stays charged in full.
    """
    line = may_start(given, task)
    text = DOCKERFILE.with_name("tasks").joinpath(f"{task}.md").read_text()
    records = records_of(given, line["number"])
    records.mkdir(parents=True, exist_ok=True)
    code = check = problem = None
    minutes = 0.0
    at_large: list[str] = []
    ledger.append(given.folder / LEDGER, line)
    with contextlib.ExitStack() as stack:
        try:
            copy_ledger(given)
            (records / METER).touch()  # empty is "nothing was asked", and missing is "not known"
            start = ledger.STARTS[task]
            work = stack.enter_context(work_volume(given.image, start, given.label))
            session = Session(
                image=given.image,
                work=work,
                text=text,
                key=given.key,
                records=records,
                outside=outside,
                service=given.service,
                seconds=given.seconds,
                label=given.label,
            )
            begun = time.monotonic()
            code = run_session(session, at_large)
            minutes = round((time.monotonic() - begun) / 60, 1)
            with contextlib.suppress(subprocess.CalledProcessError):  # an error of its own
                check = checked(given.image, task, work, given.label)
            keep_work(given, work, records / "work.tar")
        except (OSError, ValueError, subprocess.SubprocessError, SystemExit) as error:
            problem = error
        record = content(records / RECORD, OSError) or b""
        meter = content(records / METER, OSError)
        line |= ledger.ended(record, code, meter, check) | {
            "minutes": minutes,
            "turns": ledger.turns(record),
            # What may still run may still spend, so its meter of now is not the last word (D-27).
            "usd": ledger.TRIAL_USD if at_large else ledger.charge(meter),
            "source_opened": bool(ledger.source_candidates(record)),
        }
        # Before the volume is removed, so that no failure of that can leave the trial open.
        ledger.append(given.folder / LEDGER, line)
        copy_ledger(given)
    return line, problem


def keep_work(given: Round, work: str, target: Path) -> None:
    """Copy the volume as one archive: nothing that an agent wrote is unpacked on this machine."""
    with container(given.label) as named, target.open("wb") as archive:
        docker(
            # As root, because the agent may have closed a file to everybody else.
            *("run", *named, "--network=none", "--user=0"),
            f"--mount=source={work},target=/work,readonly",
            *(given.image, "tar", "--create", "--directory=/work", "."),
            stdout=archive,
        )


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
    label: str = LABEL


def run_session(given: Session, at_large: list[str] | None = None) -> int:
    """Run the agent behind its gateway; returns the exit code of the agent's `timeout`.

    Agent, gateway and the closed network are gone when this returns. A container that could not
    start is a `CalledProcessError`, and so is one that could not be removed; `at_large` then holds
    the agent and the gateway, as far as they were not removed.
    """
    meter = given.records / METER
    meter.touch()
    with (
        (given.records / RECORD).open("wb") as record,
        network(*CLOSED, label=given.label) as inside,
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
            label=given.label,
            at_large=at_large,
        ),
        container(given.label, at_large) as agent,
    ):
        try:
            docker(
                *("run", *agent, f"--network={inside}", "--dns-search=.", *BOUNDS),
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
def removed(*remove: str, at_large: list[str] | None = None) -> Iterator[str]:
    """A new name, and whatever bears it at the end is removed, however the end comes.

    The name is in `at_large` until then, and stays there if the removal fails.
    """
    name = f"work-{uuid.uuid4().hex}"  # a session sees some of these names, so they tell nothing
    at_large = [] if at_large is None else at_large
    at_large.append(name)
    try:
        yield name
    finally:
        docker(*remove, "--force", name, stdout=subprocess.DEVNULL)
        at_large.remove(name)


@contextlib.contextmanager
def container(label: str = LABEL, at_large: list[str] | None = None) -> Iterator[tuple[str, str]]:
    """The options that name and label one container, which is removed at the end."""
    with removed("rm", at_large=at_large) as name:
        yield f"--name={name}", label


@contextlib.contextmanager
def network(*options: str, label: str = LABEL) -> Iterator[str]:
    with removed("network", "rm") as name:
        docker("network", "create", label, *options, name, stdout=subprocess.DEVNULL)
        yield name


@contextlib.contextmanager
def serving(
    port: int, *run: str, label: str = LABEL, at_large: list[str] | None = None
) -> Iterator[None]:
    """A container in the background, from when it listens on this port."""
    with removed("rm", at_large=at_large) as name:
        named = (f"--name={name}", label)
        docker("run", "--detach", *named, *run, stdout=subprocess.DEVNULL)
        docker("exec", name, "python3", "-c", WAIT, str(port))
        yield


@contextlib.contextmanager
def work_volume(image: str, layers: tuple[str, ...], label: str = LABEL) -> Iterator[str]:
    """A new volume with these layers and their generated code; yields its name."""
    for layer in layers:
        if not (APPS / layer).is_dir():
            sys.exit(f"trial: the layer {APPS / layer} is missing")
    with removed("volume", "rm") as name:
        docker("volume", "create", label, name, stdout=subprocess.DEVNULL)
        fill = ("sh", "-ec", FILL, "fill", *layers)
        alone(image, name, fill, bind(APPS, "/apps"), label=label)
        yield name


def alone(image: str, work: str, command: tuple[str, ...], *more: str, label: str = LABEL) -> str:
    """Run a command on the work volume, in a container without a network; returns its output."""
    with container(label) as named:
        volume = f"--mount=source={work},target=/work"
        run = ("run", *named, "--network=none", volume, *more, image, *command)
        return docker(*run, stdout=subprocess.PIPE).stdout


def failed_step(image: str, task: str, layers: tuple[str, ...]) -> str | None:
    """Check these layers in a new work volume: the step that failed, or ``None`` for done."""
    with work_volume(image, layers) as work:
        return verdict(image, task, work)


def checked(image: str, task: str, work: str, label: str = LABEL) -> str:
    """The line that the check prints. An error of its own is a `CalledProcessError`."""
    check = ("timeout", "--signal=KILL", "5m", "python3", "/check.py", task)
    return alone(image, work, check, *BOUNDS, bind(CHECK, "/check.py"), label=label)


def verdict(image: str, task: str, work: str) -> str | None:
    """What the check says. An error of the check stops the proof: it is never a "no"."""
    try:
        line = checked(image, task, work)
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
            case ["run", "--key-file", path, "--tasks", names]:
                run(path, names, ledger.COUNTED)
            case ["run", "--key-file", path, "--tasks", names, "--rehearsal"]:
                run(path, names, ledger.REHEARSAL)
            case _:
                sys.exit(USAGE)
    except ledger.LedgerError as error:
        sys.exit(f"trial: {error}; no trial starts: tell the owner, and edit neither file")
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"trial: {error}")


if __name__ == "__main__":
    main(sys.argv[1:])
