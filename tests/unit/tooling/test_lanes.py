"""Every developer and CI lane leaves the quarantined tests out (rule 14, PD-9)."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from rdf_persistence_test_control.run_queue import workers
from tests.changed import IGNORES
from tests.conftest import TESTS_ROOT_DIR

pytestmark = pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
)

MAKEFILE = (TESTS_ROOT_DIR.parent / "Makefile").read_text(encoding="utf-8")
# The target-specific variable lines, which the Makefile includes.
TEST_TARGETS = (TESTS_ROOT_DIR.parent / "test-targets.mk").read_text(encoding="utf-8")
SELECTION = re.compile(r'-m "([^"]+)"')
MAX_RECIPE_LINES = 15
# `test` is no lane of its own: it runs the three below (test_the_test_target_runs_the_three_lanes).
AGGREGATE_LANE = "test"
# Shortest lane first, so a broken lane fails before the longest one runs.
THREE_LANES = ["test-generator", "test-feature", "test-unit"]
# The static checks that take seconds, which check-quality runs before the type checks.
CHEAP_CHECKS = ("lint", "check-architecture", "check-bindings", "check-version", "check-guards")
LANES = [
    "test-unit",
    "test-unit-ci",
    "test-feature",
    "test-feature-ci",
    "test-generator",
    "test-generator-ci",
    "test-fast",
    "test-seed",
    "coverage-report",
    "profile-tests",
    "test-containers",
    "test-client",
    "test-ui",
    "test-e2e",
    "test-perf",
]
# `test-changed` is no lane of this list: tests/changed.py plans and runs its pytest (PD-4), the
# marker filter and ignores are its constants, pinned below and in test_changed.py.
PARALLEL_LANES = [
    "test-unit",
    "test-unit-ci",
    "test-feature",
    "test-feature-ci",
    "test-generator",
    "test-generator-ci",
    "test-fast",
    "test-seed",
    "profile-tests",
    "test-ui",  # two workers, each its own server and browser (react-layer D-10)
]
WORKERS = re.compile(r"-n \S+")
VARIABLE = re.compile(r"^(\w+)\s*\??=\s*(.*)$", re.MULTILINE)
REFERENCE = re.compile(r"\$\((\w+)\)")
DIST_LOADGROUP = "--dist loadgroup"


def recipe_of(target: str) -> list[str]:
    """The tab-indented lines under ``target:``, up to the next blank line."""
    lines = MAKEFILE.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{target}:"))
    recipe = []
    for line in lines[start + 1 :]:
        if not line.startswith("\t"):
            break
        recipe.append(line)
    return recipe


def expanded(text: str) -> str:
    """``text`` with each ``$(NAME)`` that the Makefile defines as a plain variable replaced."""
    variables = dict(VARIABLE.findall(MAKEFILE))
    previous = None
    while text != previous:
        previous = text
        text = REFERENCE.sub(lambda m: variables.get(m.group(1), m.group(0)), text)
    return text


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_expanded_replaces_a_defined_variable_and_leaves_an_unknown_one() -> None:
    assert expanded("-m $(NOT_QUARANTINE) $(UNKNOWN_NAME)").startswith("-m and not quarantine"), (
        "a defined variable is replaced"
    )
    assert expanded("$(UNKNOWN_NAME)") == "$(UNKNOWN_NAME)", "an unknown variable is left alone"


@pytest.mark.spec("rp-developer-checks", "A flaky test is quarantined, not retried")
@pytest.mark.parametrize("lane", LANES)
def test_lane_selection_excludes_quarantine(lane: str) -> None:
    selections = SELECTION.findall(expanded("\n".join(recipe_of(lane))))
    assert selections, f"{lane} has no -m selection"
    for selection in selections:
        assert selection.endswith(" and not quarantine"), f"{lane}: {selection!r}"
        if " or " in selection:
            assert selection.startswith("("), f"{lane} needs parentheses: {selection!r}"


@pytest.mark.spec("rp-developer-checks", "A flaky test is quarantined, not retried")
@pytest.mark.parametrize("target", [*LANES, "test-changed", "mutation"])
def test_recipe_stays_within_the_line_budget(target: str) -> None:
    assert len(recipe_of(target)) <= MAX_RECIPE_LINES, f"{target} recipe is too long"


@pytest.mark.spec("rp-developer-checks", "A flaky test is quarantined, not retried")
def test_quarantine_marker_is_registered() -> None:
    ini = (TESTS_ROOT_DIR.parent / "pytest.ini").read_text(encoding="utf-8")
    assert "quarantine:" in ini, "pytest.ini does not register the quarantine marker"


@pytest.mark.spec(
    "rp-developer-checks", "The unit and feature lanes run on the queue's worker count"
)
@pytest.mark.parametrize("lane", PARALLEL_LANES)
def test_every_parallel_lane_distributes_by_group(lane: str) -> None:
    recipe = "\n".join(recipe_of(lane))

    assert WORKERS.search(expanded(recipe)), f"{lane} no longer runs in parallel: update the list"
    assert DIST_LOADGROUP in expanded(recipe), f"{lane}: -n without --dist loadgroup"
    assert "$(PARALLEL)" in recipe, f"{lane} spells the worker flags out instead of $(PARALLEL)"
    assert not WORKERS.search(recipe), f"{lane} carries its own -n"


@pytest.mark.spec(
    "rp-developer-checks", "The unit and feature lanes run on the queue's worker count"
)
def test_a_lane_that_names_workers_is_in_the_parallel_list() -> None:
    named = [lane for lane in LANES if WORKERS.search(expanded("\n".join(recipe_of(lane))))]

    # test-containers fixes its own count, CONTAINERS_N (test-queue-core-slots D-7), checked with the slots below.
    assert sorted(named) == sorted([*PARALLEL_LANES, "test-containers"]), (
        "a lane runs in parallel but is not checked"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "The unit and feature lanes run on the queue's worker count",
    confidence="medium",
)
def test_the_test_target_runs_the_three_lanes() -> None:
    """generator-package PD-10: ``make test`` is the library's unit and feature lanes and the generator's."""
    recipe = expanded("\n".join(recipe_of(AGGREGATE_LANE)))

    assert " ".join(THREE_LANES) in recipe, "make test no longer runs the three lanes"
    assert not SELECTION.findall(recipe), "make test selects tests itself instead of its lanes"


def prerequisites_of(target: str) -> list[str]:
    """The prerequisites on the rule line of ``target`` (not a target-specific variable line)."""
    rule = re.search(rf"^{target}:(?!\s*export)([^#\n]*)", MAKEFILE, re.MULTILINE)
    assert rule, f"the Makefile has no rule for {target}"
    return rule.group(1).split()


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_check_quality_runs_the_cheap_checks_before_the_type_checks() -> None:
    """A size, layout or import mistake fails in seconds, before mypy and tsc run."""
    order = prerequisites_of("check-quality")

    for check in CHEAP_CHECKS:
        assert order.index(check) < order.index("check-types"), f"{check} runs after check-types"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_check_all_stops_a_lane_after_five_failures_and_a_plain_lane_runs_to_the_end() -> None:
    """Under check-all a broken lane stops early; a lane run alone still reports every failure."""
    assert dry_run("check-all").count("--maxfail=5") == len(THREE_LANES), (
        "a lane of check-all runs to the end"
    )
    for lane in THREE_LANES:
        assert "--maxfail" not in dry_run(lane), f"{lane} run alone stops early"


def test_the_library_lanes_leave_the_generators_tests_to_their_own_lane() -> None:
    """generator-package PD-10, TC-29, TC-30: the pyramids are measured apart."""
    recipes = {lane: expanded("\n".join(recipe_of(lane))) for lane in LANES}

    for lane in ("test-unit", "test-unit-ci", "test-feature", "test-feature-ci"):
        assert re.search(r"--ignore=.*?/tests/generator\s", recipes[lane] + " "), (
            f"{lane} collects tests/generator"
        )
        assert re.search(r"--cov=rdf_persistence\s", recipes[lane]), (
            f"{lane} does not measure the library"
        )
        assert "--cov=rdf_persistence_generation" not in recipes[lane], (
            f"{lane} measures the generator"
        )
    generator = recipes["test-generator"]
    assert re.search(r"--cov=rdf_persistence_generation\s", generator), (
        "it must measure the generator"
    )
    assert "--cov=rdf_persistence " not in generator, "test-generator measures the library"
    assert re.search(r"GENERATOR_COV_FLAGS\s*=(?:.*\\\n)*.*--cov-fail-under=80", MAKEFILE), (
        "the generator's coverage flags have no 80 % floor"
    )
    assert re.search(r"pytest .*?/tests/generator\s", generator), (
        "it must run tests/generator alone"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
)
@pytest.mark.spec(
    "rp-developer-checks", "The fast lane leaves out slow tests", "the generator lane"
)
def test_the_generator_lane_runs_its_unit_feature_and_integration_tiers_only() -> None:
    """generator-package DEC-9, PD-10, TC-56: no e2e tier, no container, and the slow tsc test runs."""
    recipe = expanded("\n".join(recipe_of("test-generator")))
    selection = " ".join(SELECTION.findall(recipe))
    tiers = set(re.findall(r"\b(unit|feature|integration|e2e|slow)\b", selection))

    assert tiers == {"unit", "feature", "integration"}, f"the generator lane selects {selection!r}"
    assert "not slow" not in selection, "the generator lane must keep the slow tsc test"
    assert "docker" not in recipe.lower(), "the generator lane starts no container"


GENERATOR_E2E_IGNORE = re.compile(
    r"--ignore=(?:(?!--).)*?/tests/generator/e2e(?:\s|$)"
)  # $(shell pwd) holds a space
LANES_WITHOUT_CONTAINERS = [
    "test-unit",
    "test-unit-ci",
    "test-feature",
    "test-feature-ci",
    "test-generator",
    "test-generator-ci",
    "test-fast",
    "test-seed",
    "coverage-report",
    "profile-tests",
]


@pytest.mark.parametrize("lane", LANES_WITHOUT_CONTAINERS)
def test_the_lanes_without_containers_ignore_the_generators_e2e_folder(lane: str) -> None:
    """D-27 L2 W1+W2: its conftest registers the container plugin whenever a session collects it."""
    recipe = expanded("\n".join(recipe_of(lane)))

    assert GENERATOR_E2E_IGNORE.search(recipe + " "), f"{lane} collects tests/generator/e2e"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
@pytest.mark.parametrize("lane", ["test-containers", "test-e2e"])
def test_the_container_lanes_still_collect_the_generators_e2e_folder(lane: str) -> None:
    recipe = expanded("\n".join(recipe_of(lane)))

    assert not GENERATOR_E2E_IGNORE.search(recipe + " "), f"{lane} ignores tests/generator/e2e"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
def test_the_ci_generator_job_sets_up_node_before_it_runs_the_lane() -> None:
    """generator-package DEC-9, TC-55: the integration tier runs tsc, which needs Node 22."""
    job = _ci_job("test-generator")

    assert "uses: actions/setup-node@v4" in job, "the generator job has no Node"
    assert re.search(r'node-version:\s*"?22"?', job), "the generator job must set up Node 22"
    assert "run: make test-generator" in job, "the generator job must run its lane"
    assert job.index("actions/setup-node") < job.index("run: make test-generator"), (
        "Node must be set up before the lane runs"
    )


def dry_run(target: str, *arguments: str) -> str:
    """What ``make -n`` prints for ``target`` with ``arguments``, in an environment without the pytest knobs."""
    environment = {k: v for k, v in os.environ.items() if k not in PYTEST_FROM_ENVIRONMENT}
    result = subprocess.run(
        ["make", "-n", "--no-print-directory", target, *arguments],
        cwd=TESTS_ROOT_DIR.parent,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


RECORDED_STEPS = [
    "mkdir -p temp/durations",
    "touch temp/durations/.x.start",
    "--store-durations --clean-durations",
    "rc=$?",
    "[ .test_durations -nt temp/durations/.x.start ] && cp .test_durations temp/durations/x.json",
    "exit $rc",
]


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "a plain lane records nothing",
)
@pytest.mark.parametrize("lane", ["test-unit-ci", "test-feature-ci", "test-generator"])
@pytest.mark.parametrize("stored", [True, False], ids=["recording", "plain"])
def test_a_lane_records_its_durations_only_when_asked(lane: str, stored: bool) -> None:
    """rp-developer-checks: "a failed shard" keeps the exit code; "a plain lane records nothing" (D-9)."""
    printed = dry_run(lane, *(["STORE_DURATIONS=x"] if stored else []), "GROUP=1")

    if stored:
        positions = [printed.find(step) for step in RECORDED_STEPS]
        assert min(positions) >= 0, f"{lane} lacks a recording step: {positions}"
        assert positions == sorted(positions), f"{lane} records in the wrong order: {positions}"
    else:
        for step in ("--store-durations", "--clean-durations", "rc=", "temp/durations", "exit $"):
            assert step not in printed, f"{lane} without STORE_DURATIONS prints {step!r}"


@pytest.mark.spec("rp-developer-checks", "Shards are balanced on durations the nightly keeps fresh")
def test_the_durations_refresh_runs_the_three_lanes_then_combines_and_runs_no_pytest() -> None:
    """D-2: each lane's --clean-durations leaves only its own tests, the combine merges them."""
    recipe = "\n".join(recipe_of("test-durations"))
    steps = [
        "rm -rf temp/durations",
        "cp .test_durations temp/durations.base",
        "test-unit-ci STORE_DURATIONS=unit",
        "test-feature-ci STORE_DURATIONS=feature",
        "test-generator STORE_DURATIONS=generator",
        "durations-combine",
        "cp temp/durations.base .test_durations",
    ]
    positions = [recipe.find(step) for step in steps]

    assert min(positions) >= 0, f"test-durations lacks a step: {positions}"
    assert positions == sorted(positions), (
        f"test-durations runs its steps out of order: {positions}"
    )
    assert "pytest" not in recipe.lower(), "test-durations runs no pytest of its own"


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "a failed shard",
)
def test_the_combine_merges_the_lane_files_over_the_committed_durations() -> None:
    recipe = "\n".join(recipe_of("durations-combine"))

    assert "no durations" in recipe, "an empty temp/durations is an error"
    assert "jq -s add .test_durations temp/durations/*.json" in recipe, "later files win"


