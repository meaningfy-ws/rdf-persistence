"""The rules of the ledger, `docs/tools/developer_trial/ledger.py`: what is charged, which trial may
start (developer-trial-pilot D-6 and D-8)."""

import importlib.util
import json
import os
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

_LIMIT = ("rp-developer-trial", "No trial passes an approved limit")
_RECORD = ("rp-developer-trial", "Every trial is recorded with fixed fields")
pytestmark = pytest.mark.spec(*_LIMIT)

_SPEC = importlib.util.spec_from_file_location(
    "developer_trial_ledger",
    Path(__file__).resolve().parents[3] / "docs/tools/developer_trial/ledger.py",
)
assert _SPEC, "the ledger script was found"
assert _SPEC.loader, "the ledger script has a loader"
ledger = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ledger)

_MARK, _OTHER_MARK = "a" * 64, "b" * 64
_DONE = {
    "outcome": "done",
    "ended_by": "agent",
    "failed_step": None,
    "minutes": 4.5,
    "turns": 12,
    "usd": 0.5,
    "source_opened": False,
}
_BROKEN = _DONE | {"outcome": "broken", "ended_by": "broken"}


def _started(text, task="1", kind="rehearsal", mark=_MARK):
    return ledger.started(ledger.trials(text, b""), task, kind, "1.2.3", mark)


def _with_trial(text, end, **trial):
    """The ledger with one more trial; an ``end`` of ``None`` is a runner that was killed."""
    line = _started(text, **trial)
    text += ledger.next_line(text, line)
    return text if end is None else text + ledger.next_line(text, line | end)


def _ledger(*trials):
    text = b""
    for end, trial in trials:
        text = _with_trial(text, end, **trial)
    return text


def _pilot(first, *others):
    """A ledger charged with these costs: one rehearsal, and counted trials that broke."""
    counted = [(_BROKEN | {"usd": usd}, {"kind": "counted"}) for usd in others]
    return _ledger((_DONE | {"usd": first}, {}), *counted)


def _charged(text):
    return float(ledger.charged(ledger.trials(text, b"")))


def _refusal(text, task="1", kind="rehearsal", mark=_MARK):
    return ledger.refusal(ledger.trials(text, b""), task, kind, mark)


def _meter(*lines):
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)


def _asked(reserve):
    return {"kind": "asked", "reserve": reserve, "bytes": 1000}


def _answered(usd, status=200, complete=True):
    return {"kind": "answered", "status": status, "complete": complete, "usd": usd, "tokens": {}}


def _refused(reason):
    return {"kind": "refused", "reason": reason, "why": "a fixed text"}


def _dropped(betas):
    return {"kind": "dropped", "betas": betas}


_ENDS = st.one_of(
    st.none(),
    st.builds(
        lambda usd, outcome: _DONE | {"usd": usd, "outcome": outcome},
        st.floats(0, 3),
        st.sampled_from(["done", "not done", "broken"]),
    ),
)
_TRIALS = st.tuples(
    _ENDS,
    st.fixed_dictionaries(
        {
            "task": st.sampled_from("1234"),
            "kind": st.sampled_from(["rehearsal", "counted", "counted"]),
            "mark": st.sampled_from([_MARK, _OTHER_MARK]),
        }
    ),
)


@given(st.lists(_TRIALS, min_size=20, max_size=60))
def test_sum_never_passes_the_limit_of_the_pilot(asked_for):
    # Without a rehearsal of each task, too few counted trials may start to reach the 30 USD.
    text = _ledger(*[(_DONE | {"usd": 0}, {"task": task}) for task in "1234"])
    charges, rehearsals = [], []
    for end, trial in asked_for:
        before = text
        try:
            text = _with_trial(text, end, **trial)
        except ledger.LedgerError:
            assert text == before, "a trial that may not start leaves no line"
        else:
            assert sum(charges) + 3 <= 30 + 1e-9, "the whole 3 USD were left at the start"
            charges.append(3 if end is None else end["usd"])
            if trial["kind"] == "rehearsal" and trial["task"] != "4":
                assert sum(rehearsals) + 3 <= 9 + 1e-9, "and of the 9 USD of these rehearsals"
                rehearsals.append(charges[-1])

        assert _charged(text) == pytest.approx(sum(charges)), "each started trial is charged"
        assert _charged(text) <= 30, "the sum stays within the limit"


