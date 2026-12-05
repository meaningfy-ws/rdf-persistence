"""The queue's slots: the folder lock, the slot files and their records, and the plan of one run.

``run_queue`` is the tool; the rule that decides how many slots a run keeps is ``queue_rule``.
"""

import fcntl
import hashlib
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from rdf_persistence_test_control.queue_rule import Demand, admit, mem_available_mb

RETRY_SECONDS = 1
RECORD_BYTES = 512
RESERVE_KEY = "reserve_mb="
LABEL_WORDS = 3


def holder_line(environ: Mapping[str, str], command: Sequence[str]) -> str:
    label = environ.get("TEST_QUEUE_LABEL") or " ".join(command[:LABEL_WORDS])
    return f"{Path.cwd().name} {label} {os.getpid()} {time.strftime('%H:%M:%S')}"


def _open(path: Path) -> int:
    """A queue file: created, never truncated or unlinked, closed on exec until handed over."""
    return os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o644)


def _try_lock(fd: int) -> bool:
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def _read_record(fd: int) -> tuple[str, int]:
    """The holder line and the reserved MB of a queue file; empty and 0 when unwritten."""
    lines = os.pread(fd, RECORD_BYTES, 0).decode(errors="replace").splitlines()
    reserve = 0
    for line in lines[1:]:
        value = line.removeprefix(RESERVE_KEY)
        if line.startswith(RESERVE_KEY) and value.isascii() and value.isdigit():
            reserve = int(value)
    return (lines[0].strip() if lines else ""), reserve


def _write_record(fd: int, line: str, reserve_mb: int) -> None:
    data = f"{line}\n{RESERVE_KEY}{reserve_mb}\n".encode()
    os.pwrite(fd, data, 0)
    os.ftruncate(fd, len(data))


class _Wait:
    """Says once that the run waits, and how long it waited once it starts."""

    def __init__(self) -> None:
        self.started: float | None = None

    def say(self, holders: Sequence[str]) -> None:
        if self.started is None:
            self.started = time.monotonic()
            named = "; ".join(dict.fromkeys(holder for holder in holders if holder))
            print(
                f"waiting for the test queue: {named or 'holder unknown'}",
                file=sys.stderr,
                flush=True,
            )

    def report(self) -> None:
        if self.started is not None:
            waited = round(time.monotonic() - self.started)
            print(f"test queue: waited {waited}s", file=sys.stderr, flush=True)


@dataclass(frozen=True)
class _Admission:
    count: int
    free: int
    available_mb: int | None


def _lock_folder(queue_folder: Path, wait: _Wait, line: str) -> int:
    """One heavy run per working folder: take its lock, waiting for the run that holds it."""
    key = hashlib.sha256(os.path.realpath(Path.cwd()).encode()).hexdigest()[:16]
    fd = _open(queue_folder / "folders" / key)
    if not _try_lock(fd):
        wait.say([_read_record(fd)[0]])
        fcntl.flock(fd, fcntl.LOCK_EX)
    _write_record(fd, line, 0)
    return fd


@dataclass(frozen=True)
class _Plan:
    """What one run asks and records: its demand, the machine's slots, the record line, the seams."""

    demand: Demand
    slots: int
    per_worker_mb: int
    line: str
    meminfo: Callable[[], str | None]


def _attempt(cores: Path, plan: _Plan, wait: _Wait) -> tuple[_Admission, list[int]] | None:
    """One try under the gate: the admission and the slots kept, or None with everything released."""
    slots, demand, line = plan.slots, plan.demand, plan.line
    gate = _open(cores / "gate")
    taken: list[int] = []
    try:
        if not _try_lock(gate):
            wait.say([])
            fcntl.flock(gate, fcntl.LOCK_EX)
        holders: list[str] = []
        reserved = 0
        for number in range(slots):
            fd = _open(cores / str(number))
            if _try_lock(fd):
                taken.append(fd)
                continue
            holder, reserve = _read_record(fd)
            holders.append(holder)
            reserved += reserve
            os.close(fd)
        available = mem_available_mb(plan.meminfo())
        budget = None if available is None else available - reserved
        count = admit(len(taken), bool(holders), budget, demand, plan.per_worker_mb, slots)
        if count is None:
            wait.say(holders)
            _close_all(taken)
            return None
        free = len(taken)
        _close_all(taken[count:])
        del taken[count:]
        for index, fd in enumerate(taken):
            _write_record(fd, line, demand.reserve_mb if index == 0 else 0)
        return _Admission(count, free, available), taken
    except BaseException:
        _close_all(taken)
        raise
    finally:
        os.close(gate)


def _close_all(fds: Sequence[int]) -> None:
    for fd in fds:
        os.close(fd)


def collect(path: Path, plan: _Plan, sleep: Callable[[float], object]) -> _Admission:
    """Take the folder lock, then slots by attempts; keep both for the exec."""
    queue_folder = path.parent
    (queue_folder / "cores").mkdir(parents=True, exist_ok=True)
    (queue_folder / "folders").mkdir(exist_ok=True)
    wait = _Wait()
    folder = _lock_folder(queue_folder, wait, plan.line)
    while (result := _attempt(queue_folder / "cores", plan, wait)) is None:
        sleep(RETRY_SECONDS)
    admission, kept = result
    for fd in (folder, *kept):
        os.set_inheritable(fd, True)
    wait.report()
    return admission
