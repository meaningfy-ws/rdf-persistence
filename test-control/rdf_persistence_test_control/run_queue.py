"""Queue heavy test runs on the machine and size their workers.

Run as ``uv run python -m rdf_persistence_test_control.run_queue --<command...>``: shares the machine's
core slots (files under the folder of ``$XDG_CACHE_HOME/meaningfy/pytest.lock``, or of
``TEST_QUEUE=<path>``; ``TEST_QUEUE=off`` for none), takes the working folder's lock, replaces the
argument ``@workers`` by the worker count, and execs the command with the folder and slot
descriptors inherited, so they live exactly as long as the command's process. Knobs:
``TEST_QUEUE_SLOTS``, ``TEST_QUEUE_MB``, ``TEST_QUEUE_CORES``, ``PYTEST_WORKER_MB``.
``python -m rdf_persistence_test_control.run_queue --workers`` prints the count. See the how-to
``howto/test.adoc``, section *Test control for your project*.
"""

import fcntl
import hashlib
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

__all__ = ["main", "workers"]

WORKERS_TOKEN = "@workers"
QUEUE_OFF = "off"  # TEST_QUEUE=off: no lock
DEFAULT_WORKER_MB = 1536
CORE_RESERVE = 3  # cores left to the machine when there are more than CORE_THRESHOLD
CORE_THRESHOLD = 6
RESERVED_SLOTS = 2  # slots a wide run always leaves free
ELASTIC_FLOOR = 4  # slots a wide run needs before it starts, unless alone
RETRY_SECONDS = 1
RECORD_BYTES = 512
RESERVE_KEY = "reserve_mb="
USAGE_EXIT = 2
LABEL_WORDS = 3
MEMINFO = Path("/proc/meminfo")