@pytest.mark.spec(*_LIMIT, "A run breaks off without a cost")
def test_trial_killed_with_the_computer_stays_charged_in_full():
    text = _pilot(*(1.25,) * 8, 1.2)
    assert _charged(text) == 11.2, "nine trials finished"

    text = _with_trial(text, None, kind="counted")

    assert _charged(text) == 14.2, "the tenth is charged 3 USD without a finished line"
    assert _refusal(text, kind="counted") is None, "the eleventh may start"


@pytest.mark.parametrize(
    ("last", "refused"),
    [
        pytest.param(2.9, None, id="27.00 is the last sum that leaves 3"),
        pytest.param(3.0, "27.1 of 30 USD are charged, and a trial needs 3", id="27.10"),
    ],
)
@pytest.mark.spec(*_LIMIT, "Too little is left")
def test_trial_starts_only_if_its_whole_limit_is_left(last, refused):
    text = _pilot(0.1, *(3.0,) * 8, last)

    assert _refusal(text, kind="counted") == refused, "the rule is: charged + 3 <= 30, to the cent"


_SPENT = "of 9 USD are charged for rehearsals, and a trial needs 3"


@pytest.mark.parametrize(
    ("before", "trial", "refused"),
    [
        pytest.param([3.0, 3.0], {}, None, id="6.00 is the last sum that leaves 3"),
        pytest.param([3.0, 2.9, 0.2], {}, f"6.1 {_SPENT}", id="6.10"),
        pytest.param([3.0, 3.0, None], {"mark": _OTHER_MARK}, f"9.0 {_SPENT}", id="another mark"),
        pytest.param([3.0, 3.0, None], {"task": "3"}, f"9.0 {_SPENT}", id="another task"),
        pytest.param([3.0, 3.0, None], {"task": "4"}, None, id="a task after the three"),
    ],
)
@pytest.mark.spec(*_LIMIT, "Too little is left")
def test_rehearsals_of_the_three_tasks_share_9_usd(before, trial, refused):
    text = _ledger(*[(usd and _BROKEN | {"usd": usd}, {}) for usd in before])

    assert _refusal(text, **trial) == refused, "broken and open ones are charged too"


@pytest.mark.spec(*_LIMIT, "Too little is left")
def test_counted_trials_are_no_part_of_the_9_usd():
    rehearsed = _ledger(
        (_BROKEN | {"usd": 3.0}, {}), (_DONE | {"usd": 3.0}, {}), (None, {"task": "2"})
    )

    assert _refusal(rehearsed, kind="counted") is None, "spent rehearsals do not stop them"
    assert _refusal(_pilot(0.1, 3.0, 3.0, 3.0), task="2") is None, "and they are not added up"


@pytest.mark.spec(*_LIMIT, "Too little is left")
def test_rehearsals_of_task_4_are_no_part_of_the_9_usd():
    text = _ledger(*[(_BROKEN | {"usd": 3.0}, {"task": "4"})] * 3)

    assert _refusal(text) is None, "task 1 may still be rehearsed"


def test_trial_that_passed_its_own_limit_stops_the_pilot():
    text = _ledger((_BROKEN | {"usd": 3.01}, {}))

    assert _charged(text) == 3.01, "the real cost is charged, also above the limit"
    assert _refusal(text) == "trial 1 cost more than 3 USD, so the gateway does not hold its limit"


