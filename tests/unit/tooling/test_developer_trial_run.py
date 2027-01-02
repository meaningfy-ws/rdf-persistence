"""A round of trials, `docs/tools/developer_trial/trial.py run`, with its one Docker function replaced by
a fake and its folders by temporary ones (developer-trial-pilot D-6, D-7, INV-1 and INV-3)."""

import fcntl
import json
import subprocess
from types import SimpleNamespace

import pytest

from tests.unit.tooling.test_developer_trial_prove import (
    _ANSWERED,
    _ASKED,
    _COSTLY,
    _IMAGE_ID,
    _RELEASE,
    FakeDocker,
    _verdict,
    trial,
)

_LIMIT = ("rp-developer-trial", "No trial passes an approved limit")
_RECORD = ("rp-developer-trial", "Every trial is recorded with fixed fields")
pytestmark = pytest.mark.spec(*_LIMIT, "Nothing starts without approval")
_broken_off = pytest.mark.spec(*_LIMIT, "A run breaks off without a cost")

_TOKEN = "sk-ant-oat01-made-up-of-this-test"
_RUN_LABEL = "--label=rp-developer-trial-run"
_APPROVAL = {
    "date": "2027-01-02",
    "model": "claude-sonnet-5-6",
    "trial_usd": 3,
    "pilot_usd": 30,
    "release": _RELEASE,
    "account": "subscription login",
}
_GOOD = (_ANSWERED, None)
_ALL_DONE = {f"start_{task}": _verdict(None) for task in "1234"}
_named_only = pytest.mark.spec(*_LIMIT, "Only the named tasks are paid for")


def _refused_with(status):
    """A session whose first request the service refused."""
    answered = {"kind": "answered", "status": status, "complete": False, "usd": 0}
    return [_ASKED, answered], subprocess.CalledProcessError(1, "docker")


