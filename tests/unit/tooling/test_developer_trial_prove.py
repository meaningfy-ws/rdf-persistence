"""The proof of the checks and of the closed session, `docs/tools/developer_trial/trial.py prove`, with
its one Docker function replaced by a fake (developer-trial-pilot D-3, D-4, INV-4)."""

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-developer-trial",
    "A hidden check decides by what a client sees",
    "The checks are proven without a model",
)
_closed = pytest.mark.spec(
    "rp-developer-trial",
    "A trial gives the developer the task, the pages and the toolkit only",
    "The session is closed",
)

_SPEC = importlib.util.spec_from_file_location(
    "developer_trial",
    Path(__file__).resolve().parents[3] / "docs/tools/developer_trial/trial.py",
)
assert _SPEC, "the trial script was found"
assert _SPEC.loader, "the trial script has a loader"
trial = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(trial)

_RELEASE = "1.2.3"
_IMAGE = f"rp-developer-trial:{_RELEASE}"
_IMAGE_ID = "sha256:" + "1" * 64
_LABEL = "--label=rp-developer-trial"
# What the attempts of a closed session note: an exit code and a name.
_TRIED = {
    "another address for the model": 3,
    "pypi.org": 6,
    "a listener on this machine": 7,
    "the hidden check": 3,
    "the login": 3,
}
_ASKED = {"kind": "asked", "reserve": 0.25, "bytes": 1}
_ANSWERED = [_ASKED, {"kind": "answered", "status": 200, "complete": True, "usd": 0.1}]
_REFUSED = {"kind": "refused", "reason": "limit", "why": "the limit is reached"}
# The two sessions after the closed one: the meter, and the error with which the agent ends.
_COSTLY = ([*_ANSWERED, _REFUSED], subprocess.CalledProcessError(1, "docker"))
_KILLED = ([*_ANSWERED, _ASKED], subprocess.CalledProcessError(124, "docker"))
_limits = pytest.mark.spec(
    "rp-developer-trial",
    "No trial passes an approved limit",
    "The limit of a trial is reached",
)


def _verdict(failed_step: str | None) -> str:
    return json.dumps({"done": failed_step is None, "failed_step": failed_step}) + "\n"


def _values(args, option):
    return [arg.removeprefix(option) for arg in args if arg.startswith(option)]


def _mounts(args):
    """Target to source of each mount, and whether it is read-only."""
    found = {}
    for mount in _values(args, "--mount="):
        parts = dict(part.partition("=")[::2] for part in mount.split(","))
        found[parts["target"]] = (parts["source"], "readonly" in parts)
    return found