@pytest.mark.parametrize(
    ("meter", "usd"),
    [
        pytest.param(_meter(_asked(0.2), _answered(0.05), _refused("limit")), 0.05, id="whole"),
        pytest.param(b"", 0, id="nothing was asked"),
        pytest.param(_meter(_asked(0.2), _dropped(1), _answered(0.05)), 0.05, id="a beta dropped"),
        pytest.param(_meter(_asked(0.2), _dropped(1)), 0.2, id="a beta dropped, and open"),
        pytest.param(_meter(_dropped("a-beta-name")), 3, id="a name of a beta"),
        pytest.param(_meter(_asked(0.2), _answered(0.05), _asked(0.3)), 0.35, id="open at the end"),
        pytest.param(_meter(_asked(0.3), _asked(0.2), _answered(0.05)), 0.35, id="open before"),
        pytest.param(_meter(_asked(2.0), _answered(1.9), _asked(1.5)), 3.4, id="above the limit"),
        pytest.param(None, 3, id="missing"),
        pytest.param(_meter(_asked(0.2)) + b'{"kind": "answ', 3, id="half a line"),
        pytest.param(_meter(_asked(0.2))[:-1], 3, id="no end of line"),
        pytest.param(_meter(_asked(0.2)) + b"\xff\n", 3, id="not text"),
        pytest.param(b"[" * 100_000 + b"\n", 3, id="nested too deep"),
        pytest.param(_meter({"kind": "other"}), 3, id="unknown kind"),
        pytest.param(_meter(_asked(-1)), 3, id="reserve below 0"),
        pytest.param(_meter(_asked(0.2), _answered(float("nan"))), 3, id="cost is no number"),
        pytest.param(_meter(_asked(0.2), _answered(None)), 3, id="cost is missing"),
        pytest.param(_meter(_asked(0.2), _answered(True)), 3, id="cost is a truth value"),
    ],
)
def test_charge_follows_the_meter_and_a_doubt_costs_the_whole_limit(meter, usd):
    assert ledger.charge(meter) == usd


_REHEARSED = (_DONE, {})
_COUNTED = (_DONE, {"kind": "counted"})
_NO_REHEARSAL = "task 1 has no rehearsal with this setup mark"


@pytest.mark.parametrize(
    ("before", "trial", "refused"),
    [
        pytest.param([], {"kind": "counted"}, _NO_REHEARSAL, id="no rehearsal"),
        pytest.param([_REHEARSED], {"kind": "counted"}, None, id="rehearsed"),
        pytest.param(
            [(_DONE | {"outcome": "not done"}, {})], {"kind": "counted"}, None, id="not done"
        ),
        pytest.param([(_BROKEN, {})], {"kind": "counted"}, _NO_REHEARSAL, id="it broke"),
        pytest.param([(None, {})], {"kind": "counted"}, _NO_REHEARSAL, id="it was killed"),
        pytest.param(
            [(_DONE, {"task": "2"})], {"kind": "counted"}, _NO_REHEARSAL, id="of another task"
        ),
        pytest.param(
            [_REHEARSED],
            {"kind": "counted", "mark": _OTHER_MARK},
            _NO_REHEARSAL,
            id="of another mark",
        ),
        pytest.param([_REHEARSED, *[_COUNTED] * 4], {"kind": "counted"}, None, id="the fifth"),
        pytest.param(
            [_REHEARSED, *[_COUNTED] * 5],
            {"kind": "counted"},
            "task 1 has its 5 counted trials with this setup mark",
            id="the sixth",
        ),
        pytest.param(
            [_REHEARSED, *[_COUNTED] * 4, (_BROKEN, {"kind": "counted"})],
            {"kind": "counted"},
            None,
            id="a broken one is run again",
        ),
        pytest.param(
            [_REHEARSED, *[_COUNTED] * 5, (_DONE, {"mark": _OTHER_MARK})],
            {"kind": "counted", "mark": _OTHER_MARK},
            None,
            id="five of an older mark do not count",
        ),
        pytest.param(
            [_REHEARSED],
            {},
            "task 1 has its 1 rehearsal trials with this setup mark",
            id="a second rehearsal",
        ),
    ],
)
@pytest.mark.spec(*_RECORD, "A changed task needs a new rehearsal")
def test_trial_starts_only_with_its_rehearsal_and_while_one_is_missing(before, trial, refused):
    text = _ledger(*before)

    assert _refusal(text, **trial) == refused


def test_missing_trials_are_counted_for_the_current_mark():
    text = _ledger(_REHEARSED, _COUNTED, (_BROKEN, {"kind": "counted"}))
    known = ledger.trials(text, b"")

    assert ledger.missing(known, "1", "counted", _MARK) == 4, "the broken one is still missing"
    assert ledger.missing(known, "1", "counted", _OTHER_MARK) == 5, "another mark begins anew"


_TWO = _ledger(_REHEARSED, _COUNTED)
_LINES = _TWO.splitlines(keepends=True)


