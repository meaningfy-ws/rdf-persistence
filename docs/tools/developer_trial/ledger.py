"""The ledger of the developer trial: what is charged, which trial may start and how one ended
(developer-trial-pilot D-6 and D-8).

The ledger is a file of JSON lines. A trial has a `started` line, charged with its whole limit, and
later a `finished` line, whose charge replaces the first. The two are told apart by their fields, which
are fixed, as are the values that are text: so no free text can enter the repository with them.

Nothing here locks the ledger: `trial.py` holds the lock from before it reads until after it appends.
"""

import hashlib
import json
import math
import os
import re
import runpy
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

TRIAL_USD = 3
PILOT_USD = 30
REHEARSALS_USD = 9  # for these tasks together, whatever the setup mark (D-29)
REHEARSED = ("1", "2", "3")
# The layers of `apps/` that each task starts from; its solution adds the layer of its own name.
STARTS: dict[str, tuple[str, ...]] = {
    "1": ("0",),
    "2": ("0", "1"),
    "3": ("0", "1", "2"),
    "4": (),
}
REHEARSAL, COUNTED = "rehearsal", "counted"
WANTED = {REHEARSAL: 1, COUNTED: 5}
MODEL = "claude-sonnet-5-6"
DONE, NOT_DONE, BROKEN = "done", "not done", "broken"
PYTHON_CACHE = "__pycache__"
TIMED_OUT = 124
OWN_CAP = "error_max_budget_usd"
LIMIT = "limit"
SOURCE_SIGNS = ("/opt/venv", "site-packages", "getsource", "pydoc", "help(", "__file__")
# By path, because `python3 -I` leaves the folder of the script out of the import path.
STEPS: dict[str, tuple] = runpy.run_path(str(Path(__file__).with_name("check.py")))["STEPS"]
STEP_NAMES = {name for steps in STEPS.values() for name, _ in steps}

Line = dict[str, Any]


class LedgerError(Exception):
    """The ledger cannot be trusted, or a line may not enter it. No trial starts."""


def _one_of(*values: str) -> Callable[[object], bool]:
    return lambda value: isinstance(value, str) and value in values


def _like(pattern: str) -> Callable[[object], bool]:
    return lambda value: isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _whole(value: object) -> bool:
    return type(value) is int and value >= 0


def _amount(value: object) -> bool:
    return type(value) in (int, float) and 0 <= value < math.inf


TRIAL_FIELDS: dict[str, Callable[[Any], bool]] = {
    "number": _whole,
    "task": _one_of(*STARTS),
    "kind": _one_of(*WANTED),
    "release": _like(r"[0-9]+\.[0-9]+\.[0-9]+"),
    "model": _one_of(MODEL),
    "mark": _like("[0-9a-f]{64}"),
}
STARTED_FIELDS = TRIAL_FIELDS | {"usd": lambda value: _amount(value) and value == TRIAL_USD}
FINISHED_FIELDS = TRIAL_FIELDS | {
    "outcome": _one_of(DONE, NOT_DONE, BROKEN),
    "ended_by": _one_of("agent", "limit", "time", "broken"),
    "failed_step": lambda value: value is None or _one_of(*STEP_NAMES)(value),
    "minutes": _amount,
    "turns": lambda value: value is None or _whole(value),  # a killed session reports none
    "usd": _amount,
    "source_opened": lambda value: isinstance(value, bool),
}


def _parsed(text: bytes | str) -> Any:
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def _written(line: Line) -> bytes:
    return json.dumps(line).encode() + b"\n"


def _has(line: object, fields: dict[str, Callable[[Any], bool]]) -> bool:
    return (
        isinstance(line, dict)
        and line.keys() == fields.keys()
        and all(holds(line[name]) for name, holds in fields.items())
    )