class Watching(FakeDocker):
    """Notes at each container what ledger and copy held, and whether the lock was free."""

    record = b'{"type": "result", "is_error": false, "num_turns": 7}\n'

    def __init__(self, place, sessions=(_GOOD,) * 3, **given):
        super().__init__(then=(), **(_ALL_DONE | given))
        self.sessions = list(sessions)
        self.place = place
        self.seen: list[tuple[list[dict], list[dict]]] = []
        self.lock_was_free = False

    def _run(self, args, **options):
        self.seen.append((self.place.ledger(), self.place.copy()))
        with (self.place.pilot / "lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.lock_was_free = True
            except BlockingIOError:
                pass
        return super()._run(args, **options)


class Place:
    """The pilot's folder, the evidence and the token file of one test."""

    def __init__(self, folder):
        self.pilot, self.evidence = folder / "pilot", folder / "evidence"
        self.evidence.mkdir()
        self.token = folder / "token"
        self.token.write_text(_TOKEN + "\n")
        self.token.chmod(0o600)
        self.approve(_APPROVAL)

    def approve(self, record):
        (self.evidence / "approval.json").write_text(json.dumps(record))

    @staticmethod
    def _lines(path):
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def ledger(self):
        return self._lines(self.pilot / "runs.jsonl")

    def copy(self):
        return self._lines(self.evidence / "runs.jsonl")

    def charge(self, *costs):
        """Enter finished trials of an older mark, so that none counts: a rehearsal, then counted ones.

        The counted ones are broken, or their number would end at 5.
        """
        self.pilot.mkdir(exist_ok=True)
        rules, path = trial.ledger, self.pilot / "runs.jsonl"
        for at, usd in enumerate(costs):
            kind, outcome = ("counted", "broken") if at else ("rehearsal", "done")
            known = rules.trials(path.read_bytes() if path.exists() else b"", b"")
            line = rules.started(known, "1", kind, _RELEASE, "a" * 64)
            end = {"outcome": outcome, "ended_by": "agent", "failed_step": None, "minutes": 1}
            rules.append(path, line)
            rules.append(path, line | end | {"turns": 1, "usd": usd, "source_opened": False})
        (self.evidence / "runs.jsonl").write_bytes(path.read_bytes())


@pytest.fixture
def place(monkeypatch, tmp_path):
    found = Place(tmp_path)
    monkeypatch.setattr(trial, "PILOT", found.pilot)
    monkeypatch.setattr(trial, "EVIDENCE", found.evidence)
    return found


@pytest.fixture
def run(monkeypatch, place):
    """Run one round on a fake; returns the message it stopped with."""

    def round_of(docker, *options, tasks=("--tasks", "1,2,3"), token=None):
        monkeypatch.setattr(trial, "docker", docker)
        try:
            trial.main(["run", "--token-file", str(token or place.token), *tasks, *options])
        except SystemExit as stop:
            return stop.code
        return None

    return round_of


def _finished(place):
    return [line for line in place.ledger() if "outcome" in line]


def _no_record(place):
    (place.evidence / "approval.json").unlink()


def _no_token(place):
    place.token.unlink()


def _token_in_repository(place):
    (place.token.parent / ".git").mkdir()


def _token_linked_into_repository(place):
    inside = place.token.parent / "checkout"
    (inside / ".git").mkdir(parents=True)
    place.token.rename(inside / "token")
    place.token.symlink_to(inside / "token")


def _another_ledger(place):
    place.charge(0.5)
    (place.pilot / "runs.jsonl").unlink()


def _records_of_a_lost_ledger(place):
    (place.pilot / "trials" / "1").mkdir(parents=True)
    (place.pilot / "trials" / "1" / "meter.jsonl").touch()


@pytest.fixture
def assert_refused(run, place):
    def refused(prepare, says):
        prepare(place)
        before = place.ledger(), place.copy()
        docker = Watching(place)

        stopped = run(docker, "--rehearsal")

        assert says in str(stopped), "the message says what is wrong"
        assert "\n" not in str(stopped), "it is one plain line"
        assert _TOKEN not in str(stopped), "it does not hold the token"
        assert not docker.runs, "no container started"
        assert (place.ledger(), place.copy()) == before, "nothing is charged"

    return refused


@pytest.mark.parametrize(
    ("prepare", "says"),
    [
        pytest.param(_no_record, "approval.json is missing", id="no approval record"),
        *(
            pytest.param(
                lambda place, other=other: place.approve(_APPROVAL | other),
                "does not say what is approved",
                id=f"another {next(iter(other))}",
            )
            for other in (
                {"trial_usd": 4},
                {"pilot_usd": 40},
                {"model": "claude-opus-5-6"},
                {"release": "latest"},
                {"account": "an API key"},
            )
        ),
        pytest.param(_no_token, "no token file", id="no token file"),
        *(
            pytest.param(
                lambda place, mode=mode: place.token.chmod(mode),
                "others can open the token file",
                id=f"a token file of mode {mode:o}",
            )
            for mode in (0o640, 0o604, 0o620)
        ),
        pytest.param(_token_in_repository, "inside a repository", id="a token in a repository"),
        pytest.param(
            _token_linked_into_repository, "inside a repository", id="a link into a repository"
        ),
        pytest.param(
            lambda place: place.approve(_APPROVAL | {"release": "9.9.9"}),
            "`trial.py prepare 9.9.9` builds it",
            id="no image of the approved release",
        ),
        pytest.param(_records_of_a_lost_ledger, "already has records", id="a lost ledger"),
    ],
)
def test_a_refused_round_starts_and_charges_nothing(assert_refused, prepare, says):
    assert_refused(prepare, says)


@pytest.mark.spec(*_LIMIT, "Too little is left")
def test_a_round_is_refused_at_27_10_charged(assert_refused):
    assert_refused(
        lambda place: place.charge(*[3] * 9, 0.1),
        "27.1 of 30 USD are charged, and a trial needs 3; 3 rehearsal trials are missing",
    )


@pytest.mark.spec(*_RECORD, "A shortened record stops the pilot")
def test_a_round_is_refused_if_the_copy_disagrees(assert_refused):
    assert_refused(_another_ledger, "tell the owner, and edit neither")


@pytest.mark.parametrize("typed", [_TOKEN, _TOKEN * 20], ids=["short", "too long for a file name"])
def test_a_token_typed_in_the_place_of_its_path_is_not_repeated(run, place, typed, capsys):
    assert _TOKEN not in str(run(Watching(place), token=typed)), "the message does not show it"
    assert _TOKEN not in "".join(capsys.readouterr()), "neither does the output"


@pytest.mark.spec(*_RECORD, "A changed task needs a new rehearsal")
def test_a_counted_round_needs_a_rehearsal_first(run, place):
    docker = Watching(place)

    stopped = run(docker)

    assert str(stopped).endswith("15 counted trials are missing; run a round with --rehearsal"), (
        "the message says what to do"
    )
    assert not docker.runs, "no container started"


def test_a_round_runs_each_task_once_and_only_fills_what_is_missing(
    run, place, monkeypatch, capsys
):
    ticks = iter(range(0, 10_000, 90))
    monkeypatch.setattr(trial, "time", SimpleNamespace(monotonic=lambda: next(ticks)))
    docker = Watching(place)

    assert run(docker, "--rehearsal") is None, "three good trials are a good round"
    trials = _finished(place)
    assert [(line["task"], line["kind"], line["outcome"]) for line in trials] == [
        (task, "rehearsal", "done") for task in "123"
    ], "each task has its rehearsal"
    assert {name: trials[0][name] for name in ("minutes", "turns", "usd", "source_opened")} == {
        "minutes": 1.5,
        "turns": 7,
        "usd": 0.1,
        "source_opened": False,
    }, "the line tells how the session went"
    assert place.copy() == place.ledger(), "the repository has the whole ledger"
    assert "0.3 of 30 USD are charged" in capsys.readouterr().out, "the sum is printed"

    again = Watching(place)
    assert run(again, "--rehearsal") is None, "a full round is not an error"
    assert not again.runs, "nothing is run twice"

    assert run(Watching(place)) is None, "the counted round follows its rehearsal"
    assert [line["kind"] for line in _finished(place)[3:]] == ["counted"] * 3, "one of each task"


@_named_only
def test_a_round_pays_for_the_named_tasks_only(run, place):
    named = ("--tasks", "3,1")

    assert run(Watching(place), "--rehearsal", tasks=named) is None, "two good trials"
    assert [line["task"] for line in place.ledger()] == ["1", "1", "3", "3"], (
        "each has its two lines, in the order of the tasks, and no other task has one"
    )

    again = Watching(place)
    assert run(again, "--rehearsal", tasks=named) is None, "nothing is missing of these two"
    assert not again.runs, "the tasks 2 and 4 still miss a trial, and do not get it"


@_named_only
@pytest.mark.parametrize(
    "tasks",
    [
        pytest.param((), id="no list"),
        pytest.param(("--tasks",), id="no value"),
        pytest.param(("--tasks", ""), id="an empty list"),
        pytest.param(("--tasks", "1,,3"), id="an empty name"),
        pytest.param(("--tasks", "1,5"), id="an unknown name"),
        pytest.param(("--tasks", "1,1"), id="a repeated name"),
    ],
)
def test_a_round_without_the_names_of_its_tasks_starts_nothing(run, place, tasks):
    docker = Watching(place)

    assert run(docker, "--rehearsal", tasks=tasks) == trial.USAGE, "the usage line is printed"
    assert not docker.calls, "Docker is not even asked"
    assert not place.pilot.exists(), "nothing is charged"


@_named_only
def test_only_the_named_tasks_are_counted_as_missing(run, place):
    stopped = run(Watching(place), tasks=("--tasks", "1,3"))

    assert "; 10 counted trials are missing" in str(stopped), "five of each of the two"


@pytest.mark.spec(
    "rp-developer-trial",
    "A trial gives the developer the task, the pages and the toolkit only",
    "The larger task starts from nothing",
)
def test_session_and_check_get_the_start_of_their_task(run, place, monkeypatch, tmp_path):
    texts = tmp_path / "trial" / "tasks"
    texts.mkdir(parents=True)
    for task in "1234":
        (texts / f"{task}.md").write_text("a text")
    monkeypatch.setattr(trial, "DOCKERFILE", texts.with_name("Dockerfile"))
    docker = Watching(place, (_GOOD,) * 4)

    assert run(docker, "--rehearsal", tasks=("--tasks", "1,2,3,4")) is None, "a good round"
    starts = {"1": ["0"], "2": ["0", "1"], "3": ["0", "1", "2"], "4": []}
    assert docker.given == [
        given for task, start in starts.items() for given in (("claude", start), (task, start))
    ], "task 4 starts in an empty volume, and the others from the layers before their own"


def test_the_line_is_on_disk_before_the_first_container_and_the_lock_is_held(run, place):
    docker = Watching(place)
    run(docker, "--rehearsal")
    ledger, copy = docker.seen[0]

    assert [(line["number"], line["usd"]) for line in ledger] == [(1, 3)], "it is charged in full"
    assert copy == ledger, "the copy has the line too"
    assert not docker.lock_was_free, "no second trial could start at any container"


def test_the_session_is_handed_the_token_and_the_gateway_the_real_service(run, place):
    docker = Watching(place)
    run(docker, "--rehearsal")
    gateway = docker.the_run("/gateway.py")

    assert gateway[-1] == "https://api.anthropic.com", "the gateway calls the real service"
    assert docker.handed == [f"{_TOKEN}\n".encode()] * 3, "each session reads the owner's file"
    told = str(docker.calls)
    assert str(place.token) not in told, "no container has the file"
    assert _TOKEN not in told, "no argument holds what is in it"
    assert all(_IMAGE_ID in args for args in docker.runs), "what runs is what the mark was made of"
    files = [path for path in place.pilot.rglob("*") if path.is_file()]
    assert not any(_TOKEN.encode() in path.read_bytes() for path in files), "no file holds it"


@pytest.mark.parametrize("where", ["record", "errors", "work"])
def test_what_shows_a_login_is_not_kept_and_stops_the_round(run, place, where):
    docker = Watching(place)
    setattr(docker, where, getattr(docker, where) + b"=" * 100_000 + _TOKEN.encode() + b"\n")

    stopped = str(run(docker, "--rehearsal"))

    assert "the owner revokes the token" in stopped, "the message says what to do"
    assert _TOKEN not in stopped, "and does not show it"
    (line,) = _finished(place)
    assert (line["outcome"], line["ended_by"], line["usd"]) == ("broken", "broken", 0.1), (
        "the trial does not count, and is charged by its meter"
    )
    kept = [path.name for path in (place.pilot / "trials" / "1").iterdir()]
    assert kept == ["meter.jsonl"], "neither record nor work is left"
    assert place.copy() == place.ledger(), "the repository has both lines"


def test_a_login_that_an_interrupted_run_left_stops_the_next_one(run, place):
    interrupted = Watching(place, [(_ANSWERED, KeyboardInterrupt())])
    interrupted.record = _TOKEN.encode()
    with pytest.raises(KeyboardInterrupt):
        run(interrupted, "--rehearsal")
    before = place.ledger()
    docker = Watching(place)

    stopped = str(run(docker, "--rehearsal"))

    assert "the owner revokes the token" in stopped, "the message says what to do"
    assert _TOKEN not in stopped, "and does not show it"
    kept = [path.name for path in (place.pilot / "trials" / "1").iterdir()]
    assert kept == ["meter.jsonl"], "neither record nor work is left"
    assert not docker.runs, "no container started"
    assert place.ledger() == before, "nothing more is charged"


def test_a_file_without_a_token_breaks_the_trial_at_no_cost(run, place):
    docker = Watching(place, [([], subprocess.CalledProcessError(78, "docker"))])

    stopped = str(run(docker, "--rehearsal"))

    assert "the token file does not hold one token" in stopped, "the message says what is wrong"
    (line,) = _finished(place)
    assert (line["outcome"], line["usd"]) == ("broken", 0), "no request was made"


@pytest.mark.spec(
    "rp-developer-trial",
    "A trial gives the developer the task, the pages and the toolkit only",
    "Opening the source is noticed",
)
def test_a_session_that_opened_the_source_is_marked(run, place):
    docker = Watching(place)
    read = {"type": "tool_use", "name": "Bash", "input": {"command": "ls /opt/venv"}}
    asked = {"type": "assistant", "message": {"content": [read]}}
    docker.record = json.dumps(asked).encode() + b"\n" + docker.record
    run(docker, "--rehearsal")

    assert _finished(place)[0]["source_opened"] is True, "a person reads this session"


def test_the_evidence_is_kept_before_the_volume_goes(run, place):
    run(Watching(place), "--rehearsal")
    records = place.pilot / "trials" / "3"

    assert sorted(path.name for path in records.iterdir()) == [
        "errors.txt",
        "meter.jsonl",
        "session.jsonl",
        "work.tar",
    ], "each trial has a folder of its own"
    assert (records / "work.tar").read_bytes() == b"the work volume", "the volume is copied"


@_broken_off
def test_a_second_run_touches_nothing(run, place):
    place.pilot.mkdir()
    docker = Watching(place)
    docker("volume", "create", _RUN_LABEL, "of-the-first-run")
    with (place.pilot / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        stopped = run(docker, "--rehearsal")

    assert "another run" in str(stopped), "the message says why"
    assert docker.left() == ["of-the-first-run"], "what the first run uses stays"
    assert not docker.runs, "no container started"
    assert not place.ledger(), "nothing is charged"


@_broken_off
def test_a_run_that_starts_during_another_is_refused(run, place, monkeypatch):
    docker, others = Watching(place), []
    answer = docker._run

    def overlapped(args, **options):
        if not others:
            others.append("has started")
            others.append(run(docker, "--rehearsal"))
        return answer(args, **options)

    monkeypatch.setattr(docker, "_run", overlapped)

    assert run(docker, "--rehearsal") is None, "the first run is not disturbed"
    assert "another run" in str(others[1]), "the second one stops"
    assert len(_finished(place)) == 3, "only the first one had trials"


@_broken_off
def test_what_a_killed_run_left_is_removed_and_nothing_else(run, place):
    docker = Watching(place)
    for label, whose in ((_RUN_LABEL, "killed"), ("--label=rp-developer-trial", "proof")):
        docker("network", "create", label, f"{whose}-network")
        docker("volume", "create", label, f"{whose}-volume")
        docker.containers[f"{whose}-container"] = (f"--mount=source={whose}-volume",)
        docker.labels[f"{whose}-container"] = label
    makes = len(docker.calls)
    run(docker, "--rehearsal")

    assert sorted(docker.left()) == ["proof-container", "proof-network", "proof-volume"], (
        "only what carries the label of `run` is gone"
    )
    made = [args for args in docker.calls[makes:] if args[0] == "run" or "create" in args]
    assert all(_RUN_LABEL in args for args in made), "all that `run` makes can be found again"


@pytest.mark.parametrize(
    ("given", "usd"),
    [
        pytest.param({"sessions": [_refused_with(401)]}, 0, id="the login is refused"),
        pytest.param({"sessions": [_refused_with(429)]}, 0, id="the allowance is used up"),
        pytest.param({"gateway_starts": False}, 0.1, id="the gateway does not start"),
        pytest.param(
            {"sessions": [(_ANSWERED, subprocess.CalledProcessError(125, "docker"))]},
            0.1,
            id="the agent does not start",
        ),
        pytest.param({"start_1": 2}, 0.1, id="the check has an error of its own"),
    ],
)
def test_a_round_stops_after_a_broken_trial(run, place, given, usd):
    docker = Watching(place, **given)

    stopped = run(docker, "--rehearsal")

    assert "the round stops" in str(stopped), "the message says so"
    (line,) = _finished(place)
    assert (line["outcome"], line["usd"]) == ("broken", usd), "it is charged what the meter says"
    assert len(place.ledger()) == 2, "no other trial started"
    assert place.copy() == place.ledger(), "the repository has both lines"
    assert not docker.left(), "nothing is left"


@_broken_off
@pytest.mark.parametrize(
    ("stays", "given", "usd"),
    [
        pytest.param(
            "claude",
            {"sessions": [(_ANSWERED, subprocess.TimeoutExpired("docker", 1))]},
            3,
            id="the agent",
        ),
        pytest.param("/gateway.py", {}, 3, id="the gateway"),
        pytest.param("/check.py", {"start_1": 2}, 0.1, id="the check, which spends nothing"),
    ],
)
def test_what_may_still_spend_is_charged_in_full(run, place, monkeypatch, stays, given, usd):
    docker = Watching(place, **given)
    remove = docker._remove

    def deaf(kind, names):
        for name in names:
            docker._require(stays not in docker.containers.get(name, ()), 1, (kind, "rm", name))
        remove(kind, names)

    monkeypatch.setattr(docker, "_remove", deaf)

    assert "returned non-zero" in str(run(docker, "--rehearsal")), "the round stops and says why"
    assert [line["usd"] for line in _finished(place)] == [usd], "the meter counts if all is gone"
    assert place.copy() == place.ledger(), "the repository has the line"


@_broken_off
def test_a_lost_meter_is_charged_in_full(run, place, monkeypatch):
    docker = Watching(place)
    answer = docker._run

    def losing(args, **options):
        if "claude" in args:
            (place.pilot / "trials" / "1" / "meter.jsonl").unlink()
        return answer(args, **options)

    monkeypatch.setattr(docker, "_run", losing)
    run(docker, "--rehearsal")

    assert _finished(place)[0]["usd"] == 3, "what is not known is not nothing"


@pytest.mark.spec(
    "rp-developer-trial", "A trial gives the developer the task, the pages and the toolkit only"
)
def test_each_session_is_given_the_text_of_its_task(run, place):
    docker = Watching(place)
    run(docker, "--rehearsal")
    given = [args[args.index("-p") + 1] for args in docker.runs if "claude" in args]

    tasks = trial.DOCKERFILE.with_name("tasks")
    assert given == [(tasks / f"{task}.md").read_text() for task in "123"], "word for word"


@pytest.mark.spec(*_LIMIT, "The limit of a trial is reached")
def test_a_round_goes_on_after_a_trial_that_reached_its_limit(run, place):
    _assert_goes_on(run, place, _COSTLY, "limit")


@pytest.mark.spec(*_RECORD, "A trial stopped by time is not dropped")
def test_a_round_goes_on_after_a_trial_stopped_by_time(run, place):
    _assert_goes_on(run, place, (_ANSWERED, subprocess.TimeoutExpired("docker", 1)), "time")


def _assert_goes_on(run, place, session, ended_by):
    assert run(Watching(place, [session, _GOOD, _GOOD]), "--rehearsal") is None, "not an error"
    first, *_ = trials = _finished(place)

    assert (first["outcome"], first["ended_by"]) == ("not done", ended_by), "it is not broken"
    assert len(trials) == 3, "the other tasks had their trials"


def test_a_round_ends_when_the_money_does(run, place):
    place.charge(*[3] * 8, 2.95)

    stopped = run(Watching(place), "--rehearsal")

    assert "2 rehearsal trials are missing" in str(stopped), "the message says how many"
    assert _finished(place)[-1]["task"] == "1", "the trial that still fitted was run"
    assert len(place.ledger()) == 20, "the next one is not charged"


@_broken_off
def test_an_interrupted_trial_stays_charged_in_full(run, place):
    docker = Watching(place, [(_ANSWERED, KeyboardInterrupt())])
    with pytest.raises(KeyboardInterrupt):
        run(docker, "--rehearsal")

    assert [line["usd"] for line in place.ledger()] == [3], "the trial is open and costs its limit"
    assert not docker.left(), "nothing is left"
    assert run(Watching(place), "--rehearsal") is None, "the next run may start"
    assert [line["task"] for line in _finished(place)] == ["1", "2", "3"], "task 1 is run again"


def test_lost_evidence_stops_the_round_and_changes_no_verdict(run, place, monkeypatch):
    docker = Watching(place)
    answer = docker._run

    def full_disk(args, **options):
        if "tar" in args:
            raise OSError("No space left on device")
        return answer(args, **options)

    monkeypatch.setattr(docker, "_run", full_disk)

    assert "No space left on device" in str(run(docker, "--rehearsal")), "the message says why"
    assert [line["outcome"] for line in _finished(place)] == ["done"], "the check has spoken"