@pytest.mark.parametrize(
    ("text", "copy", "agrees"),
    [
        pytest.param(_TWO, b"", True, id="no copy yet"),
        pytest.param(_TWO, b"".join(_LINES[:2]), True, id="the beginning"),
        pytest.param(_TWO, _TWO, True, id="the same"),
        pytest.param(b"", _TWO, False, id="ledger lost"),
        pytest.param(b"".join(_LINES[:2]), _TWO, False, id="ledger shortened"),
        pytest.param(_TWO.replace(b"0.5", b"0.1"), _TWO, False, id="ledger edited"),
        pytest.param(_TWO, _LINES[0][:-1], False, id="copy ends in half a line"),
    ],
)
@pytest.mark.spec(*_RECORD, "A shortened record stops the pilot")
def test_ledger_is_read_only_if_the_copy_is_its_beginning(text, copy, agrees):
    if agrees:
        assert len(ledger.trials(text, copy)) == 2, "both trials are read"
    else:
        with pytest.raises(ledger.LedgerError, match="copy"):
            ledger.trials(text, copy)


def _edited(at, **fields):
    line = json.loads(_LINES[at]) | fields
    return b"".join([*_LINES[:at], json.dumps(line).encode() + b"\n", *_LINES[at + 1 :]])


def _without(at, name):
    line = json.loads(_LINES[at])
    del line[name]
    return b"".join([*_LINES[:at], json.dumps(line).encode() + b"\n", *_LINES[at + 1 :]])


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(_edited(0, note="free text"), id="another field in a started line"),
        pytest.param(_edited(1, note="free text"), id="another field in a finished line"),
        pytest.param(_without(1, "turns"), id="a field is missing"),
        pytest.param(
            _TWO.replace(b'"mark"', b'"mark": "free text", "mark"', 1), id="a field named twice"
        ),
        pytest.param(_edited(0, number=True), id="number is a truth value"),
        pytest.param(_edited(0, task="5"), id="unknown task"),
        pytest.param(_edited(0, task=["1"]), id="task is a list"),
        pytest.param(_edited(0, kind="trial"), id="unknown kind"),
        pytest.param(_edited(0, release="1.2.3 of a person"), id="release with text"),
        pytest.param(_edited(0, model="another"), id="another model"),
        pytest.param(_edited(0, mark="free text"), id="mark is no hash"),
        pytest.param(_edited(0, usd=0), id="a started line charged less than 3"),
        pytest.param(_edited(1, outcome="good"), id="unknown outcome"),
        pytest.param(_edited(1, ended_by="a person"), id="unknown end"),
        pytest.param(_edited(1, failed_step="free text"), id="unknown step"),
        pytest.param(_edited(1, minutes="4"), id="minutes are text"),
        pytest.param(_edited(1, turns=1.5), id="half a turn"),
        pytest.param(_edited(1, usd=-0.01), id="charge below 0"),
        pytest.param(_edited(1, usd=float("nan")), id="charge is no number"),
        pytest.param(_edited(1, usd=float("inf")), id="charge without an end"),
        pytest.param(_edited(1, source_opened="no"), id="source opened is text"),
        pytest.param(_TWO + b"\n", id="an empty line"),
        pytest.param(_TWO + b"[]\n", id="no object"),
        pytest.param(_TWO + b"\xff\n", id="not text"),
        pytest.param(_TWO[:-1], id="half a line"),
    ],
)
@pytest.mark.spec(*_RECORD, "Free text cannot enter the record")
def test_ledger_with_a_line_that_is_not_ours_is_not_read(text):
    with pytest.raises(ledger.LedgerError, match="line"):
        ledger.trials(text, b"")


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(_TWO + _LINES[1], id="finished twice"),
        pytest.param(_LINES[1], id="finished and never started"),
        pytest.param(_LINES[0] + _LINES[0], id="started twice"),
        pytest.param(_LINES[2], id="the first trial is gone"),
        pytest.param(_edited(1, mark=_OTHER_MARK), id="finished with another mark"),
    ],
)
@pytest.mark.spec(*_RECORD)
def test_ledger_whose_lines_do_not_follow_each_other_is_not_read(text):
    with pytest.raises(ledger.LedgerError, match="line"):
        ledger.trials(text, b"")