def run_make_in(folder: Path, makefile: str, *goals: str) -> subprocess.CompletedProcess[str]:
    """Run real ``make`` on ``makefile`` (text built from the repository Makefile's own lines) in ``folder``."""
    (folder / "Makefile").write_text(makefile, encoding="utf-8")
    return subprocess.run(
        ["make", "--no-print-directory", *goals],
        cwd=folder,
        env={k: v for k, v in os.environ.items() if k not in PYTEST_FROM_ENVIRONMENT},
        capture_output=True,
        text=True,
        check=False,
    )


def target_text(target: str) -> str:
    """The repository Makefile's own recipe of ``target``, as a target of a scratch Makefile."""
    return f"{target}:\n" + "\n".join(recipe_of(target)) + "\n"


def variable_line(name: str) -> str:
    found = re.search(rf"^{name}\s*=.*$", MAKEFILE, re.MULTILINE)
    assert found, f"the Makefile defines no {name}"
    return found.group(0)


def write_durations(folder: Path, content: dict[str, float]) -> Path:
    path = folder / ".test_durations"
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def lane_files(folder: Path, files: dict[str, dict[str, float]]) -> None:
    (folder / "temp" / "durations").mkdir(parents=True)
    for name, content in files.items():
        (folder / "temp" / "durations" / name).write_text(json.dumps(content), encoding="utf-8")


