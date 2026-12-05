"""The machine-wide test queue (agent-test-control PD-1, PD-3): `test-control/rdf_persistence_test_control/run_queue.py`.

Pure rules and the argument handling run in-process with injected seams (cpu count, meminfo text,
the exec call). The lock itself is proved with real child processes: no sleeps, a child signals
readiness on its stdout pipe.
"""

import fcntl
import hashlib
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from rdf_persistence_test_control import queue_rule
from rdf_persistence_test_control import run_queue as queue

pytestmark = pytest.mark.spec(
    "rp-testkit",
    "The test queue shares a machine's core slots among one user's runs",
    confidence="medium",
)

REPO = Path(__file__).resolve().parents[3]
PYTHON = sys.executable
READY_THEN_WAIT = "import sys; print('ready', flush=True); sys.stdin.read()"
MEMINFO = "MemTotal:       65536000 kB\nMemFree:         1000 kB\nMemAvailable:   41943040 kB\n"


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
@pytest.mark.parametrize(
    ("cpus", "available_mb", "expected"),
    [
        (20, 40960, 17),
        (20, 12288, 8),
        (20, 1000, 1),
        (8, None, 5),
        (7, None, 4),
        (6, None, 6),
        (4, None, 4),
        (1, None, 1),
        (None, None, 1),
        (None, 40960, 1),
    ],
)
def test_workers_follow_cores_capped_by_memory(cpus, available_mb, expected):
    assert queue.workers(cpus, available_mb, 1536) == expected, "the worker count is wrong"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (MEMINFO, 40960),
        ("MemTotal: 1 kB\n", None),
        ("", None),
        (None, None),
    ],
)
def test_mem_available_is_read_from_meminfo_text(text, expected):
    assert queue_rule.mem_available_mb(text) == expected, "MemAvailable was misread"


class Exec:
    """A stand-in for os.execvp that records the call instead of replacing the process."""

    def __init__(self):
        self.calls = []

    def __call__(self, file, argv):
        self.calls.append((file, list(argv)))


def run_in_process(argv, tmp_path, *, meminfo=MEMINFO, cpus=20, **env):
    lock = env.pop("TEST_QUEUE", str(tmp_path / "pytest.lock"))
    environ = {"TEST_QUEUE": lock, **env}
    execute = Exec()
    code = queue.main(
        argv,
        environ,
        cpu_count=lambda: cpus,
        read_meminfo=lambda: meminfo,
        execute=execute,
    )
    return code, execute.calls, Path(lock)


@pytest.mark.spec(
    "rp-testkit",
    "The test queue shares a machine's core slots among one user's runs",
    "the worker count",
    part=True,
)
def test_the_workers_token_is_replaced_and_announced(tmp_path, capsys):
    _, calls, _ = run_in_process(["--", "pytest", "-n", "@workers", "tests"], tmp_path)
    assert calls == [("pytest", ["pytest", "-n", "15", "tests"])], "the token was not replaced"
    assert (
        "test queue: 15 workers (20 cores, 17 free, 40960 MB available)" in capsys.readouterr().err
    ), "the count line is missing or wrong"


def test_the_count_line_says_memory_unknown_without_meminfo(tmp_path, capsys):
    _, calls, _ = run_in_process(["--", "pytest", "-n", "@workers"], tmp_path, meminfo=None, cpus=8)
    assert calls[0][1] == ["pytest", "-n", "3"], "no memory cap expected without meminfo"
    assert "test queue: 3 workers (8 cores, 5 free, memory unknown)" in capsys.readouterr().err, (
        "the unknown-memory line is wrong"
    )


def test_the_token_is_replaced_with_the_queue_off(tmp_path):
    code, calls, lock = run_in_process(
        ["--", "pytest", "-n", "@workers"], tmp_path, TEST_QUEUE="off"
    )
    assert code == 0, "the module should hand over to the command"
    assert calls[0][1] == ["pytest", "-n", "17"], "the token must be replaced when the queue is off"
    assert not lock.exists(), "the queue off must open no lock file"
    assert list(tmp_path.iterdir()) == [], "the queue off must create nothing"