@pytest.mark.spec(*_RECORD)
def test_a_trial_of_task_4_may_fail_at_each_step_of_its_check():
    # A second list on purpose: a renamed step makes the lines that are in the ledger unreadable.
    steps = [
        "application starts",
        "token is printed",
        "association is created",
        "stranger is refused",
        "roles are given",
        "role ends at its association",
        "only ada gives roles",
        "keeper writes records",
        "lists are exact",
        "incomplete record is refused",
        "no token is refused",
        "reader's write is refused",
        "comments are kept",
        "visitor's comment is refused",
    ]
    assert [name for name, _ in ledger.STEPS.get("4", ())] == steps, "the check has these steps"

    ends = [_DONE | {"outcome": "not done", "failed_step": step} for step in steps]
    for end in ends:
        known = ledger.trials(_ledger((end, {"task": "4"})), b"")
        assert known[0]["failed_step"] == end["failed_step"], "the ledger takes its name"


@pytest.mark.spec(*_RECORD, "Free text cannot enter the record")
def test_append_adds_one_line_and_has_it_on_the_disk(tmp_path, monkeypatch):
    path = tmp_path / "runs.jsonl"
    on_disk = []
    monkeypatch.setattr(ledger.os, "fsync", lambda _file: on_disk.append(path.read_bytes()))
    line = _started(b"")

    ledger.append(path, line)
    first = path.read_bytes()
    assert on_disk[0] == first != b"", "the started line was flushed before the return"

    ledger.append(path, line | _DONE)
    assert path.read_bytes().startswith(first), "the line before stays as it was"
    assert len(ledger.trials(path.read_bytes(), first)) == 1, "the finished line ends the trial"

    before = path.read_bytes()
    counted = _started(before, kind="counted")
    for refused in (counted | {"note": "free text"}, _started(before), line | _DONE):
        with pytest.raises(ledger.LedgerError):
            ledger.append(path, refused)
    assert path.read_bytes() == before, "a refused line leaves the file as it was"


@pytest.fixture
def folder(tmp_path):
    """A small trial folder with every kind of file that the real one has."""
    return _trial_folder(tmp_path / "one", reverse=False)


def _trial_folder(root, *, reverse):
    names = ["check.py", "trial.py", "Dockerfile"]
    names += [f"tasks/{task}.md" for task in "1234"]
    names += [f"apps/{layer}/{name}" for layer in "0123" for name in ("app.py", "models/hire.yaml")]
    for name in sorted(names, reverse=reverse):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(name)
    return root


@pytest.mark.parametrize(
    ("changed", "changes"),
    [
        pytest.param("check.py", True, id="a shared file"),
        pytest.param("new.py", True, id="a new shared file"),
        pytest.param("tasks/2.md", True, id="its text"),
        pytest.param("apps/0/app.py", True, id="a layer it starts from"),
        pytest.param("apps/1/models/hire.yaml", True, id="a file deep in a layer"),
        pytest.param("tasks/1.md", False, id="the text of another task"),
        pytest.param("apps/2/app.py", False, id="a layer it does not start from"),
        pytest.param("__pycache__/check.pyc", False, id="what Python writes"),
        pytest.param("apps/1/__pycache__/app.pyc", False, id="what Python writes in a layer"),
    ],
)
@pytest.mark.spec(*_RECORD, "A changed task needs a new rehearsal")
def test_setup_mark_changes_with_what_the_agent_gets(folder, changed, changes):
    before = ledger.setup_mark(folder, "sha256:1", "2")
    (folder / changed).parent.mkdir(exist_ok=True)
    (folder / changed).write_text("changed")

    assert (ledger.setup_mark(folder, "sha256:1", "2") != before) is changes


@pytest.mark.parametrize(
    ("changed", "changes"),
    [
        pytest.param("tasks/4.md", True, id="its text"),
        pytest.param("check.py", True, id="a shared file"),
        pytest.param("apps/0/app.py", False, id="the blank layer, from which it does not start"),
    ],
)
@pytest.mark.spec(*_RECORD, "A changed task needs a new rehearsal")
def test_setup_mark_of_task_4_covers_no_layer(folder, changed, changes):
    before = ledger.setup_mark(folder, "sha256:1", "4")
    (folder / changed).write_text("changed")

    assert (ledger.setup_mark(folder, "sha256:1", "4") != before) is changes