KEPT = "tests/unit/test_kept.py"  # the one test file of a scratch folder
GONE = "tests/unit/test_gone.py::test_moved"


def keep_one_test_file(folder: Path) -> None:
    (folder / KEPT).parent.mkdir(parents=True)
    (folder / KEPT).touch()


COMBINE_CASES = [
    pytest.param(
        {"a.json": {f"{KEPT}::a": 10, f"{KEPT}::x[p::q]": 5}, "b.json": {f"{KEPT}::a": 20}},
        0,
        {f"{KEPT}::a": 20, f"{KEPT}::b": 2, f"{KEPT}::x[p::q]": 5},
        id="later-file-wins-unreported-ids-keep-their-value-gone-files-drop",  # TC 1.2-c
    ),
    pytest.param(
        {}, 1, {f"{KEPT}::a": 1, f"{KEPT}::b": 2, GONE: 3}, id="empty-folder-fails-file-unchanged"
    ),  # TC 1.2-e
]


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "a failed shard",
)
@pytest.mark.parametrize(("files", "status", "durations"), COMBINE_CASES)
def test_durations_combine_merges_the_lane_files_onto_the_committed_file(
    tmp_path: Path, files: dict, status: int, durations: dict
) -> None:
    keep_one_test_file(tmp_path)
    write_durations(tmp_path, {f"{KEPT}::a": 1, f"{KEPT}::b": 2, GONE: 3})
    lane_files(tmp_path, files)
    makefile = f"{variable_line('DROP_GONE')}\n{target_text('durations-combine')}"

    result = run_make_in(tmp_path, makefile, "durations-combine")

    assert (result.returncode == 0) == (status == 0), f"exit status: {result.stderr}"
    assert json.loads((tmp_path / ".test_durations").read_text()) == durations, "merged file"


RECORD_CASES = [
    pytest.param("write", 0, True, id="passes-and-copies"),
    pytest.param("write", 3, True, id="fails-and-still-copies"),  # TC 1.2-d
    pytest.param("skip", 3, False, id="dies-before-writing-copies-nothing"),  # TC 1.2-f, D-9
]


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "a failed shard",
)
@pytest.mark.parametrize(("writes", "code", "copied"), RECORD_CASES)
def test_a_recording_lane_copies_a_file_it_wrote_and_keeps_the_exit_code(
    tmp_path: Path, writes: str, code: int, copied: bool
) -> None:
    """RECORD_START and RECORD_COPY around a fake in place of pytest, run by the real shell."""
    stale = write_durations(tmp_path, {"stale": 1})
    os.utime(stale, (1, 1))
    (tmp_path / "fake.sh").write_text(
        '[ "$1" = write ] && { echo \'{"fresh": 1}\' > .test_durations; '
        "touch -d '+1 minute' .test_durations; }\nexit $2\n",
        encoding="utf-8",
    )
    makefile = (
        f"{variable_line('DROP_GONE')}\n"
        f"{variable_line('RECORD_START')}\n{variable_line('RECORD_COPY')}\n"
        f"lane:\n\t@ $(RECORD_START)sh fake.sh {writes} {code}$(RECORD_COPY)\n"
    )

    result = run_make_in(tmp_path, makefile, "lane", "STORE_DURATIONS=x")
    recorded = tmp_path / "temp" / "durations" / "x.json"

    assert (result.returncode == 0) == (code == 0), f"the exit code is lost: {result.stderr}"
    assert (f"Error {code}" in result.stderr) == (code != 0), "the lane's own status is kept"
    assert recorded.exists() == copied, "copied exactly when the lane wrote the file"
    if copied:
        assert json.loads(recorded.read_text()) == {"fresh": 1}, "the copy is the fresh file"


@pytest.mark.spec("rp-developer-checks", "Shards are balanced on durations the nightly keeps fresh")
def test_a_recording_lane_drops_the_files_that_are_gone_before_its_tests_run(
    tmp_path: Path,
) -> None:
    """The cache a shard restores may be older than the checkout, and the tests read the file."""
    keep_one_test_file(tmp_path)
    write_durations(tmp_path, {f"{KEPT}::a": 1, GONE: 3})
    makefile = (
        f"{variable_line('DROP_GONE')}\n{variable_line('RECORD_START')}\n"
        "lane:\n\t@ $(RECORD_START)cat .test_durations\n"
    )

    result = run_make_in(tmp_path, makefile, "lane", "STORE_DURATIONS=x")

    assert json.loads(result.stdout) == {f"{KEPT}::a": 1}, result.stderr


