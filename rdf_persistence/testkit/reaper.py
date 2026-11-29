"""Name a test session's compose stack and remove the stacks of dead runs (PD-7, DEC-6).

Stdlib only, so the unit lane imports it without the ``testkit`` extra. ``parse`` and ``dead``
are pure; ``reap`` is the thin shell around docker, with ``run`` injected. Only new-style names
(``rp-test-<boot>-<ns>-<pid>-<hex4>``) are ever reaped (D-1).
"""

import os
import re
import subprocess
import sys
import uuid
from collections.abc import Callable, Iterable
from typing import NamedTuple

LABEL = "com.docker.compose.project"
TIMEOUT = 30
NO_PROC = "0"  # the boot id, and the namespace inode as 0, when there is no /proc
BOOT_ID = "/proc/sys/kernel/random/boot_id"
PID_NAMESPACE = "/proc/self/ns/pid"
_NAME = re.compile(
    r"rp-test-(?P<boot>[0-9a-f]{1,8})-(?P<ns>\d+)-(?P<pid>\d+)-(?P<tail>[0-9a-f]{4})"
)

Run = Callable[..., "subprocess.CompletedProcess[str]"]


class Stack(NamedTuple):
    """The parts of a new-style stack name."""

    boot: str
    ns: int
    pid: int


def boot_id() -> str:
    """The first 8 hex of this boot's id; ``0`` without ``/proc``."""
    try:
        with open(BOOT_ID, encoding="ascii") as handle:
            return handle.read().strip().replace("-", "")[:8] or NO_PROC
    except OSError:
        return NO_PROC


def pid_namespace() -> int:
    """The inode of this process's PID namespace; ``0`` without ``/proc``."""
    try:
        return os.stat(PID_NAMESPACE).st_ino
    except OSError:
        return 0


def stack_name() -> str:
    """A compose project name for this session: boot, PID namespace, pid and a random tail."""
    return f"rp-test-{boot_id()}-{pid_namespace()}-{os.getpid()}-{uuid.uuid4().hex[:4]}"


def parse(name: str) -> Stack | None:
    """The parts of a new-style name; ``None`` for any other project."""
    match = _NAME.fullmatch(name)
    if match is None:
        return None
    return Stack(match["boot"], int(match["ns"]), int(match["pid"]))


def alive(pid: int) -> bool:
    """Whether the process exists: ``kill 0`` succeeds or is refused for lack of permission."""
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def dead(projects: Iterable[str], boot: str, ns: int, alive: Callable[[int], bool]) -> list[str]:
    """The new-style projects of this boot and PID namespace whose process is gone.

    Without ``/proc`` our ``boot`` and ``ns`` are ``0``, which would match every other ``0``
    stack, so nothing is returned.
    """
    if boot == NO_PROC or ns == 0:
        return []
    found: list[str] = []
    for project in dict.fromkeys(projects):
        stack = parse(project)
        if stack and stack.boot == boot and stack.ns == ns and not alive(stack.pid):
            found.append(project)
    return found


def _docker(run: Run, args: list[str]) -> str:
    """One docker call with a timeout; raises ``RuntimeError`` with the reason on any failure."""
    try:
        done = run(["docker", *args], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except FileNotFoundError as error:
        raise RuntimeError("docker not found") from error
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"timed out after {TIMEOUT}s") from error
    except OSError as error:
        raise RuntimeError(str(error)) from error
    if done.returncode != 0:
        raise RuntimeError(f"exit {done.returncode}: {(done.stderr or '').strip()}")
    return done.stdout or ""


def _remove(run: Run, name: str) -> None:
    _docker(run, ["compose", "-p", name, "down", "-v", "--remove-orphans"])
    for kind in ("volume", "network"):
        left = _docker(run, [kind, "ls", "-q", "--filter", f"label={LABEL}={name}"]).split()
        if left:
            _docker(run, [kind, "rm", *left])


def reap(
    run: Run = subprocess.run,
    boot: str | None = None,
    ns: int | None = None,
    alive: Callable[[int], bool] = alive,
) -> None:
    """Remove the stacks, volumes and networks of dead runs; a failure warns and goes on."""
    boot = boot_id() if boot is None else boot
    ns = pid_namespace() if ns is None else ns
    try:
        listing = _docker(
            run, ["ps", "-a", "--filter", f"label={LABEL}", "--format", f'{{{{.Label "{LABEL}"}}}}']
        )
    except RuntimeError as error:
        print(f"could not reap stacks: {error}", file=sys.stderr)
        return
    for name in dead(listing.split(), boot, ns, alive):
        try:
            _remove(run, name)
        except RuntimeError as error:
            print(f"could not reap {name}: {error}", file=sys.stderr)