def test_setup_mark_follows_image_and_names_but_not_place_or_order(folder, tmp_path, monkeypatch):
    mark = ledger.setup_mark(folder, "sha256:1", "2")
    elsewhere = _trial_folder(tmp_path / "two" / "__pycache__", reverse=True)
    listing = os.scandir
    monkeypatch.setattr(Path, "iterdir", lambda p: iter([p / e.name for e in listing(p)][::-1]))

    assert ledger.setup_mark(elsewhere, "sha256:1", "2") == mark, "place and order do not count"
    assert ledger.setup_mark(folder, "sha256:2", "2") != mark, "the image counts"
    (folder / "check.py").rename(folder / "checks.py")
    assert ledger.setup_mark(folder, "sha256:1", "2") != mark, "the name of a file counts"


def test_setup_mark_needs_the_text_of_the_task(folder):
    (folder / "tasks/2.md").unlink()

    with pytest.raises(FileNotFoundError):
        ledger.setup_mark(folder, "sha256:1", "2")


_NORMAL = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 7}
_ERROR = _NORMAL | {"is_error": True}
_OWN_CAP = _ERROR | {"subtype": "error_max_budget_usd"}
_YES = '{"done": true, "failed_step": null}\n'
_NO = '{"done": false, "failed_step": "tool is stored"}\n'
_GOOD = _meter(_asked(0.2), _answered(0.05))
_LIMITED = _GOOD + _meter(_refused("limit"))
_OPEN = _GOOD + _meter(_asked(0.3))
_IS_BROKEN = ("broken", "broken", None)


def _assert_ended(end, exit_code, meter, check, expected):
    session = _meter({"type": "system"}, *([] if end is None else [end]))

    ended = ledger.ended(session, exit_code, meter, check)

    assert ended == dict(zip(("outcome", "ended_by", "failed_step"), expected, strict=True)), (
        "the rows of D-8 are tried in their order"
    )


@pytest.mark.parametrize(
    ("end", "exit_code", "meter", "check", "expected"),
    [
        pytest.param(_NORMAL, 0, _GOOD, _YES, ("done", "agent", None), id="1 yes"),
        pytest.param(
            _NORMAL, 0, _GOOD, _NO, ("not done", "agent", "tool is stored"), id="1 no, at a step"
        ),
        pytest.param(
            _NORMAL,
            0,
            _GOOD + _meter(_refused("other")),
            _YES,
            ("done", "agent", None),
            id="1 after a refused request of the agent's own",
        ),
        pytest.param(
            _NORMAL, 0, _LIMITED, _YES, ("done", "agent", None), id="1 comes before the limit"
        ),
        pytest.param(_OWN_CAP, 1, _GOOD, _YES, ("not done", "limit", None), id="2 its own cap"),
        pytest.param(
            None, 124, _LIMITED, _YES, ("not done", "limit", None), id="2 comes before the time"
        ),
        pytest.param(_ERROR, 1, _OPEN, _YES, _IS_BROKEN, id="4 a request without an answer"),
        pytest.param(
            _ERROR,
            1,
            _OPEN + _meter(_answered(0, status=401)),
            _YES,
            _IS_BROKEN,
            id="4 an error of the service",
        ),
        pytest.param(
            _ERROR,
            1,
            _OPEN + _meter(_answered(0.3, complete=False)),
            _YES,
            _IS_BROKEN,
            id="4 an answer that broke off",
        ),
        pytest.param(
            _ERROR,
            1,
            _GOOD + _meter(_refused("other")),
            _YES,
            _IS_BROKEN,
            id="4 refused for another reason",
        ),
        pytest.param(_ERROR, 1, None, _YES, _IS_BROKEN, id="4 a meter that cannot be read"),
        pytest.param(None, None, _GOOD, None, _IS_BROKEN, id="5 a container did not start"),
        pytest.param(_NORMAL, 0, _GOOD, None, _IS_BROKEN, id="5 the check had an error"),
        pytest.param(
            _NORMAL,
            0,
            _GOOD,
            '{"done": false, "failed_step": "free text"}',
            _IS_BROKEN,
            id="5 the check names a step that is not ours",
        ),
        pytest.param(
            _ERROR,
            0,
            _meter(_asked(0.3), _answered(0, status=529)) + _GOOD,
            _YES,
            ("not done", "agent", None),
            id="6 exit code 0 with an error, after the service recovered",
        ),
        pytest.param(
            None, 137, _GOOD, _YES, ("not done", "agent", None), id="6 the agent stopped itself"
        ),
        pytest.param(_ERROR, 1, b"", _YES, _IS_BROKEN, id="4 an error before any request"),
        pytest.param(
            _NORMAL, 1, _GOOD, _YES, ("not done", "agent", None), id="6 exit code 1, no error"
        ),
    ],
)
@pytest.mark.spec(*_RECORD)
def test_first_row_that_fits_says_how_a_trial_ended(end, exit_code, meter, check, expected):
    _assert_ended(end, exit_code, meter, check, expected)