FAKE_LANES = """FAIL ?=
test-unit-ci test-feature-ci test-generator:
\t@ mkdir -p temp/durations; printf '{"tests/unit/test_kept.py::%s": 1}' $(STORE_DURATIONS) > .test_durations; cp .test_durations temp/durations/$(STORE_DURATIONS).json; [ "$(FAIL)" != "$(STORE_DURATIONS)" ]
"""
REFRESH_CASES = [
    pytest.param(
        "",
        {f"{KEPT}::unit": 1, f"{KEPT}::feature": 1, f"{KEPT}::generator": 1},
        0,
        id="succeeds-and-drops-vanished",
    ),
    pytest.param("unit", {"old": 1, "gone": 2}, 1, id="first-lane-fails-original-restored"),
    pytest.param("feature", {"old": 1, "gone": 2}, 1, id="middle-lane-fails-original-restored"),
    pytest.param("generator", {"old": 1, "gone": 2}, 1, id="last-lane-fails-original-restored"),
]


@pytest.mark.spec("rp-developer-checks", "Shards are balanced on durations the nightly keeps fresh")
@pytest.mark.parametrize(("failing", "durations", "status"), REFRESH_CASES)
def test_a_failed_refresh_restores_the_committed_durations(
    tmp_path: Path, failing: str, durations: dict, status: int
) -> None:
    """W7: a failed lane leaves one lane's ids in the file, so the target restores the original."""
    keep_one_test_file(tmp_path)
    write_durations(tmp_path, {"old": 1, "gone": 2})
    (tmp_path / "temp").mkdir()
    makefile = f"{variable_line('DROP_GONE')}\n" + FAKE_LANES
    makefile += target_text("test-durations") + target_text("durations-combine")

    result = run_make_in(tmp_path, makefile, "test-durations", f"FAIL={failing}")

    assert (result.returncode == 0) == (status == 0), f"exit status: {result.stderr}"
    assert json.loads((tmp_path / ".test_durations").read_text()) == durations, "the file"


FEATURE_SHARD = "--splits 3 --group 2 --splitting-algorithm least_duration --cov-fail-under=0"
FEATURE_CASES = [
    pytest.param(["GROUP=2"], [FEATURE_SHARD], ["--cov-fail-under=50"], id="a-shard-has-no-floor"),
    pytest.param(
        [],
        ["--cov-fail-under=50"],
        ["--splits", "--group", "--cov-fail-under=0"],
        id="no-group-keeps-the-floor",
    ),
]


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "the feature tests in shards",
)
@pytest.mark.parametrize(("arguments", "present", "absent"), FEATURE_CASES)
def test_the_feature_lane_splits_by_duration_with_a_group_and_keeps_the_floor_without(
    arguments: list[str], present: list[str], absent: list[str]
) -> None:
    printed = dry_run("test-feature-ci", *arguments)

    for flag in present:
        assert flag in printed, f"test-feature-ci {arguments} lacks {flag!r}"
    for flag in absent:
        assert flag not in printed, f"test-feature-ci {arguments} carries {flag!r}"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "the feature tests in shards",
)
def test_the_feature_coverage_combine_checks_the_50_percent_floor_once() -> None:
    commands = dry_run("coverage-combine-feature").splitlines()

    assert [c.split("coverage ")[1].split()[0] for c in commands] == ["combine", "xml", "report"], (
        "combine, then xml, then report"
    )
    assert all("COVERAGE_FILE=.coverage.feature " in c for c in commands), "the shards' data"
    assert "--fail-under=50" in commands[2], "the report checks the 50 % floor"
    assert "--fail-under=50" in commands[1], (
        "coverage xml also applies fail_under, so without it the config's 80 % fails the feature union"
    )


@pytest.mark.spec("rp-developer-checks", "Shards are balanced on durations the nightly keeps fresh")
def test_a_generator_shard_splits_by_duration() -> None:
    printed = dry_run("test-generator-ci", "GROUP=1")

    assert "--splits 3 --group 1 --splitting-algorithm least_duration" in printed, "by duration"


@pytest.mark.spec("rp-developer-checks", "A flaky test is quarantined, not retried")
def test_the_perf_lane_selects_perf_tests_not_in_quarantine() -> None:
    selections = SELECTION.findall(expanded("\n".join(recipe_of("test-perf"))))

    assert selections == ["perf and not quarantine"], "test-perf must select perf, not quarantine"


@pytest.mark.spec("rp-developer-checks", "The fast lane leaves out slow tests", confidence="medium")
def test_only_the_ci_unit_lane_leaves_the_slow_tests_out() -> None:
    def selection(lane: str) -> str:
        return " ".join(SELECTION.findall(expanded("\n".join(recipe_of(lane)))))

    assert "and not slow" in selection("test-unit-ci"), "CI must not run the slow tests"
    for lane in ("test-unit", "test-seed"):
        assert "slow" not in selection(lane), f"{lane} must keep running the slow tests"


def test_the_nightly_unit_jobs_run_the_ci_unit_lane_in_shards_and_combine_their_coverage() -> None:
    ci = _workflow("nightly.yaml")

    assert "run: make test-unit-ci GROUP=${{ matrix.group }}" in ci, "a CI shard runs one group"
    assert "run: make coverage-combine" in ci, "a CI job must combine the shards' coverage"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "the nightly pinned example",
)
def test_the_nightly_example_release_job_runs_the_pinned_example_on_its_own() -> None:
    nightly = _workflow("nightly.yaml")

    assert "  example-release:\n" in nightly, "the nightly workflow needs the job example-release"
    job = nightly.split("  example-release:\n", 1)[1]
    job = re.split(r"^  [\w-]+:$", job, maxsplit=1, flags=re.MULTILINE)[0]
    assert "run: make check-example-release" in job, "the job runs make check-example-release"
    assert "timeout-minutes: 10" in job, "the job has its own timeout"
    assert "needs:" not in job, "the job waits for no other job"


QUEUED_LANES = [*PARALLEL_LANES, "test-containers", "test-client"]  # PARALLEL_LANES holds test-ui
QUEUE_PREFIX = "TEST_QUEUE_LABEL=$@ $(PYTEST) "
# The knobs a child make must not inherit: the three pytest ones, the parent make's own, and the
# lane variables a parent make exports from its command line (`make test-unit-ci GROUP=1
# STORE_DURATIONS=unit-1` runs these tests in the nightly).
PYTEST_FROM_ENVIRONMENT = (
    "CI",
    "PYTEST_N",
    "PYTEST_WORKER_MB",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "GROUP",
    "STORE_DURATIONS",
    "MAXFAIL",  # check-all exports it to its lanes, and so to this test's make
)
QUEUED_PYTEST = "uv run python -m rdf_persistence_test_control.run_queue -- pytest"
PLAIN_PYTEST = "uv run pytest"