def test_a_literal_count_runs_unchanged(tmp_path, capsys):
    _, calls, _ = run_in_process(["--", "pytest", "-n", "3"], tmp_path)
    assert calls[0][1] == ["pytest", "-n", "3"], "a literal count must be left alone"
    assert "workers" not in capsys.readouterr().err, "no count line without the token"


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
def test_the_worker_memory_is_configurable(tmp_path):
    _, calls, _ = run_in_process(
        ["--", "pytest", "-n", "@workers"],
        tmp_path,
        meminfo="MemAvailable: 12582912 kB\n",
        PYTEST_WORKER_MB="4096",
    )
    assert calls[0][1][-1] == "3", "12288 MB at 4096 MB each is 3 workers"


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
@pytest.mark.parametrize(
    ("cpus", "meminfo", "per_worker_mb"),
    [
        (20, MEMINFO, 1536),
        (20, "MemAvailable: 12582912 kB\n", 1536),
        (8, None, 1536),
        (4, MEMINFO, 4096),
    ],
)
def test_alone_the_token_equals_the_workers_rule(tmp_path, cpus, meminfo, per_worker_mb):
    """TC-0: alone, `@workers` is `workers(cpus, MemAvailable, per_worker_mb)`."""
    _, calls, _ = run_in_process(
        QUEUED, tmp_path, meminfo=meminfo, cpus=cpus, PYTEST_WORKER_MB=str(per_worker_mb)
    )
    available = queue_rule.mem_available_mb(meminfo)
    expected = max(
        1,
        min(
            queue.slot_count(cpus) - queue_rule.RESERVED_SLOTS,
            queue.workers(cpus, available, per_worker_mb),
        ),
    )
    assert calls[0][1][-1] == str(expected), "alone, the token is the workers rule less two slots"


def test_workers_flag_prints_the_count(tmp_path, capsys):
    code, calls, lock = run_in_process(["--workers"], tmp_path)
    assert (code, calls) == (0, []), "--workers runs no command"
    assert capsys.readouterr().out.strip() == "17", "--workers must print the count"
    assert not lock.exists(), "--workers must not take the lock"


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"TEST_QUEUE_LABEL": "test-unit"}, "test-unit"),
        ({}, "pytest -n 3"),
    ],
)
def test_the_holder_line_carries_the_label(tmp_path, env, expected):
    run_in_process(["--", "pytest", "-n", "3", "tests"], tmp_path, **env)
    line = (tmp_path / "cores" / "0").read_text().splitlines()[0]
    parts = line.split()
    assert parts[0] == Path.cwd().name, "the line must start with the repository folder"
    assert " ".join(parts[1:-2]) == expected, "the label is wrong"
    assert parts[-2] == str(os.getpid()), "the line must carry the pid"
    assert time.strptime(parts[-1], "%H:%M:%S"), "the time must be HH:MM:SS"


def test_a_shorter_holder_line_leaves_no_residue(tmp_path):
    slot = tmp_path / "cores" / "0"
    slot.parent.mkdir()
    slot.write_text("x" * 300)
    run_in_process(["--", "pytest"], tmp_path)
    assert "xxxx" not in slot.read_text(), "the old record must be truncated away"


def test_the_default_lock_is_under_the_cache_folder(tmp_path):
    execute = Exec()
    queue.main(
        ["--", "pytest"],
        {"XDG_CACHE_HOME": str(tmp_path)},
        cpu_count=lambda: 4,
        read_meminfo=lambda: None,
        execute=execute,
    )
    assert (tmp_path / "meaningfy" / "cores" / "gate").is_file(), (
        "the default queue folder is wrong"
    )
    assert not (tmp_path / "meaningfy" / "pytest.lock").exists(), "the old lock must stay unopened"