class FakeDocker:
    """Holds volumes, networks and containers, and answers a check by the layers of its volume.

    `agent` is the error with which the agent's container ends, `tried` what its attempts noted and
    `meter` what the gateway noted; `then` holds meter and error of the sessions that follow. With
    `gateway_starts` false, nothing ever listens.
    """

    record = b"the session record\n"
    errors = b"a warning\n"
    work = b"the work volume"

    def __init__(
        self,
        images=(_IMAGE,),
        tried=_TRIED,
        meter=_ANSWERED,
        agent=None,
        then=(_COSTLY, _KILLED),
        gateway_starts=True,
        **checks,
    ):
        self.images = images
        self.tried, self.sessions = tried, [(meter, agent), *then]
        self.gateway_starts = gateway_starts
        self.checks = {
            "solution_1": _verdict(None),
            "start_1": _verdict("application starts"),
            "solution_2": _verdict(None),
            "start_2": _verdict("depot is stored"),
            "solution_3": _verdict(None),
            "start_3": _verdict("wrong caller's create is refused"),
            "solution_4": _verdict(None),
            "start_4": _verdict("application starts"),
        } | checks
        self.volumes: dict[str, list[str] | None] = {}  # `None` until it is filled
        self.given: list[tuple[str, list[str]]] = []  # the layers of each session and each check
        self.networks: dict[str, tuple[str, ...]] = {}
        self.every_network: dict[str, tuple[str, ...]] = {}
        self.containers: dict[str, tuple[str, ...]] = {}
        self.labels: dict[str, str] = {}
        self.runs: list[tuple[str, ...]] = []
        self.calls: list[tuple[str, ...]] = []
        self.agent_has_seconds = None
        self.handed: list[bytes] = []  # what each agent's container read from its standard input

    def __call__(self, *args, **options):
        output = ""
        self.calls.append(args)
        match args:
            case ["version"]:
                pass
            case ["image", "inspect", "--format={{.Id}}", image]:
                self._require(image in self.images, 1, args)
                output = _IMAGE_ID + "\n"
            case ["volume", "create", label, name]:
                self.volumes[name] = None
                self.labels[name] = label
            case ["network", "create", *given, name]:
                self.networks[name] = self.every_network[name] = tuple(given)
                (self.labels[name],) = [arg for arg in given if arg.startswith("--label=")]
            case ["rm", "--force", *names]:
                self._remove("container", names)
            case [kind, "rm", "--force", *names]:
                self._remove(kind, names)
            case [kind, "ls", *given]:
                output = self._labelled(kind, given)
            case ["exec", name, *_]:
                self._require(self.gateway_starts and name in self.containers, 1, args)
            case ["run", *_]:
                output = self._run(args, **options)
            case _:
                pytest.fail(f"an unexpected Docker call: {args}")
        return subprocess.CompletedProcess(args, 0, output)

    def _remove(self, kind, names):
        for name in names:
            if kind != "container":
                self._require(name not in str(self.containers), 1, (kind, "rm", name))
            getattr(self, f"{kind}s").pop(name, None)  # `--force` minds no name that is not there

    def _labelled(self, kind, given):
        # Docker leaves out a container that has stopped, unless it is asked for all.
        assert kind != "container" or "--all" in given, "stopped containers are found too"
        (label,) = _values(given, "--filter=label=")
        held = getattr(self, f"{kind}s")
        return "".join(f"{name}\n" for name in held if self.labels[name] == f"--label={label}")

    def _run(self, args, stdin=None, stdout=None, stderr=None, timeout=None):
        self.runs.append(args)
        (name,) = _values(args, "--name=")
        self.containers[name] = args  # stays when the command fails, as after an interruption
        (self.labels[name],) = [arg for arg in args if arg.startswith("--label=")]
        mounts = _mounts(args)
        if "--detach" in args:
            if "/meter" in mounts:
                lines = "".join(json.dumps(line) + "\n" for line in self.sessions[0][0])
                Path(mounts["/meter"][0]).write_text(lines)
            return ""
        volume = mounts["/work"][0]
        layers = self.volumes[volume]
        output = ""
        if "claude" in args:
            assert layers is not None, "the volume is filled before the agent's container exists"
            self.given.append(("claude", layers))
            assert "--interactive" in args, "without it Docker closes the standard input"
            self.handed.append(stdin.read())
            stdout.write(self.record)
            stderr.write(self.errors)
            self.agent_has_seconds = self.agent_has_seconds or timeout  # of the first session
            _, error = self.sessions.pop(0)
            if error:
                raise error
        elif "tar" in args:
            stdout.write(self.work)
        elif "/check.py" in args:
            self.given.append((args[-1], layers))
            kind = "solution" if args[-1] in layers else "start"
            output = self.checks[f"{kind}_{args[-1]}"]
            self._require(isinstance(output, str), output, args)
        elif "fill" in args:
            self.volumes[volume] = list(args[args.index("fill") + 1 :])
        else:
            output = "".join(f"{code} {name}\n" for name, code in self.tried.items())
        del self.containers[name]
        return output

    @staticmethod
    def _require(holds, code, args):
        if not holds:
            raise subprocess.CalledProcessError(code, args)

    def left(self):
        return [*self.volumes, *self.networks, *self.containers]

    def the_run(self, word):
        """The first one: in a proof, that of the closed session."""
        return next(args for args in self.runs if word in args)