def make_prints(text: str, **added: str) -> str:
    """What ``make`` echoes for ``text`` in a child environment holding only ``added`` of the three knobs."""
    environment = {k: v for k, v in os.environ.items() if k not in PYTEST_FROM_ENVIRONMENT}
    environment.update(added)
    result = subprocess.run(
        ["make", "--no-print-directory", "--eval", f'pn:;@echo "{text}"', "pn"],
        cwd=TESTS_ROOT_DIR.parent,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
@pytest.mark.parametrize("lane", QUEUED_LANES)
def test_every_queued_recipe_line_runs_pytest_through_the_queue(lane: str) -> None:
    """agent-test-control PD-2: the lanes that run workers, and the container lane, wait their turn."""
    lines = [line for line in recipe_of(lane) if "pytest" in expanded(line) and "echo" not in line]

    assert lines, f"{lane} has no pytest line"
    for line in lines:
        queued = QUEUE_PREFIX in line or QUEUE_PREFIX.replace("$(PYTEST)", "$(SEED_RUN)") in line
        assert queued, f"{lane} does not run through the queue: {line.strip()}"
        assert "uv run pytest" not in line, f"{lane} still spells uv run pytest: {line.strip()}"


def keeps_the_quarantine_out(recipe: str) -> bool:
    selections = SELECTION.findall(expanded(recipe))
    return bool(selections) and all(s.endswith(" and not quarantine") for s in selections)


def queues_pytest(recipe: str) -> bool:
    lines = [line for line in recipe.splitlines() if "pytest" in expanded(line)]
    return bool(lines) and all(QUEUE_PREFIX in line for line in lines)


UI_RECIPE = "\n".join(recipe_of("test-ui"))
UI_RULE_CASES = [
    pytest.param(UI_RECIPE, True, True, id="the-recipe-as-written"),
    pytest.param(
        UI_RECIPE.replace("$(NOT_QUARANTINE)", ""), False, True, id="drops-the-quarantine-filter"
    ),
    pytest.param(
        UI_RECIPE.replace(QUEUE_PREFIX, "$(PYTEST) "), True, False, id="drops-the-queue-prefix"
    ),
]


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
@pytest.mark.parametrize(("recipe", "quarantine_out", "queued"), UI_RULE_CASES)
def test_the_ui_lane_keeps_the_quarantine_out_and_queues_and_each_rule_can_fail(
    recipe: str, quarantine_out: bool, queued: bool
) -> None:
    """react-layer TC-3.1-3: the two lane rules hold for test-ui, and each fails when its edit is undone."""
    assert keeps_the_quarantine_out(recipe) == quarantine_out, "the quarantine rule"
    assert queues_pytest(recipe) == queued, "the queue rule"


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
def test_the_ui_lane_builds_the_web_project_first_and_check_all_runs_it() -> None:
    check_all = prerequisites_of("check-all")

    assert "build-web" in prerequisites_of("test-ui"), "test-ui does not build the page it serves"
    assert "test-ui" in check_all, "check-all does not run the ui lane"
    assert "and not client and not ui" in "\n".join(recipe_of("test-containers")), (
        "the container lane would run the browser tests"
    )


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
def test_a_lane_that_runs_workers_is_one_that_queues() -> None:
    holders = [lane for lane in LANES if "$(PARALLEL)" in "\n".join(recipe_of(lane))]

    assert sorted(holders) == sorted(PARALLEL_LANES), "a lane holds $(PARALLEL) but is not queued"


@pytest.mark.spec(
    "rp-developer-checks", "The heavy lanes run through the testkit's queue", confidence="medium"
)
def test_no_recipe_wraps_make_in_the_queue() -> None:
    wrapping = [
        line.strip() for line in MAKEFILE.splitlines() if "$(MAKE)" in line and "$(PYTEST)" in line
    ]

    assert not wrapping, f"a recipe queues a make: {wrapping}"


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
def test_test_changed_neither_queues_nor_reads_the_worker_count() -> None:
    recipe = "\n".join(recipe_of("test-changed"))

    assert "$(PYTEST)" not in recipe, "test-changed queues"
    assert "PYTEST_N" not in recipe, "test-changed reads PYTEST_N"


@pytest.mark.spec(
    "rp-developer-checks", "The tests of the changed files run on their own", confidence="medium"
)
def test_test_changed_runs_the_module_and_falls_back_on_75_only() -> None:
    """agent-test-control PD-4: 75 means make test-fast; every other status is the module's own."""
    recipe = "\n".join(recipe_of("test-changed"))

    assert "uv run --no-sync python -m tests.changed" in recipe, "test-changed runs the module"
    assert re.search(r"-eq 75\b.*\$\(MAKE\) --no-print-directory test-fast", recipe), (
        "75 runs make test-fast"
    )
    assert "-eq 3" not in recipe, "3 is no fallback status any more"
    assert "exit $$status" in recipe, "any other non-zero status is the target's"


@pytest.mark.spec(
    "rp-developer-checks", "The changed-files run does not synchronise the environment"
)
def test_test_changed_runs_the_module_without_syncing() -> None:
    """PD-6: the fallback ``$(MAKE) test-fast`` inherits UV_NO_SYNC, so no step of the target syncs."""
    recipe = "\n".join(recipe_of("test-changed"))

    assert "uv run --no-sync python -m tests.changed" in recipe, "the module runs with --no-sync"
    assert "test-changed: export UV_NO_SYNC = 1\n" in TEST_TARGETS, (
        "the fallback must not sync either"
    )


@pytest.mark.spec(
    "rp-developer-checks", "The tests of the changed files run on their own", confidence="medium"
)
def test_test_changed_leaves_the_pytest_arguments_to_the_module() -> None:
    recipe = expanded("\n".join(recipe_of("test-changed")))

    for forbidden in ("pytest", "--ignore", '-m "', "-n "):
        assert forbidden not in recipe.replace("tests.changed", ""), (
            f"test-changed spells {forbidden!r}: tests/changed.py plans it"
        )


@pytest.mark.spec(
    "rp-developer-checks", "The tests of the changed files run on their own", confidence="medium"
)
def test_test_changed_help_names_the_worker_variable_it_reads() -> None:
    line = next(x for x in MAKEFILE.splitlines() if x.startswith("test-changed:"))

    assert "PYTEST_CHANGED_N" in line, "the help names PYTEST_CHANGED_N"
    assert "PYTEST_N" not in line.replace("PYTEST_CHANGED_N", ""), "the help names PYTEST_N"


@pytest.mark.spec(
    "rp-developer-checks", "The tests of the changed files run on their own", confidence="medium"
)
def test_the_ignores_of_the_changed_module_are_those_of_the_unit_lane() -> None:
    """agent-test-control PD-5: the Makefile is the source of truth, the module repeats it."""
    unit_lane = dict(VARIABLE.findall(MAKEFILE))["UNIT_LANE"]
    generator_e2e = dict(VARIABLE.findall(MAKEFILE))["GENERATOR_E2E"]
    text = unit_lane.replace("$(GENERATOR_E2E)", generator_e2e).replace("$(TEST_PATH)", "tests")

    assert tuple(re.findall(r"--ignore=\S+", text)) == IGNORES, "IGNORES drifted from UNIT_LANE"


def _seed_recipe() -> str:
    return "\n".join(recipe_of("test-seed"))


@pytest.mark.spec("rp-developer-checks", "The lead seeds a worktree with the testkit's seed")
def test_the_whole_seed_cycle_runs_inside_the_queue() -> None:
    """PD-7: clean, run and swap are one queued command (selection_data seed), not recipe shell."""
    recipe = _seed_recipe()
    line = next(x for x in recipe_of("test-seed") if "--testmon" in x)

    assert (
        "$(SEED_RUN) python -m rdf_persistence_test_control.selection_data seed -- pytest " in line
    ), "the seed cycle is the queued testmon_data seed command"
    assert "TEST_QUEUE_LABEL=$@ $(SEED_RUN)" in line, "the queue label is set"
    assert "rm -f" not in recipe, "the clean runs inside the queue, not before it"
    assert "swap" not in recipe, "the swap runs inside the queue, not after it"
    assert "SEED_RUN = uv run python -m rdf_persistence_test_control.run_queue --\n" in MAKEFILE, (
        "locally the seed queues"
    )
    assert "SEED_RUN = uv run\n" in MAKEFILE, "on CI the seed runs unqueued"


@pytest.mark.spec("rp-developer-checks", "The lead seeds a worktree with the testkit's seed")
def test_the_seed_restores_a_cached_seed_first_and_seeds_only_on_a_miss() -> None:
    """TC-5 (test-time-cuts PD-3): `restore` outside the queue; the queued seed only on exit 75."""
    line = next(x for x in recipe_of("test-seed") if "--testmon" in x)
    assert "selection_data restore" in line, "the recipe restores first"
    queue_at = line.index("TEST_QUEUE_LABEL=$@ $(SEED_RUN)")
    before_queue = line[:queue_at]

    assert line.index("selection_data restore") < queue_at, "restore comes before the queued seed"
    assert "$(SEED_RUN)" not in before_queue, "restore takes no queue lock"
    assert "run_queue" not in before_queue, "restore does not go through the queue module"
    assert "swap" not in before_queue, "the restore line has no swap word"
    assert "-eq 75" in before_queue, "the queued seed runs on a miss (75) only"
    assert "else exit $$" in line, "any other non-zero restore code fails the target"


@pytest.mark.spec(
    "rp-developer-checks", "The lead seeds a worktree with the testkit's seed", confidence="medium"
)
def test_the_seed_writes_its_own_data_file() -> None:
    assert "test-seed: export TESTMON_DATAFILE = .testmondata.seed\n" in TEST_TARGETS, (
        "the seed run records into .testmondata.seed, which the swap then moves"
    )


@pytest.mark.spec("rp-developer-checks", "The lead seeds a worktree with the testkit's seed")
def test_the_seed_run_is_queued_selects_slow_tests_and_follows_the_test_order() -> None:
    line = next(x for x in recipe_of("test-seed") if "--testmon" in x)

    for part in (
        "--testmon --testmon-forceselect",
        "$(UNIT_LANE)",
        "$(PARALLEL)",
        "-p no:randomly",
        '-m "(unit or feature) $(NOT_QUARANTINE)"',
    ):
        assert part in line, f"the seed run lacks {part!r}"
    assert "--testmon-nocollect" not in line, "the seed collects"
    assert "--cov" not in line, "the seed measures no coverage"


@pytest.mark.spec(
    "rp-developer-checks", "The heavy lanes run through the testkit's queue", confidence="medium"
)
def test_without_ci_the_queue_runs_pytest_and_the_workers_are_left_to_it() -> None:
    printed = make_prints("[$(PYTEST_N)] [$(PYTEST)] [$(PARALLEL)]")

    assert printed == f"[] [{QUEUED_PYTEST}] [-n @workers --dist loadgroup]", printed


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
def test_the_queue_slots_follow_the_worker_count_and_the_container_lane_fixes_its_own() -> None:
    """test-queue-core-slots PD-8 (TC-9): the exports feed the queue; the recipe prefixes stay as they are."""
    non_ci = MAKEFILE.split("else\n", 1)[1].split("endif", 1)[0]
    ci = MAKEFILE.split("ifdef CI\n", 1)[1].split("else\n", 1)[0]

    assert "export TEST_QUEUE_SLOTS = " in non_ci, "without CI the slots follow PYTEST_N"
    assert "TEST_QUEUE_SLOTS" not in ci, "CI runs no queue, so it exports no slots"
    assert (
        "test-containers: export TEST_QUEUE_SLOTS = $(CONTAINERS_MIN)-$(CONTAINERS_MAX)\n"
        in TEST_TARGETS
    ), "the container lane asks the queue for a range"
    assert "test-containers: export PYTEST_WORKER_MB = 3072\n" in TEST_TARGETS, "a stack per worker"
    assert "test-containers: export TEST_QUEUE_MB = 3072\n" in TEST_TARGETS, "3072 MB reserved"
    recipe = recipe_of("test-containers")
    assert any(QUEUE_PREFIX in line for line in recipe), (
        "the container recipe keeps its queue prefix"
    )
    assert any("-n $(CONTAINERS_WORKERS) --dist loadgroup" in line for line in recipe), (
        "the lane runs on workers"
    )


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
@pytest.mark.parametrize(
    ("env", "printed"),
    [
        ({}, "2-6 @workers"),
        ({"CONTAINERS_N": "3"}, "3-3 @workers"),
        ({"CONTAINERS_N": "3", "CI": "1"}, "3-3 3"),
        ({"CI": "1"}, "2-6 2"),
    ],
)
def test_the_container_lane_asks_for_two_to_six_workers_or_the_fixed_count(env, printed) -> None:
    """test-queue-core-slots D-12: ``CONTAINERS_N`` fixes the range; CI runs the minimum, unqueued."""
    text = "$(CONTAINERS_MIN)-$(CONTAINERS_MAX) $(CONTAINERS_WORKERS)"

    assert make_prints(text, **env) == printed, f"the container knobs for {env}"


@pytest.mark.spec("rp-developer-checks", "The heavy lanes run through the testkit's queue")
def test_a_run_without_workers_holds_one_slot() -> None:
    """test-queue-core-slots D-9 (F-1): ``PYTEST_N=0`` is no xdist, and the queue refuses 0 slots."""
    assert make_prints("$(TEST_QUEUE_SLOTS)", PYTEST_N="0") == "1"
    assert make_prints("$(TEST_QUEUE_SLOTS)", PYTEST_N="3") == "3"


@pytest.mark.spec(
    "rp-developer-checks",
    "The checks give the same answer on every run",
    "the worker count read under load",
)
def test_on_ci_pytest_runs_unqueued_with_the_workers_counted_by_make() -> None:
    printed = make_prints("$(PYTEST)|$(PARALLEL)", CI="1")
    pytest_command, parallel = printed.split("|")
    counted = re.fullmatch(r"-n (\d+) --dist loadgroup", parallel)

    assert pytest_command == PLAIN_PYTEST, f"CI queues: {pytest_command!r}"
    assert counted, f"make did not count the workers: PARALLEL printed {parallel!r}"
    assert 1 <= int(counted[1]) <= workers(os.cpu_count(), None, 1), "the count is not workers()"


@pytest.mark.spec("rp-developer-checks", "CI counts workers quietly and never passes the token")
def test_on_ci_the_worker_count_is_quiet_and_lazy() -> None:
    """PD-8: a recursive variable, so a target that never runs pytest never counts; errors go away."""
    assert re.search(
        r"^PYTEST_N \?= \$\(shell uv run --no-sync python -m rdf_persistence_test_control\.run_queue --workers 2>/dev/null\)$",
        MAKEFILE,
        re.MULTILINE,
    ), "PYTEST_N is lazy and quiet"
    assert "PYTEST_N :=" not in MAKEFILE, "the count is taken at parse time"


@pytest.mark.spec(
    "rp-developer-checks", "CI counts workers quietly and never passes the token", "no count"
)
def test_on_ci_without_a_count_pytest_gets_auto() -> None:
    """PD-8: when the count is empty (no uv, as in lint-only jobs), xdist decides."""
    environment = {k: v for k, v in os.environ.items() if k not in PYTEST_FROM_ENVIRONMENT}
    environment.update(CI="1", PYTEST_N="")
    result = subprocess.run(
        ["make", "-n", "test-unit", "CI=1", "PYTEST_N="],
        cwd=TESTS_ROOT_DIR.parent,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )

    assert "-n auto --dist loadgroup" in result.stdout, "an empty count means -n auto"


@pytest.mark.spec(
    "rp-developer-checks", "The unit and feature lanes run on the queue's worker count"
)
@pytest.mark.parametrize("added", [{}, {"CI": "1"}])
def test_a_given_worker_count_replaces_the_token(added: dict[str, str]) -> None:
    printed = make_prints("$(PARALLEL)", PYTEST_N="3", **added)

    assert printed == "-n 3 --dist loadgroup", printed


def _workflow(file: str) -> str:
    return (TESTS_ROOT_DIR.parent / ".github" / "workflows" / file).read_text(encoding="utf-8")


def _jobs(workflow: str) -> list[str]:
    body = workflow.split("\njobs:\n", 1)[1]
    return re.findall(r"^  ([\w-]+):$", body, re.MULTILINE)


def _triggers(workflow: str) -> list[str]:
    on = re.search(r"^on:\n(.*?)(?=^\S)", workflow, re.DOTALL | re.MULTILINE)
    assert on, "the workflow has no on: block"
    return re.findall(r"^  ([\w-]+):", on.group(1), re.MULTILINE)


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a PR runs no unit or generator tests",
)
def test_the_pr_gate_runs_the_static_checks_and_the_feature_tests_only() -> None:
    """ci-minimal-gate DEC-2: no unit or generator tests on a PR."""
    ci = _workflow("ci.yaml")

    assert _jobs(ci) == [
        "style",
        "types",
        "architecture",
        "spec-docs-generation",
        "artefacts",
    ]
    assert "make test-unit" not in ci, "the PR gate runs no unit lane"
    assert "make test-feature" not in ci, "the PR gate runs no feature lane"
    assert "make test-generator" not in ci, "the PR gate runs no generator tests"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a change to the example only",
)
def test_the_example_job_stands_alone_and_a_change_to_the_example_runs_it() -> None:
    """toy-library-example T8: no setup action, its own cache, its own target; examples/ is not ignored."""
    ci = _workflow("ci.yaml")
    job = _ci_job("example")
    ignored = re.search(r"paths-ignore:\n((?:\s+- .*\n)+)", ci)
    assert ignored, "ci.yaml has no paths-ignore"

    assert "./.github/actions/setup" not in job, "the example job installs no toolkit extras"
    assert "make install" not in job, "the example job runs no make install"
    assert "cache-suffix: example" in job, "the job's cache must not be the other jobs'"
    assert "run: make check-example" in job, "the job runs the example's check"
    assert "examples" not in ignored.group(1), "a change to the example must run the PR gate"