def workers(cpus: int | None, available_mb: int | None, per_worker_mb: int) -> int:
    """The core rule, capped by the memory available, at least 1."""
    if cpus is None:
        return 1
    count = cpus - CORE_RESERVE if cpus > CORE_THRESHOLD else cpus
    if available_mb is not None:
        count = min(count, available_mb // per_worker_mb)
    return max(1, count)


def slot_count(cpus: int | None) -> int:
    """The machine's core slots: the cores less the machine's reserve."""
    return workers(cpus, None, 1)


@dataclass(frozen=True)
class Demand:
    """What a run asks of the queue: any number of slots (elastic), a fixed number, or a range.

    A ranged run (``minimum`` > 0) takes up to ``slots`` and starts from ``minimum``.
    """

    elastic: bool = False
    slots: int = 1
    reserve_mb: int = 0
    minimum: int = 0


def _wide_max(slots: int) -> int:
    return max(1, slots - RESERVED_SLOTS)


def admit(  # noqa: PLR0913 - the pure rule's inputs, named by design.md PD-4
    free: int,
    others: bool,
    budget: int | None,
    demand: Demand,
    per_worker_mb: int,
    slots: int,
) -> int | None:
    """The slots (and workers) a run keeps at one attempt; None: it is refused and waits."""
    if demand.elastic:
        return _admit_elastic(free, others, budget, per_worker_mb, slots)
    if demand.minimum:
        return _admit_ranged(free, others, budget, demand, per_worker_mb)
    fits = free >= demand.slots and (budget is None or budget >= demand.reserve_mb)
    if fits or not others:
        return min(demand.slots, free)
    return None


def _admit_elastic(
    free: int, others: bool, budget: int | None, per_worker_mb: int, slots: int
) -> int | None:
    wide = _wide_max(slots)
    keep = min(wide, free - RESERVED_SLOTS) if others else wide
    count = keep if budget is None else min(keep, budget // per_worker_mb)
    if count >= min(ELASTIC_FLOOR, wide) or not others:
        return max(1, count)
    return None


def _admit_ranged(
    free: int, others: bool, budget: int | None, demand: Demand, per_worker_mb: int
) -> int | None:
    count = min(demand.slots, free)
    if budget is not None:
        count = min(count, budget // per_worker_mb)
    return max(1, count) if count >= demand.minimum or not others else None


def mem_available_mb(meminfo: str | None) -> int | None:
    """MemAvailable of a /proc/meminfo text in MB; None when absent."""
    for line in (meminfo or "").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return None


def read_meminfo() -> str | None:
    try:
        return MEMINFO.read_text()
    except OSError:
        return None


def lock_path(environ: Mapping[str, str]) -> Path:
    cache = environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(cache) / "meaningfy" / "pytest.lock"


def _holder_line(environ: Mapping[str, str], command: Sequence[str]) -> str:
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


def _collect(path: Path, plan: _Plan, sleep: Callable[[float], object]) -> _Admission:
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


def _setting(environ: Mapping[str, str], name: str, minimum: int, default: int) -> int:
    """An ASCII decimal integer of at least `minimum`, or `default` when unset or empty."""
    value = environ.get(name)
    if not value:
        return default
    if not (value.isascii() and value.isdigit() and int(value) >= minimum):
        kind = "a positive" if minimum >= 1 else "a non-negative"
        raise ValueError(f"{name} must be {kind} integer, got '{value}'")
    return int(value)


def _ascii_digits(text: str) -> bool:
    return text.isascii() and text.isdigit()


def _slots_setting(environ: Mapping[str, str]) -> tuple[int, int]:
    """TEST_QUEUE_SLOTS as (minimum, slots): a plain integer is (0, n), ``<min>-<max>`` a range."""
    value = environ.get("TEST_QUEUE_SLOTS", "")
    low, dash, high = value.partition("-")
    if not dash:
        return 0, _setting(environ, "TEST_QUEUE_SLOTS", 1, 1)
    if not (_ascii_digits(low) and _ascii_digits(high) and 1 <= int(low) <= int(high)):
        raise ValueError(
            f"TEST_QUEUE_SLOTS must be a positive integer or <min>-<max> with 1 <= min <= max,"
            f" got '{value}'"
        )
    return int(low), int(high)


@dataclass(frozen=True)
class _Settings:
    """The queue's knobs, validated once at the boundary (design.md PD-3)."""

    per_worker_mb: int
    slots: int
    reserve_mb: int
    cores: int  # 0: not set, the machine's own count
    minimum: int = 0  # > 0: TEST_QUEUE_SLOTS is a range, `slots` its upper end

    @classmethod
    def read(cls, environ: Mapping[str, str]) -> "_Settings":
        minimum, slots = _slots_setting(environ)
        return cls(
            minimum=minimum,
            per_worker_mb=_setting(environ, "PYTEST_WORKER_MB", 1, DEFAULT_WORKER_MB),
            slots=slots,
            reserve_mb=_setting(environ, "TEST_QUEUE_MB", 0, 0),
            cores=_setting(environ, "TEST_QUEUE_CORES", 1, 0),
        )


def main(  # noqa: PLR0913 - the config boundary's four seams, as the tests inject them
    argv: Sequence[str],
    environ: Mapping[str, str],
    *,
    cpu_count: Callable[[], int | None] = os.cpu_count,
    read_meminfo: Callable[[], str | None] = read_meminfo,
    execute: Callable[[str, list[str]], object] = os.execvp,
    sleep: Callable[[float], object] = time.sleep,
) -> int:
    try:
        settings = _Settings.read(environ)
    except ValueError as error:
        print(error, file=sys.stderr)
        return USAGE_EXIT
    cpus = settings.cores or cpu_count()
    per_worker_mb = settings.per_worker_mb
    if list(argv) == ["--workers"]:
        print(workers(cpus, mem_available_mb(read_meminfo()), per_worker_mb))
        return 0
    command = list(argv[1:] if argv[:1] == ["--"] else argv)
    if not command:
        print(
            "usage: python -m rdf_persistence_test_control.run_queue [--workers | -- <command...>]",
            file=sys.stderr,
        )
        return USAGE_EXIT
    if environ.get("TEST_QUEUE") == QUEUE_OFF:
        return _hand_over(_unqueued(command, cpus, per_worker_mb, read_meminfo), execute)
    plan = _plan(command, environ, settings, cpus, read_meminfo)
    path = Path(environ["TEST_QUEUE"]) if environ.get("TEST_QUEUE") else lock_path(environ)
    admission = _admission(path, plan, sleep)
    if admission is None:
        return USAGE_EXIT
    count = admission.count
    command = _with_workers(command, count, cpus, admission.free, admission.available_mb)
    return _hand_over(command, execute)


def _unqueued(
    command: list[str], cpus: int | None, per_worker_mb: int, meminfo: Callable[[], str | None]
) -> list[str]:
    """``TEST_QUEUE=off``: the worker count as the machine alone would give it."""
    available = mem_available_mb(meminfo()) if WORKERS_TOKEN in command else None
    return _with_workers(command, workers(cpus, available, per_worker_mb), cpus, None, available)


def _plan(
    command: list[str],
    environ: Mapping[str, str],
    settings: _Settings,
    cpus: int | None,
    meminfo: Callable[[], str | None],
) -> _Plan:
    ranged = WORKERS_TOKEN in command and settings.minimum > 0
    elastic = WORKERS_TOKEN in command and not ranged
    slots = slot_count(cpus)
    demand = Demand(
        elastic=elastic,
        slots=min(settings.slots, slots),
        reserve_mb=0 if elastic else settings.reserve_mb,
        minimum=min(settings.minimum, slots) if ranged else 0,
    )
    return _Plan(demand, slots, settings.per_worker_mb, _holder_line(environ, command), meminfo)


def _admission(path: Path, plan: _Plan, sleep: Callable[[float], object]) -> _Admission | None:
    try:
        return _collect(path, plan, sleep)
    except OSError as error:
        print(f"cannot open the test queue lock {path}: {error}", file=sys.stderr)
        return None


def _with_workers(
    command: list[str], count: int, cpus: int | None, free: int | None, available: int | None
) -> list[str]:
    """The command with the worker count in place of the token; the count line goes to stderr."""
    if WORKERS_TOKEN not in command:
        return command
    memory = f"{available} MB available" if available is not None else "memory unknown"
    slots = f"{free} free, " if free is not None else ""
    print(
        f"test queue: {count} workers ({cpus} cores, {slots}{memory})", file=sys.stderr, flush=True
    )
    return [str(count) if word == WORKERS_TOKEN else word for word in command]


def _hand_over(command: list[str], execute: Callable[[str, list[str]], object]) -> int:
    try:
        execute(command[0], command)
    except OSError as error:
        print(f"cannot run {command[0]}: {error}", file=sys.stderr)
        return 127
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))  # noqa: TID251 - the command line is this module's config boundary