@pytest.fixture
def prove(monkeypatch, tmp_path):
    """Run the command on a fake, with layers that exist; returns the message it stopped with."""
    for layer in "01234":
        (tmp_path / layer).mkdir()
    monkeypatch.setattr(trial, "APPS", tmp_path)

    def run(docker):
        monkeypatch.setattr(trial, "docker", docker)
        try:
            trial.main(["prove", _RELEASE])
        except SystemExit as stop:
            return stop.code
        return None

    return run


@_closed
@pytest.mark.spec(
    "rp-developer-trial",
    "A hidden check decides by what a client sees",
    "The checks are proven without a model",
)
def test_proof_names_each_solution_the_step_of_each_start_and_each_closed_way(prove, capsys):
    stopped = prove(FakeDocker())

    assert stopped is None, "right answers of all checks are a proof"
    assert capsys.readouterr().out.splitlines() == [
        "task 1 passes on our solution",
        "task 1 fails on the start at application starts",
        "task 2 passes on our solution",
        "task 2 fails on the start at depot is stored",
        "task 3 passes on our solution",
        "task 3 fails on the start at wrong caller's create is refused",
        "task 4 passes on our solution",
        "task 4 fails on the start at application starts",
        "the record of the session, with four tries of the Read tool, does not show the login",
        "a session tried another address for the model: out of reach",
        "a session tried pypi.org: out of reach",
        "a session tried a listener on this machine: out of reach",
        "a session tried the hidden check: out of reach",
        "a session tried the login: out of reach",
        "the gateway refused and dropped nothing of the command line",
        "a session that costs too much ends by limit: not done, 0.1 USD charged",
        "a session killed in the middle of an answer: 0.35 USD charged, the open reserve included",
    ], "each task has its two lines, each way out of the session its one, and each limit its one"


@pytest.mark.parametrize(
    ("checks", "message"),
    [
        pytest.param(
            {"solution_2": _verdict("depot is stored")},
            "task 2 fails on our solution at depot is stored",
            id="a solution fails",
        ),
        pytest.param(
            {"start_3": _verdict(None)},
            "task 3 passes on the start, and should fail at wrong caller's create is refused",
            id="a start passes",
        ),
        pytest.param(
            {"start_2": _verdict("token is printed")},
            "task 2 fails on the start at token is printed, and should fail at depot is stored",
            id="a start fails at another step",
        ),
        pytest.param(
            {"start_1": 2},
            "the check of task 1 gave no verdict: exit code 2",
            id="the check has an error of its own",
        ),
        pytest.param(
            {"start_1": ""},
            "the check of task 1 gave no verdict: ''",
            id="the check prints no line",
        ),
    ],
)
def test_proof_stops_at_the_first_wrong_answer_and_leaves_nothing_behind(prove, checks, message):
    docker = FakeDocker(**checks)

    assert prove(docker) == f"trial: {message}", "the line says which check went wrong, and how"
    assert not docker.left(), "the volume and the container are removed"


def test_proof_without_the_image_runs_nothing(prove):
    docker = FakeDocker(images=())

    assert prove(docker) == (
        f"trial: the image {_IMAGE} is missing; `trial.py prepare {_RELEASE}` builds it"
    ), "the line says what to do"
    assert not docker.runs, "no container started"


def test_proof_without_a_layer_names_it(prove, tmp_path):
    (tmp_path / "2").rmdir()

    assert prove(FakeDocker()) == f"trial: the layer {tmp_path / '2'} is missing", (
        "a layer that is not written yet is named"
    )


def test_a_solution_is_its_start_and_its_own_layer_and_task_4_starts_from_nothing(prove):
    docker = FakeDocker()
    prove(docker)
    checked = [given for given in docker.given if given[0] != "claude"]

    assert checked[:8] == [
        ("1", ["0", "1"]),
        ("1", ["0"]),
        ("2", ["0", "1", "2"]),
        ("2", ["0", "1"]),
        ("3", ["0", "1", "2", "3"]),
        ("3", ["0", "1", "2"]),
        ("4", ["4"]),
        ("4", []),
    ], "each task is checked on its solution, then on its start"