@pytest.mark.spec(
    "rp-testkit", "A project queues and selects its tests with the testkit", confidence="medium"
)
def test_an_unwritable_lock_folder_exits_2_naming_the_path(tmp_path, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("")
    lock = blocker / "sub" / "pytest.lock"
    code, calls, _ = run_in_process(["--", "pytest"], tmp_path, TEST_QUEUE=str(lock))
    assert code == 2, "an unwritable folder must exit 2"
    assert calls == [], "no command may run"
    assert str(lock) in capsys.readouterr().err, "the message must name the path"


WIDE = queue_rule.Demand(elastic=True)
TWO_SLOTS = queue_rule.Demand(slots=2, reserve_mb=3072)
ONE_SLOT = queue_rule.Demand()
RANGE = queue_rule.Demand(slots=6, minimum=2, reserve_mb=3072)
BIG = 40960


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
@pytest.mark.parametrize(
    ("slots", "free", "others", "budget", "demand", "expected"),
    [
        # elastic: wide_max = S - 2 alone, S - 2 - 2 beside others, floor min(4, wide_max)
        (17, 17, False, BIG, WIDE, 15),
        (17, 17, False, None, WIDE, 15),
        (17, 15, True, BIG, WIDE, 13),
        (17, 15, True, None, WIDE, 13),
        (17, 6, True, BIG, WIDE, 4),
        (17, 5, True, BIG, WIDE, None),
        (17, 15, True, 3000, WIDE, None),
        (17, 15, True, 6144, WIDE, 4),
        (17, 17, False, 0, WIDE, 1),
        (17, 17, False, -100, WIDE, 1),
        (5, 5, True, BIG, WIDE, 3),
        (5, 3, True, BIG, WIDE, None),
        (4, 4, False, BIG, WIDE, 2),
        (2, 2, False, BIG, WIDE, 1),
        (2, 2, True, BIG, WIDE, None),
        (1, 1, False, BIG, WIDE, 1),
        # fixed: any slot, the reserved ones too; memory only when it reserves some
        (17, 2, True, BIG, TWO_SLOTS, 2),
        (17, 1, True, BIG, TWO_SLOTS, None),
        (17, 1, False, BIG, TWO_SLOTS, 1),
        (17, 17, True, 3000, TWO_SLOTS, None),
        (17, 17, True, 3072, TWO_SLOTS, 2),
        (17, 17, True, None, TWO_SLOTS, 2),
        (17, 17, False, 0, TWO_SLOTS, 2),
        (17, 0, True, BIG, ONE_SLOT, None),
        # ranged: min(max, free, budget // worker_mb), admitted from min, or alone
        (17, 2, True, BIG, RANGE, 2),
        (17, 17, False, BIG, RANGE, 6),
        (17, 17, True, BIG, RANGE, 6),
        (17, 17, True, 6144, RANGE, 4),
        (17, 17, True, 3000, RANGE, None),
        (17, 17, False, 0, RANGE, 1),
        (17, 1, True, BIG, RANGE, None),
        (17, 1, False, BIG, RANGE, 1),
    ],
)
def test_admit_decides_from_free_slots_others_and_budget(
    slots, free, others, budget, demand, expected
):
    """TC-1: the pure admission rule; None means refused, else the slots (workers) kept."""
    assert queue_rule.admit(free, others, budget, demand, 1536, slots) == expected, (
        f"admit({free=}, {others=}, {budget=}, {demand=}, S={slots})"
    )


QUEUED = ["--", "pytest", "-n", "@workers"]


@pytest.mark.parametrize(
    ("argv", "value", "ok"),
    [
        (["--workers"], "abc", False),
        (["--workers"], "0", False),
        (["--workers"], "-1", False),
        (["--workers"], "²", False),
        (["--workers"], "2048", True),
        (["--workers"], "", True),
        (QUEUED, "abc", False),
        (QUEUED, "0", False),
        (QUEUED, "-1", False),
        (QUEUED, "2048", True),
    ],
)
def test_the_worker_memory_must_be_a_positive_integer(tmp_path, capsys, argv, value, ok):
    code, calls, _ = run_in_process(argv, tmp_path, PYTEST_WORKER_MB=value)

    err = capsys.readouterr().err
    message = f"PYTEST_WORKER_MB must be a positive integer, got '{value}'"
    assert (message in err) is (not ok), f"the usage line for {value!r}"
    assert (code == queue.USAGE_EXIT) is (not ok), f"exit status for {value!r}"
    assert ok or calls == [], "a bad value runs nothing"


@pytest.mark.parametrize(
    ("name", "value", "kind", "ok"),
    [
        ("TEST_QUEUE_SLOTS", "0", "a positive", False),
        ("TEST_QUEUE_SLOTS", "2", "a positive", True),
        ("TEST_QUEUE_CORES", "abc", "a positive", False),
        ("TEST_QUEUE_CORES", "", "a positive", True),
        ("TEST_QUEUE_MB", "-1", "a non-negative", False),
        ("TEST_QUEUE_MB", "0", "a non-negative", True),
    ],
)
def test_the_queue_knobs_must_be_integers_in_range(tmp_path, capsys, name, value, kind, ok):
    code, calls, _ = run_in_process(QUEUED, tmp_path, **{name: value})

    message = f"{name} must be {kind} integer, got '{value}'"
    assert (message in capsys.readouterr().err) is (not ok), f"the usage line for {name}={value!r}"
    assert (code == queue.USAGE_EXIT) is (not ok), f"exit status for {name}={value!r}"
    assert ok or (calls == [] and not (tmp_path / "cores").exists()), "a bad value takes no lock"


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
@pytest.mark.parametrize(
    ("value", "workers", "ok"),
    [
        ("2-6", "6", True),
        ("3-3", "3", True),
        ("2-30", "17", True),
        ("0-2", None, False),
        ("3-2", None, False),
        ("a-b", None, False),
        ("2-", None, False),
        ("²-3", None, False),
    ],
)
def test_a_ranged_slots_value_is_parsed_and_sizes_the_token(tmp_path, capsys, value, workers, ok):
    code, calls, _ = run_in_process(QUEUED, tmp_path, TEST_QUEUE_SLOTS=value)

    err = capsys.readouterr().err
    assert ("TEST_QUEUE_SLOTS must be" in err) is (not ok), f"the usage line for {value!r}"
    assert (code == queue.USAGE_EXIT) is (not ok), f"exit status for {value!r}"
    assert ok or (calls == [] and not (tmp_path / "cores").exists()), "a bad range takes no lock"
    assert not ok or calls[0][1][-1] == workers, f"the token for {value!r}"


@pytest.mark.spec(
    "rp-testkit", "A project queues and selects its tests with the testkit", confidence="medium"
)
def test_a_command_that_cannot_be_executed_exits_127_naming_it(capsys):
    def refuse(file, argv):
        raise FileNotFoundError(2, "No such file or directory")

    code = queue.main(
        ["--", "no-such-command", "-x"],
        {"TEST_QUEUE": "off"},
        cpu_count=lambda: 4,
        read_meminfo=lambda: None,
        execute=refuse,
    )

    assert code == 127, "a command that cannot start is 127"
    assert "cannot run no-such-command:" in capsys.readouterr().err, "the command is named"


QUEUE_KNOBS = {"TEST_QUEUE_LABEL", "TEST_QUEUE_SLOTS", "TEST_QUEUE_MB", "TEST_QUEUE_CORES"}


def run_queue(args, lock, *, cwd=REPO, **env):
    inherited = {k: v for k, v in os.environ.items() if k not in QUEUE_KNOBS}
    full = {**inherited, "PYTHONPATH": str(REPO), "TEST_QUEUE": str(lock), **env}
    return subprocess.Popen(
        [PYTHON, "-m", "rdf_persistence_test_control.run_queue", "--", *args],
        cwd=cwd,
        env=full,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


@pytest.mark.parametrize("code", [0, 3])
def test_a_free_lock_execs_the_command_and_keeps_its_exit_code(tmp_path, code):
    process = run_queue([PYTHON, "-c", f"import sys; sys.exit({code})"], tmp_path / "l")
    process.communicate()
    assert process.returncode == code, "the module's exit code is the command's"


CORES = {"TEST_QUEUE_CORES": "20", "PYTEST_WORKER_MB": "1"}  # S = 17, memory never binds
SLOTS = 17


def folder_lock(queue_folder, cwd):
    key = hashlib.sha256(os.path.realpath(cwd).encode()).hexdigest()[:16]
    return queue_folder / "folders" / key


def is_held(path):
    fd = os.open(path, os.O_RDWR | os.O_CREAT)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def free_slots(queue_folder):
    return sum(not is_held(queue_folder / "cores" / str(n)) for n in range(SLOTS))


def workspace(tmp_path, name):
    folder = tmp_path / name
    folder.mkdir(exist_ok=True)
    return folder


def start_holder(tmp_path, name, *, slots=None, mb=None, command=None):
    """A queued run in its own folder that waits on stdin; `slots` None: a `@workers` run."""
    env = dict(CORES)
    if slots is not None:
        env["TEST_QUEUE_SLOTS"] = str(slots)
    if mb is not None:
        env["TEST_QUEUE_MB"] = str(mb)
    args = command or [PYTHON, "-c", READY_THEN_WAIT, *([] if slots else ["@workers"])]
    holder = run_queue(args, tmp_path / "q" / "pytest.lock", cwd=workspace(tmp_path, name), **env)
    assert holder.stdout.readline().strip() == "ready", f"holder {name} never started"
    return holder


def stop(*processes):
    for process in processes:
        process.kill()
        process.communicate()


PROBE = """
import fcntl, hashlib, os, subprocess, sys
q = sys.argv[1]
def held(path):
    fd = os.open(path, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
key = hashlib.sha256(os.path.realpath(os.getcwd()).encode()).hexdigest()[:16]
slots = sum(held(f"{q}/cores/{n}") for n in range(17))
grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                              stdin=subprocess.DEVNULL)
print(f"gate={held(q + '/cores/gate')} folder={held(q + '/folders/' + key)} slots={slots}"
      f" grandchild={grandchild.pid}", flush=True)
sys.stdin.read()
"""


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
def test_the_command_holds_folder_and_slots_not_the_gate_and_sigterm_frees_all(tmp_path):
    """TC-6: a grandchild (default close_fds) holds nothing; killing the run frees every lock."""
    folder = workspace(tmp_path, "w")
    process = run_queue(
        [PYTHON, "-c", PROBE, str(tmp_path / "q")],
        tmp_path / "q" / "pytest.lock",
        cwd=folder,
        **CORES,
    )
    fields = dict(part.split("=") for part in process.stdout.readline().split())
    try:
        assert fields["gate"] == "False", "the gate must be closed before the exec"
        assert fields["folder"] == "True", "the command must hold the folder lock"
        assert fields["slots"] == "1", "the command must hold exactly its one slot"
        process.send_signal(signal.SIGTERM)
        process.wait()
        assert process.returncode == -signal.SIGTERM, "the signal must reach the command itself"
        assert os.kill(int(fields["grandchild"]), 0) is None, "the grandchild must outlive the run"
        assert not is_held(folder_lock(tmp_path / "q", folder)), "the folder lock must be freed"
        assert free_slots(tmp_path / "q") == SLOTS, "a grandchild must hold no slot"
        assert not is_held(tmp_path / "q" / "cores" / "gate"), "the gate must be free"
    finally:
        os.kill(int(fields["grandchild"]), signal.SIGKILL)
        process.stdout.close()
        process.stderr.close()
        process.stdin.close()


@pytest.mark.spec(
    "rp-testkit",
    "The test queue shares a machine's core slots among one user's runs",
    "a run is killed",
    part=True,
)
def test_a_run_waits_when_every_slot_is_held_and_starts_when_the_holder_dies(tmp_path):
    """TC-3: the waiting line once, naming the holder; start when it dies; `waited`."""
    holder = start_holder(tmp_path, "holder", slots=SLOTS)
    waiter = run_queue(
        [PYTHON, "-c", "print('ran')"],
        tmp_path / "q" / "pytest.lock",
        cwd=workspace(tmp_path, "waiter"),
        **CORES,
    )
    first = waiter.stderr.readline().strip()
    stop(holder)
    out, err = waiter.communicate(timeout=60)
    assert first.startswith("waiting for the test queue: holder "), f"the waiting line: {first!r}"
    assert out.strip() == "ran", "the command must run once the slots are free"
    assert "test queue: waited" in err, "the wait must be reported"
    assert err.count("waiting for the test queue") == 0, "the waiting line is printed once"
    assert (tmp_path / "q" / "cores" / "0").exists(), "queue files must never be unlinked"


@pytest.mark.spec(
    "rp-testkit", "The test queue shares a machine's core slots among one user's runs"
)
@pytest.mark.parametrize("same_folder", [True, False])
def test_the_same_folder_waits_and_another_folder_does_not(tmp_path, same_folder):
    """TC-4: one heavy run per working folder, although slots are free."""
    holder = start_holder(tmp_path, "w1", slots=1)
    waiter = run_queue(
        [PYTHON, "-c", "print('ran')"],
        tmp_path / "q" / "pytest.lock",
        cwd=workspace(tmp_path, "w1" if same_folder else "w2"),
        **CORES,
    )
    if same_folder:
        first = waiter.stderr.readline()
        assert first.startswith("waiting for the test queue: w1 "), (
            f"must name the holder: {first!r}"
        )
        stop(holder)
    out, err = waiter.communicate(timeout=60)
    assert out.strip() == "ran", "the command must run"
    assert ("waiting for the test queue" in err) is False, "the waiting line is printed once"
    if not same_folder:
        stop(holder)


@pytest.mark.spec(
    "rp-testkit",
    "The test queue shares a machine's core slots among one user's runs",
    "a container run and a lane side by side",
)
def test_a_wide_run_leaves_two_slots_free_beside_a_container_run(tmp_path):
    """TC-2: a 2-slot 3072 MB holder; `@workers` starts with S - 4 = 13 and two slots stay free."""
    holder = start_holder(tmp_path, "containers", slots=2, mb=3072)
    probe = (
        "import fcntl, os, sys\n"
        "free = 0\n"
        "for n in range(17):\n"
        "    fd = os.open(f'{sys.argv[2]}/cores/{n}', os.O_RDWR)\n"
        "    try:\n"
        "        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); free += 1\n"
        "    except BlockingIOError:\n"
        "        pass\n"
        "    os.close(fd)\n"
        "print(sys.argv[1], free)\n"
    )
    wide = run_queue(
        [PYTHON, "-c", probe, "@workers", str(tmp_path / "q")],
        tmp_path / "q" / "pytest.lock",
        cwd=workspace(tmp_path, "wide"),
        **CORES,
    )
    out, err = wide.communicate(timeout=60)
    stop(holder)
    assert out.split() == ["13", "2"], f"S - 4 workers and two slots free expected: {out} {err}"
    assert "13 workers (20 cores, 15 free," in err, "the count line names the free slots"


@pytest.mark.spec(
    "rp-testkit",
    "The test queue shares a machine's core slots among one user's runs",
    "a narrow run beside a wide one",
    part=True,
)
def test_a_fixed_run_starts_beside_a_lone_wide_run_and_a_second_wide_run_waits(tmp_path):
    """TC-2a: a lone wide run holds S - 2 = 15; a 2-slot run starts at once; another wide waits."""
    wide = start_holder(tmp_path, "wide")
    assert free_slots(tmp_path / "q") == 2, "a lone wide run must leave two slots free"
    fixed = run_queue(
        [PYTHON, "-c", "print('ran')"],
        tmp_path / "q" / "pytest.lock",
        cwd=workspace(tmp_path, "fixed"),
        TEST_QUEUE_SLOTS="2",
        **CORES,
    )
    assert fixed.communicate(timeout=60)[0].strip() == "ran", "the fixed run must start at once"
    second = run_queue(
        [PYTHON, "-c", "print('ran')", "@workers"],
        tmp_path / "q" / "pytest.lock",
        cwd=workspace(tmp_path, "second"),
        **CORES,
    )
    first = second.stderr.readline()
    stop(wide, second)
    assert first.startswith("waiting for the test queue: wide "), (
        f"a second wide run waits: {first!r}"
    )


@pytest.mark.spec(
    "rp-testkit",
    "The test queue shares a machine's core slots among one user's runs",
    "a narrow run beside a waiting wide one",
)
def test_a_fixed_run_starts_beside_a_wide_run_short_of_its_floor(tmp_path):
    """TC-2b: 12 slots held leave 5 free; a wide run (needs 4 + 2) waits; a 2-slot run starts."""
    holder = start_holder(tmp_path, "holder", slots=12)
    wide = run_queue(
        [PYTHON, "-c", "print('ran')", "@workers"],
        tmp_path / "q" / "pytest.lock",
        cwd=workspace(tmp_path, "wide"),
        **CORES,
    )
    first = wide.stderr.readline()
    fixed = run_queue(
        [PYTHON, "-c", "print('ran')"],
        tmp_path / "q" / "pytest.lock",
        cwd=workspace(tmp_path, "fixed"),
        TEST_QUEUE_SLOTS="2",
        **CORES,
    )
    out = fixed.communicate(timeout=60)[0]
    stop(holder, wide)
    assert first.startswith("waiting for the test queue:"), f"the wide run must wait: {first!r}"
    assert out.strip() == "ran", "the fixed run must start beside the waiting wide run"