@pytest.mark.parametrize(
    ("job", "command"),
    [
        ("client", "make test-client"),
        ("types", "make check-types"),
        ("ui", "make ui-browsers build-web test-ui"),
    ],
    ids=["TC-1.5-1-client", "TC-1.5-2-types", "TC-3.1-3-ui"],
)
def test_the_jobs_that_run_node_tools_set_up_node_22_first(job: str, command: str) -> None:
    """typed-ts-client D-7: the client job and the types job set up Node 22 before their target."""
    file = "ci.yaml" if job == "types" else "nightly.yaml"
    match = re.search(rf"^  {job}:\n(.*?)(?=^  \S|\Z)", _workflow(file), re.DOTALL | re.MULTILINE)
    assert match, f"{file} has no job {job}"
    steps = re.split(r"^      - ", match.group(1), flags=re.MULTILINE)[1:]
    setup = [
        i for i, s in enumerate(steps) if "actions/setup-node" in s and 'node-version: "22"' in s
    ]
    run = [i for i, s in enumerate(steps) if f"run: {command}" in s]

    assert setup, f"job {job} sets up no Node 22"
    assert run, f"job {job} does not run {command}"
    assert setup[0] < run[0], f"job {job} must set up Node 22 before {command}"


@pytest.mark.spec(
    "rp-developer-checks", "Every docs include resolves", "a warning in the docs build"
)
def test_the_docs_build_fails_on_a_warning_and_the_example_runs_the_docs_workflow() -> None:
    """toy-library-example T7: a warning fails the build (D-7); examples/** triggers the docs workflow (D-3)."""
    build = " ".join(recipe_of("build-docs"))
    docs = _workflow("docs.yaml")
    path_lists = re.findall(r"^    paths:\n((?:      - .*\n)+)", docs, re.MULTILINE)

    assert "--log-failure-level=warn" in build, "build-docs must fail on an Antora warning"
    assert len(path_lists) == 2, "docs.yaml has a paths list for push and for pull_request"
    for paths in path_lists:
        assert '"examples/**"' in paths, "a change under examples/ must run the docs workflow"