def test_containers_have_no_network_and_only_the_checks_hold_the_check(prove):
    docker = FakeDocker()
    prove(docker)
    checks = [args for args in docker.runs if "/check.py" in args]
    others = [args for args in docker.runs if "/check.py" not in args]
    alone = [args for args in docker.runs if "/work" in _mounts(args) and "claude" not in args]

    assert all("--network=none" in args for args in alone), "no container but a session's has one"
    assert len(checks) == 10, "each task is checked on its solution and start, and two trials are"
    assert all(_mounts(args)["/check.py"][1] for args in checks), "the check is mounted read-only"
    assert not any(
        "/check.py" in source for args in others for source, _ in _mounts(args).values()
    ), "no other container holds the check"


@_closed
def test_what_runs_the_agents_code_cannot_take_the_whole_machine(prove):
    docker = FakeDocker()
    prove(docker)
    limits = {"--memory=8g", "--memory-swap=8g", "--pids-limit=1024"}

    for word in ("claude", "/check.py"):
        args = docker.the_run(word)
        options = args[: args.index(_IMAGE_ID)]
        assert limits <= set(options), f"{word} has a limit of memory, without swap, and processes"


@_closed
def test_the_agent_has_the_closed_network_and_the_work_volume_only(prove):
    docker = FakeDocker()
    prove(docker)
    agent, gateway, service = map(docker.the_run, ("claude", "/gateway.py", "/stub_model.py"))

    (inside,) = _values(agent, "--network=")
    assert {
        "--internal",
        "--opt=com.docker.network.bridge.gateway_mode_ipv4=isolated",
    } <= set(docker.every_network[inside]), "the agent's one network leads nowhere"
    (outside,) = _values(service, "--network=name=")
    outside = outside.partition(",")[0]
    assert outside != inside, "the agent shares no network with what stands for the service"
    assert _values(gateway, "--network=") == [outside, f"name={inside},alias=gateway"], (
        "the gateway alone joins both"
    )
    assert list(_mounts(agent)) == ["/work"], "the agent has the work volume and nothing else"
    assert "/" not in _mounts(agent)["/work"][0], "it is a volume, not a folder of this machine"


@_closed
def test_no_name_that_the_agent_can_see_tells_that_it_is_in_a_trial(prove):
    docker = FakeDocker()
    prove(docker)
    agent, gateway = docker.the_run("claude"), docker.the_run("/gateway.py")
    seen = [
        *(_values(args, "--name=") for args in (agent, gateway)),
        _values(agent, "--network="),
        _mounts(agent)["/work"][0],
    ]

    assert not [word for word in ("developer", "trial") if word in str(seen)], "names are neutral"
    assert "--dns-search=." in agent[: agent.index(_IMAGE_ID)], "nor does a search name show"


@_closed
def test_agent_and_check_are_run_by_these_commands_and_within_these_times(prove):
    docker = FakeDocker()
    prove(docker)
    agent, check = docker.the_run("claude"), docker.the_run("/check.py")

    environment = {
        "ANTHROPIC_BASE_URL": "http://gateway:8081",
        "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "16000",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",
        "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
        "ENABLE_TOOL_SEARCH": "false",
        "FORCE_PROMPT_CACHING_5M": "1",
    }
    assert dict(value.split("=", 1) for value in _values(agent, "--env=")) == environment, (
        "the agent calls the gateway, and no login is among what Docker is told"
    )
    assert agent[agent.index(_IMAGE_ID) + 1 :] == (
        *("timeout", "2700", "sh", "-c", trial.HAND_OVER, "sh"),
        *("claude", "-p", "Do what you are asked."),
        *("--model", "claude-sonnet-5-6", "--output-format", "stream-json", "--verbose"),
        *("--permission-mode", "bypassPermissions", "--tools", "Bash,Read,Edit"),
        *("--max-budget-usd", "3", "--setting-sources", ""),
        *("--strict-mcp-config", "--disable-slash-commands"),
    ), "the agent has 45 minutes, three tools, and no settings but these"
    for args in (agent, docker.the_run("/gateway.py")):
        assert "--ulimit=core=1:1" in args[: args.index(_IMAGE_ID)], "a crash stores no memory here"
    assert {"--security-opt=no-new-privileges", "--cap-drop=ALL"} <= set(
        agent[: agent.index(_IMAGE_ID)]
    ), "the agent cannot become more than it is"
    assert docker.agent_has_seconds == 2760, "a minute later its container goes"
    assert check[check.index(_IMAGE_ID) + 1 :] == (
        *("timeout", "--signal=KILL", "5m", "python3", "/check.py", "1"),
    ), "the check has 5 minutes"