def trials(ledger: bytes, copy: bytes) -> list[Line]:
    """The last line of each trial, in order. `copy` is the ledger's copy in the repository, or empty.

    A line that cannot be read is never skipped: it may be a trial that cost money.
    """
    if not ledger.startswith(copy) or copy[-1:] not in (b"", b"\n"):
        raise LedgerError("the copy in the repository is not the beginning of the ledger")
    *lines, rest = ledger.split(b"\n")
    if rest:
        raise LedgerError("the last line of the ledger has no end")
    found: list[Line] = []
    for at, text in enumerate(lines, 1):
        line = _parsed(text)
        begins = _has(line, STARTED_FIELDS)
        # Written again it must be the same, or a field that is named twice would hide a text.
        if not (begins or _has(line, FINISHED_FIELDS)) or _written(line) != text + b"\n":
            raise LedgerError(f"line {at} of the ledger is not one of ours")
        if begins:
            if line["number"] != len(found) + 1:
                raise LedgerError(f"line {at} of the ledger starts a trial out of order")
            found.append(line)
            continue
        open_trial = {name: line[name] for name in TRIAL_FIELDS} | {"usd": TRIAL_USD}
        if open_trial not in found:
            raise LedgerError(f"line {at} of the ledger finishes no trial that is open")
        found[line["number"] - 1] = line
    return found


def charged(known: list[Line]) -> Decimal:
    """In decimals, because a sum of floats can miss the limit by its last digit."""
    return sum((Decimal(str(trial["usd"])) for trial in known), Decimal(0))


def missing(known: list[Line], task: str, kind: str, mark: str) -> int:
    """How many trials of this kind and setup mark are still to run; a broken one is run again.

    A trial without a finished line is a broken one: its runner was killed.
    """
    held = [
        trial
        for trial in known
        if (trial["task"], trial["kind"], trial["mark"]) == (task, kind, mark)
        and trial.get("outcome", BROKEN) != BROKEN
    ]
    return WANTED[kind] - len(held)


def rehearsals(known: list[Line]) -> list[Line]:
    """Those that share the limit of the rehearsal; broken and open ones are among them."""
    return [trial for trial in known if trial["kind"] == REHEARSAL and trial["task"] in REHEARSED]


def refusal(known: list[Line], task: str, kind: str, mark: str) -> str | None:
    """Why this trial may not start, or ``None``."""
    for trial in known:
        if trial["usd"] > TRIAL_USD:
            return (
                f"trial {trial['number']} cost more than {TRIAL_USD} USD,"
                " so the gateway does not hold its limit"
            )
    if charged(known) + TRIAL_USD > PILOT_USD:
        return f"{charged(known)} of {PILOT_USD} USD are charged, and a trial needs {TRIAL_USD}"
    rehearsed = charged(rehearsals(known))
    if kind == REHEARSAL and task in REHEARSED and rehearsed + TRIAL_USD > REHEARSALS_USD:
        return (
            f"{rehearsed} of {REHEARSALS_USD} USD are charged for rehearsals,"
            f" and a trial needs {TRIAL_USD}"
        )
    if kind == COUNTED and missing(known, task, REHEARSAL, mark) > 0:
        return f"task {task} has no rehearsal with this setup mark"
    if missing(known, task, kind, mark) <= 0:
        return f"task {task} has its {WANTED[kind]} {kind} trials with this setup mark"
    return None


def started(known: list[Line], task: str, kind: str, release: str, mark: str) -> Line:
    """The line that charges a new trial in full. Its finished line is this one `|` how it ended."""
    return {
        "number": len(known) + 1,
        "task": task,
        "kind": kind,
        "release": release,
        "model": MODEL,
        "mark": mark,
        "usd": TRIAL_USD,
    }


def next_line(ledger: bytes, line: Line) -> bytes:
    """The text of `line` if it may follow in this ledger; the rules hold here, whoever calls."""
    text = _written(line)
    trials(ledger + text, b"")
    if _has(line, STARTED_FIELDS):
        why = refusal(trials(ledger, b""), line["task"], line["kind"], line["mark"])
        if why:
            raise LedgerError(why)
    return text


def append(path: Path, line: Line) -> None:
    """Add one line and return only when it is on the disk."""
    with path.open("a+b") as file:
        file.seek(0)
        file.write(next_line(file.read(), line))
        file.flush()
        os.fsync(file.fileno())
    # The name of a new file is on the disk only when its folder is.
    folder = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)


def _metered(meter: bytes | None) -> list[Line] | None:
    """The lines of the gateway's meter, or ``None`` if one of them is in doubt."""
    *texts, rest = (b"?" if meter is None else meter).split(b"\n")
    lines = [_parsed(text) for text in texts]
    return None if rest or not all(_is_metered(line) for line in lines) else lines