def test_build_docs_builds_from_a_linked_worktree() -> None:
    """Antora refuses a linked worktree (`.git` is a file): the target points it at the main repository."""
    build = " ".join(recipe_of("build-docs"))

    assert "-f $(REPO_ROOT)/.git" in build, "build-docs must detect a linked worktree"
    assert "--git-common-dir" in build, "build-docs must read the main repository from a worktree"
    assert "rm -f .playbook.worktree.yml" in build, "the throwaway playbook must not stay behind"


def test_the_pr_gate_runs_on_pull_requests_only() -> None:
    """ci-minimal-gate DEC-1: the merge into develop does not run the gate again."""
    assert _triggers(_workflow("ci.yaml")) == ["pull_request"]


def test_the_full_suite_runs_nightly_and_by_hand() -> None:
    """ci-minimal-gate DEC-3: the unit shards, the generator and Sonar run on a schedule."""
    nightly = _workflow("nightly.yaml")

    assert sorted(_triggers(nightly)) == ["schedule", "workflow_dispatch"]
    assert sorted(_jobs(nightly)) == [
        "client",
        "durations",
        "example",
        "example-release",
        "feature",
        "feature-shard",
        "sonar",
        "test-generator",
        "ui",
        "unit",
        "unit-shard",
    ]


def test_a_scheduled_nightly_run_checks_out_develop() -> None:
    """ci-minimal-gate PD-1: a schedule runs on the default branch, main, so every job asks for develop."""
    nightly = _workflow("nightly.yaml")
    ref = "ref: ${{ github.event_name == 'schedule' && 'develop' || github.ref }}"

    assert nightly.count("uses: actions/checkout@v4") == nightly.count(ref) == 11