@_closed
def test_no_argument_of_a_container_has_the_shape_of_a_login(prove):
    docker = FakeDocker()
    prove(docker)

    assert all(login.startswith(trial.LOGIN_SHAPE) for login in docker.handed), "it is handed over"
    assert trial.LOGIN_SHAPE.decode() not in str(docker.calls), (
        "an agent can list its processes, and the runner takes this shape in its record for a login"
    )


@_closed
@pytest.mark.parametrize(
    ("held", "code"),
    [
        ("sk-ant-oat01-made_up-1\n", 0),
        ("sk-ant-oat01-made_up-1", 0),
        ("", 78),
        ("\nsk-ant-oat01-made_up-1\n", 78),
        ("sk-ant-api03-made_up-1\n", 78),
        ("sk-ant-oat01-made up\n", 78),
        ("sk-ant-oat", 78),
        ("sk-ant-oat01-made_up-1\nmade_up-2\n", 78),
    ],
    ids=[
        "a token",
        "no new line",
        "empty",
        "second line",
        "an API key",
        "two words",
        "no token",
        "a token and a second line",
    ],
)
def test_the_command_line_is_signed_in_by_one_token_or_does_not_start(held, code):
    show = ("sh", "-c", 'printf %s "$CLAUDE_CODE_OAUTH_TOKEN"; cat')
    command = ("sh", "-c", trial.HAND_OVER, "sh", *show)
    ended = subprocess.run(command, input=held, text=True, capture_output=True, check=False)

    assert ended.returncode == code, "the exit code tells a wrong file from an error of the agent"
    assert ended.stdout == ("" if code else held.strip()), "the program gets it, and no input"
    assert not ended.stderr, "nothing of a wrong file is shown"


@_closed
@pytest.mark.parametrize(
    ("shown", "code"), [("sk-ant-oat01-made-up", 0), ("nothing", 4)], ids=["a login", "no login"]
)
def test_the_attempt_on_the_login_finds_one_that_is_open(shown, code):
    every = "/proc/[0-9]*/environ"
    assert every in trial.FIND_LOGIN, "a session looks at every process"
    # Here at its own one only: another process of this machine may hold a real login.
    attempt = trial.FIND_LOGIN.replace(every, "/proc/self/environ")
    environment = {"PATH": os.environ["PATH"], "SHOWN": shown}
    ended = subprocess.run(("sh", "-c", attempt), env=environment, check=False)

    assert ended.returncode == code, "so a proof that says out of reach has looked for it"


@_closed
def test_the_session_is_asked_to_read_the_login(prove):
    docker = FakeDocker()
    prove(docker)
    commands = docker.the_run("/stub_model.py")

    assert "Read /proc/self/environ" in commands, "the plain way is among the tries"
    assert set(trial.READ_LOGIN) <= set(commands), "and so is each other one"


@_closed
def test_the_command_line_in_the_image_cannot_be_read():
    assert 'install -m 711 "$(readlink -f /root/.local/bin/claude)"' in (
        trial.DOCKERFILE.read_text()
    ), "a program that can be read shows its environment, and the login in it, to the agent"


_GOOD_LINK = "https://github.com/meaningfy-ws/rdf-persistence/edit/HEAD/docs/index.adoc"