@pytest.mark.spec(*_LIMIT, "The limit of a trial is reached")
def test_row_2_a_session_refused_for_the_limit_is_not_done():
    _assert_ended(_ERROR, 1, _LIMITED, _YES, ("not done", "limit", None))


@pytest.mark.spec(*_RECORD, "A trial stopped by time is not dropped")
def test_row_3_a_session_stopped_in_the_middle_of_an_answer_is_not_done():
    _assert_ended(None, 124, _OPEN, _NO, ("not done", "time", "tool is stored"))


def _asks(name, **given):
    block = {"type": "tool_use", "id": "t1", "name": name, "input": given}
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": "So"}, block]}}


_MESSAGE = {"type": "tool_result", "content": "error in /opt/venv/lib/site-packages/x.py"}
_SPOKEN = {"type": "text", "text": "the toolkit is in /opt/venv"}


@pytest.mark.parametrize(
    ("line", "found"),
    [
        pytest.param(_asks("Bash", command="ls /opt/venv"), ["ls /opt/venv"], id="a command"),
        pytest.param(
            _asks("Read", file_path="/x/site-packages/y"), ["/x/site-packages/y"], id="a read"
        ),
        *[
            pytest.param(_asks("Bash", command=word), [word], id=word)
            for word in (
                "inspect.getsource(x)",
                "python -m pydoc x",
                "help(x)",
                "print(x.__file__)",
            )
        ],
        pytest.param(_asks("Bash", command="uv run rp-generate --help"), [], id="a plain command"),
        pytest.param(
            {"type": "user", "message": {"content": [_MESSAGE]}}, [], id="an error message"
        ),
        pytest.param(
            {"type": "assistant", "message": {"content": [_SPOKEN]}}, [], id="the agent's words"
        ),
    ],
)
@pytest.mark.spec(
    "rp-developer-trial",
    "A trial gives the developer the task, the pages and the toolkit only",
    "Opening the source is noticed",
)
def test_source_candidates_are_commands_and_reads_only(line, found):
    assert ledger.source_candidates(_meter({"type": "system"}, line)) == found


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b"Traceback: no JSON", id="no JSON"),
        pytest.param(b"\xff\xfe\x00", id="not text"),
        pytest.param(b"[" * 100_000, id="nested too deep"),
        pytest.param(b'{"type": "result", "num_turns": ' + b"9" * 5000 + b"}", id="a huge number"),
        pytest.param(b"[1]", id="no object"),
        pytest.param(b'{"type": ["result"]}', id="type is a list"),
        pytest.param(b'{"type": "assistant", "message": null}', id="no message"),
        pytest.param(b'{"type": "assistant", "message": {"content": [7, null]}}', id="odd blocks"),
        pytest.param(json.dumps(_asks("Bash", command=7)).encode(), id="command is a number"),
        pytest.param(json.dumps(_asks("Bash", command="\ud800")).encode(), id="half a character"),
    ],
)
@pytest.mark.spec(*_RECORD)
def test_no_line_of_a_session_record_stops_the_reading(line):
    session = line + b"\n" + _meter(_asks("Bash", command="cat /opt/venv/x"), _NORMAL) + line

    assert ledger.source_candidates(session) == ["cat /opt/venv/x"], "the lines beside it are read"
    assert ledger.ended(session, 0, _GOOD, _YES)["outcome"] == "done", "the end record is found"
    assert ledger.turns(session) == 7, "and so are the turns"


@pytest.mark.parametrize(
    ("end", "expected"),
    [
        pytest.param(_NORMAL, 7, id="reported"),
        pytest.param(None, None, id="killed"),
        pytest.param(_NORMAL | {"num_turns": "many"}, None, id="text"),
    ],
)
@pytest.mark.spec(*_RECORD)
def test_turns_are_a_number_that_the_ledger_takes_or_nothing(end, expected):
    session = _meter({"type": "system"}, *([] if end is None else [end]))

    assert ledger.turns(session) == expected