def _ci_job(name: str) -> str:
    ci = _workflow("nightly.yaml")
    match = re.search(rf"^  {re.escape(name)}:\n(.*?)(?=^  \S|\Z)", ci, re.DOTALL | re.MULTILINE)
    assert match, f"nightly.yaml has no job {name}"
    return match.group(1)


def _needs(job: str) -> list[str]:
    header = _ci_job(job).split("steps:")[0]
    match = re.search(r"^    needs:\s*\[([^\]]*)\]", header, re.MULTILINE)
    return [name.strip() for name in match.group(1).split(",")] if match else []


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
def test_the_generator_job_hands_its_coverage_to_the_job_that_scans() -> None:
    """D-15, D-19: the scan job downloads the generator's report by the name it is uploaded under."""
    upload = _ci_job("test-generator")
    scan = _ci_job("sonar")

    assert "actions/upload-artifact@v4" in upload, "test-generator must upload its coverage"
    assert "name: generator-coverage" in upload, "the artifact must carry the name the scan reads"
    assert "coverage-generator.xml" in upload, "the generator's coverage report is uploaded"
    assert "name: generator-coverage" in scan, "the scan job downloads the generator's report"
    assert "name: coverage-report" in scan, "the scan job downloads the library's combined report"
    assert sorted(_needs("sonar")) == ["test-generator", "unit"], "the scan waits for both lanes"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a generator change",
)
def test_a_generator_failure_leaves_the_unit_job_green_and_the_reverse() -> None:
    """D-19: the unit job's result depends on the shards alone, and the shards do not read the generator."""
    assert _needs("unit") == ["unit-shard"], "unit must need only the shards"
    assert _needs("test-generator") == [], "the generator job must not wait for the library's jobs"
    assert "unit-shard-*" not in _ci_job("test-generator"), "no artifact named for the shards"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
def test_the_scan_job_keeps_its_gate_and_runs_whatever_the_lanes_did() -> None:
    scan = _ci_job("sonar")

    assert "vars.SONAR_ENABLED == 'true'" in scan, "the scan runs only when enabled"
    assert "SonarSource/sonarqube-scan-action" in scan, "the scan lives in the sonar job"
    assert "SonarSource/sonarqube-scan-action" not in _ci_job("unit"), "unit no longer scans"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
def test_sonar_reads_the_library_and_the_generator_coverage() -> None:
    """D-15: both reports are listed, so the generator's lines stop counting as uncovered."""
    sonar = (TESTS_ROOT_DIR.parent / "sonar-project.properties").read_text(encoding="utf-8")

    assert "sonar.python.coverage.reportPaths=coverage.xml,coverage-generator.xml" in sonar, (
        "sonar must list coverage.xml and coverage-generator.xml"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
def test_a_shard_runs_one_balanced_group_without_the_floor() -> None:
    shard = expanded(" ".join(recipe_of("test-unit-ci"))).replace("$(GROUP)", "3")

    assert "--splits $(SPLITS)" not in shard, "SPLITS is expanded"
    assert "--group 3" in shard, "GROUP picks one of the splits"
    assert "--cov-fail-under=0" in shard, "one shard alone cannot reach the floor"


def test_the_ci_matrix_has_one_job_per_split() -> None:
    ci = _workflow("nightly.yaml")
    splits = int(dict(VARIABLE.findall(MAKEFILE))["SPLITS"])

    assert f"group: {list(range(1, splits + 1))}" in ci, "the matrix must list every split"


def test_the_combined_coverage_keeps_the_80_percent_floor() -> None:
    assert any("--fail-under=80" in line for line in recipe_of("coverage-combine")), (
        "make coverage-combine must check the 80 % floor"
    )


@pytest.mark.spec("rp-developer-checks", "The scenario map is in step with the suite and the specs")
def test_the_scenario_map_target_runs_the_refresher_without_a_base_and_refresh_map_is_gone() -> (
    None
):
    recipe = recipe_of("scenario-map")

    assert any("tests.audit.refresh_map" in line for line in recipe), (
        "make scenario-map must run tests/audit/refresh_map.py"
    )
    assert not any("--base" in line for line in recipe), "the re-keying against a base is gone"
    assert not re.search(r"^refresh-map:", MAKEFILE, re.MULTILINE), "make refresh-map is removed"


GOLDEN_RESET = "test_the_toy_typescript_equals_the_golden_files"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_refresh_golden_leaves_the_served_baselines_of_the_move_alone() -> None:
    """TC-07's goldens guard the thematic move: an everyday refresh must not rewrite them."""
    recipe = "\n".join(recipe_of("refresh-golden"))
    assert "test_openapi_served" not in recipe, "the served OpenAPI golden is refreshed apart"
    assert f"not {GOLDEN_RESET}" in recipe, "the toy TypeScript golden is refreshed apart"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_refresh_snapshot_leaves_the_public_surface_baseline_of_the_move_alone() -> None:
    """TC-03's baseline guards the thematic move: the refresh every model change runs must not rewrite it."""
    recipe = "\n".join(recipe_of("refresh-snapshot"))
    assert "test_public_surface" not in recipe, "the public-surface baseline is refreshed apart"
    assert "RP_REFRESH_SNAPSHOT" in recipe, "the model-shape snapshot is still rewritten here"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_the_public_surface_has_a_refresh_target_of_its_own() -> None:
    recipe = "\n".join(recipe_of("refresh-surface"))
    assert "test_public_surface" in recipe, "the public-surface snapshot is rewritten here"
    assert "RP_REFRESH_SNAPSHOT" in recipe, "the refresh switch is set here"
    assert "baseline" in MAKEFILE.split("refresh-surface:")[1].splitlines()[0], (
        "the help string says it resets the move's baseline"
    )


@pytest.mark.spec("rp-developer-checks", confidence="medium")
def test_the_served_golden_has_a_refresh_target_of_its_own() -> None:
    recipe = "\n".join(recipe_of("refresh-served-golden"))
    assert "test_openapi_served" in recipe, "the served OpenAPI golden is rewritten here"
    assert GOLDEN_RESET in recipe, "the toy TypeScript golden is rewritten here"
    assert "baseline" in MAKEFILE.split("refresh-served-golden:")[1].splitlines()[0], (
        "the help string says it resets the move's baseline"
    )