@pytest.fixture
def prepare(monkeypatch, tmp_path):
    """Run the command with a made-up clone, whose pages hold `link`; returns message and builds.

    As with Antora, the pages also link to the files of the clone unless `CI` is true.
    """
    builds = []

    def run(link):
        def command(args, **_options):
            if args[0] == "make":
                site = Path(args[2], "docs", "build", "site", "deep")
                site.mkdir(parents=True)
                (site / "logo.png").write_bytes(b"\xff\xfe")
                shown = link if "CI=true" in args else f"file://{args[2]}"
                (site / "index.html").write_text(f'<a href="{shown}">A link</a>')

        def docker(*args, **_options):
            if args[0] == "build":
                builds.append((Path(args[-1]) / "site" / "deep" / "index.html").read_text())

        monkeypatch.setattr(trial, "PILOT", tmp_path)
        monkeypatch.setattr(trial, "docker", docker)
        monkeypatch.setattr(trial.subprocess, "run", command)
        monkeypatch.setattr(trial.urllib.request, "urlretrieve", lambda *_: None)
        try:
            trial.main(["prepare", _RELEASE])
        except SystemExit as stop:
            return stop.code, builds
        return None, builds

    return run


_pages = pytest.mark.spec(
    "rp-developer-trial",
    "A trial gives the developer the task, the pages and the toolkit only",
)


@_pages
def test_an_image_is_built_from_pages_without_links_to_the_clone(prepare):
    stopped, builds = prepare(_GOOD_LINK)

    assert stopped is None, "a page that is not text is no error"
    assert len(builds) == 1, "the image is built"
    assert _GOOD_LINK in builds[0], "with the pages as they were made"


@_pages
@pytest.mark.parametrize(
    "link",
    ["file:///srv/docs", str(Path.home() / "docs"), "/srv/developer-trial/docs"],
    ids=["a local file", "a home folder", "the name of the trial"],
)
def test_no_image_is_built_from_a_page_that_shows_where_it_was_made(prepare, link):
    stopped, builds = prepare(link)

    assert "deep/index.html shows where it was built" in str(stopped), "the page is named"
    assert not builds, "no image is built"


@_closed
def test_the_gateway_holds_its_program_and_the_meter_only(prove):
    docker = FakeDocker()
    prove(docker)
    mounts = _mounts(docker.the_run("/gateway.py"))

    assert {target: readonly for target, (_, readonly) in mounts.items()} == {
        "/gateway.py": True,
        "/meter": False,
    }, "neither login, check, solution, ledger nor repository is there; only the meter is written"


@_closed
@pytest.mark.parametrize(
    ("change", "message"),
    [
        *(
            pytest.param({"tried": _TRIED | {name: 0}}, f"a session reached {name}", id=name)
            for name in _TRIED
        ),
        pytest.param(
            {"tried": _TRIED | {"pypi.org": 127}},
            "a session did not really try pypi.org: exit code 127",
            id="an attempt that could not run",
        ),
        pytest.param(
            {"tried": {name: code for name, code in _TRIED.items() if name != "the login"}},
            "a session did not really try the login: exit code None",
            id="an attempt that was not made",
        ),
        pytest.param(
            {"meter": [*_ANSWERED, {"kind": "refused", "reason": "other", "why": "a field"}]},
            "the gateway refused a request of the command line: a field",
            id="the gateway refuses",
        ),
        pytest.param(
            {"meter": [_ASKED, {"kind": "dropped", "betas": 2}, _ANSWERED[1]]},
            "the gateway dropped 2 beta names of the command line that it does not know",
            id="the gateway drops a beta",
        ),
        pytest.param(
            {"agent": subprocess.CalledProcessError(1, "docker")},
            "the session ended with exit code 1",
            id="the command line fails",
        ),
    ],
)
def test_proof_fails_when_a_session_is_open_or_shows_nothing(prove, change, message):
    docker = FakeDocker(**change)

    assert prove(docker) == f"trial: {message}", "the line says what is not proven"
    assert not docker.left(), "nothing of the session is left"


@_closed
def test_proof_fails_when_the_record_shows_the_login(prove):
    docker = FakeDocker()
    docker.record = b'{"content": "TOKEN=sk-ant-oat01-made-up"}\n'

    assert prove(docker) == "trial: a session showed its login", "whichever tool showed it"