def _is_metered(line: object) -> bool:
    match line:
        case {"kind": "asked", "reserve": usd}:
            return _amount(usd)
        case {"kind": "answered", "status": int() | None, "complete": bool(), "usd": usd}:
            return _amount(usd)
        case {"kind": "refused", "reason": "limit" | "other"}:
            return True
        case {"kind": "dropped", "betas": count}:
            return _whole(count)
    return False


def charge(meter: bytes | None) -> float:
    """What a trial cost, from its meter; ``None`` is a meter that is missing or cannot be opened."""
    lines = _metered(meter)
    if lines is None:
        return TRIAL_USD
    total = waiting = Decimal(0)
    for line in lines:
        match line:
            case {"kind": "asked", "reserve": usd}:
                total += waiting  # the request before it never got an answer
                waiting = Decimal(str(usd))
            case {"kind": "answered", "usd": usd}:
                total += Decimal(str(usd))
                waiting = Decimal(0)
    # A price is a whole number of billionths; what lies below is noise of the gateway's floats.
    return round(float(total + waiting), 9)


def _end_record(session: bytes) -> Line:
    """The last end record of the session's stream; empty if it was stopped before one."""
    end: Line = {}
    for text in session.split(b"\n"):
        match _parsed(text):
            case {"type": "result"} as line:
                end = line
    return end


def turns(session: bytes) -> int | None:
    found = _end_record(session).get("num_turns")
    return found if _whole(found) else None


def _judged(check: str | None) -> tuple[str, str | None]:
    match _parsed(check or ""):
        case {"done": True, "failed_step": None}:
            return DONE, None
        case {"done": False, "failed_step": str(step)} if step in STEP_NAMES:
            return NOT_DONE, step
    return BROKEN, None


def _last_was_answered(lines: list[Line]) -> bool:
    match lines:
        case [*_, {"kind": "answered", "status": 200, "complete": True}]:
            return True
    return False


def ended(session: bytes, exit_code: int | None, meter: bytes | None, check: str | None) -> Line:
    """How the trial ended: the first row of D-8's table that fits, so that nobody chooses.

    `exit_code` is the one of `timeout` around the command line, or ``None`` if a container could not
    start. `check` is the line the hidden check printed, or ``None`` if it had an error of its own.
    """
    end, lines = _end_record(session), _metered(meter)
    judged, step = _judged(check)
    refused = any(line.get("reason") == LIMIT for line in lines or [])
    if exit_code == 0 and end.get("is_error") is False:
        outcome, by = judged, BROKEN if judged == BROKEN else "agent"
    elif refused or end.get("subtype") == OWN_CAP:
        outcome, by = NOT_DONE, LIMIT
    elif exit_code == TIMED_OUT:
        outcome, by = NOT_DONE, "time"
    elif exit_code is None or judged == BROKEN or lines is None or not _last_was_answered(lines):
        outcome, by = BROKEN, BROKEN
    else:
        outcome, by = NOT_DONE, "agent"
    return {"outcome": outcome, "ended_by": by, "failed_step": step}


def source_candidates(session: bytes) -> list[str]:
    """The commands and file reads that may have opened the toolkit's source; a person confirms each."""
    asked: list[str] = []
    for text in session.split(b"\n"):
        match _parsed(text):
            case {"type": "assistant", "message": {"content": [*blocks]}}:
                for block in blocks:
                    match block:
                        case {
                            "type": "tool_use",
                            "name": "Bash",
                            "input": {"command": str(what)},
                        } | {"type": "tool_use", "name": "Read", "input": {"file_path": str(what)}}:
                            asked.append(what)
    return [what for what in asked if any(sign in what for sign in SOURCE_SIGNS)]


def setup_mark(folder: Path, image_id: str, task: str) -> str:
    """A hash over all that a trial of this task is made of: image, shared files, text and start."""
    files = list(folder.iterdir())
    for layer in STARTS[task]:
        files += (folder / "apps" / layer).rglob("*")
    names = [file.relative_to(folder) for file in files if file.is_file()]
    names = [name for name in names if PYTHON_CACHE not in name.parts]
    names.append(Path("tasks", f"{task}.md"))
    hashes = sorted(
        (name.as_posix(), hashlib.sha256((folder / name).read_bytes()).hexdigest())
        for name in names
    )
    return hashlib.sha256(json.dumps([image_id, hashes]).encode()).hexdigest()