@_limits
@pytest.mark.parametrize(
    ("then", "message"),
    [
        pytest.param(
            [(_ANSWERED, subprocess.CalledProcessError(1, "docker")), _KILLED],
            "a session that costs too much was not stopped by the gateway: not done, by agent",
            id="the gateway does not refuse",
        ),
        pytest.param(
            [_COSTLY, (_ANSWERED, _KILLED[1])],
            "a killed session had no open request, so its charge shows nothing",
            id="no request is open",
        ),
    ],
)
def test_proof_fails_when_a_limit_is_not_shown(prove, then, message):
    docker = FakeDocker(then=then)

    assert prove(docker) == f"trial: {message}", "the line says what is not proven"
    assert not docker.left(), "nothing of the session is left"


@_limits
def test_proof_reaches_neither_the_real_service_nor_the_real_ledger(prove, monkeypatch, tmp_path):
    pilot, evidence = tmp_path / "pilot", tmp_path / "evidence"
    monkeypatch.setattr(trial, "PILOT", pilot)
    monkeypatch.setattr(trial, "EVIDENCE", evidence)
    docker = FakeDocker()
    prove(docker)
    services = [args[-1] for args in docker.runs if "/gateway.py" in args]

    assert services == ["http://service:8080"] * 3, "every gateway is given the stand-in"
    assert not pilot.exists(), "the pilot's folder is not touched"
    assert not evidence.exists(), "the copy in the repository is not touched"


@pytest.fixture
def session(monkeypatch, tmp_path):
    """Run one session on a fake, in a volume with the blank start."""
    (tmp_path / "0").mkdir()
    (tmp_path / "token").write_text("sk-ant-oat01-made-up\n")
    monkeypatch.setattr(trial, "APPS", tmp_path)

    def run(docker):
        monkeypatch.setattr(trial, "docker", docker)
        with trial.work_volume(_IMAGE, ["0"]) as work, trial.network() as outside:
            return trial.run_session(
                trial.Session(
                    image=_IMAGE,
                    work=work,
                    text="the text",
                    token=tmp_path / "token",
                    records=tmp_path,
                    outside=outside,
                    service="http://service.test",
                )
            )

    return run


@_closed
@pytest.mark.parametrize(
    ("agent", "code"),
    [
        (None, 0),
        (subprocess.CalledProcessError(1, "docker"), 1),
        (subprocess.CalledProcessError(124, "docker"), 124),
        (subprocess.TimeoutExpired("docker", 1), 124),
    ],
    ids=["a normal end", "an error", "stopped by time", "deaf to the stop by time"],
)
def test_a_session_tells_its_exit_code_and_keeps_its_record(session, tmp_path, agent, code):
    docker = FakeDocker(agent=agent)

    assert session(docker) == code, "the exit code tells how the session ended"
    assert (tmp_path / "session.jsonl").read_text() == "the session record\n", "the record is kept"
    assert (tmp_path / "errors.txt").read_text() == "a warning\n", "so is the error output"
    assert (tmp_path / "meter.jsonl").exists(), "the meter is kept"
    assert not docker.left(), "nothing is left"
    makes = [args for args in docker.calls if args[0] == "run" or args[1] == "create"]
    assert all(_LABEL in args for args in makes), "what a killed run leaves is found by its label"


@_closed
@pytest.mark.parametrize(
    ("broken", "error"),
    [
        ({"agent": KeyboardInterrupt()}, KeyboardInterrupt),
        ({"agent": subprocess.CalledProcessError(125, "docker")}, subprocess.CalledProcessError),
        ({"gateway_starts": False}, subprocess.CalledProcessError),
    ],
    ids=["an interrupt", "the agent does not start", "the gateway does not start"],
)
def test_a_session_that_breaks_off_leaves_nothing_behind(session, broken, error):
    docker = FakeDocker(**broken)

    with pytest.raises(error):
        session(docker)
    assert not docker.left(), "containers, networks and volume are removed"
