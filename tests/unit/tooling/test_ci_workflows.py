"""The PR gate's workflow shards the feature tests and combines their coverage once (D-3, DEC-3)."""

import re
import subprocess

import pytest
import yaml

from tests.conftest import TESTS_ROOT_DIR

pytestmark = pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "the feature tests in shards",
)

ROOT = TESTS_ROOT_DIR.parent
MAKEFILE = (ROOT / "Makefile").read_text(encoding="utf-8")
SHARD_JOB = "feature-shard"
COMBINE_JOB = "feature"


def load_workflow(file: str) -> dict:
    return yaml.safe_load((ROOT / ".github" / "workflows" / file).read_text(encoding="utf-8"))


def makefile_number(name: str) -> int:
    found = re.search(rf"^{name}\s*=\s*(\d+)", MAKEFILE, re.MULTILINE)
    assert found, f"the Makefile must set {name}"
    return int(found.group(1))


def steps_of(workflow: dict, job: str) -> list[dict]:
    return workflow["jobs"][job]["steps"]


def shard_matrix_problems(workflow: dict, splits: int) -> list[str]:
    """What is wrong with the shard job's matrix, which must list groups 1..``splits``."""
    job = workflow["jobs"].get(SHARD_JOB)
    if job is None:
        return [f"no job {SHARD_JOB}: the feature tests are not sharded"]
    groups = job.get("strategy", {}).get("matrix", {}).get("group")
    if groups != list(range(1, splits + 1)):
        return [f"the matrix lists {len(groups or [])} groups, FEATURE_SPLITS is {splits}"]
    return []


def run_step_problems(workflow: dict) -> list[str]:
    """The steps whose `run:` is not a `make` target, named."""
    problems = []
    for job_name, job in workflow["jobs"].items():
        for step in job["steps"]:
            run = step.get("run", "").strip()
            if run and not run.startswith("make "):
                problems.append(f"{job_name}: step {step.get('name', run)!r} runs {run!r}")
    return problems


def a_workflow(
    groups: list[int], run: str = "make test-feature-ci GROUP=${{ matrix.group }}"
) -> dict:
    return {
        "jobs": {
            SHARD_JOB: {
                "strategy": {"matrix": {"group": groups}},
                "steps": [{"run": run}],
            }
        }
    }


@pytest.mark.parametrize(
    ("workflow", "expected"),
    [
        (a_workflow([1, 2, 3]), []),  # TC 1.3-b, positive
        (a_workflow([1, 2]), ["the matrix lists 2 groups, FEATURE_SPLITS is 3"]),  # TC 1.3-b
        (
            {"jobs": {"feature": {"steps": []}}},
            [f"no job {SHARD_JOB}: the feature tests are not sharded"],
        ),
    ],
    ids=["three groups", "two groups", "no shard job"],
)
def test_the_shard_matrix_lists_every_group_of_feature_splits(workflow, expected) -> None:
    assert shard_matrix_problems(workflow, 3) == expected, "the matrix must list 1..FEATURE_SPLITS"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
@pytest.mark.parametrize(
    ("run", "expected"),
    [
        ("make test-feature-ci GROUP=1", []),
        (
            "uv run pytest",  # TC 1.3-c
            [f"{SHARD_JOB}: step 'uv run pytest' runs 'uv run pytest'"],
        ),
    ],
    ids=["a make target", "a bare pytest"],
)
def test_a_run_step_that_is_not_a_make_target_is_named(run, expected) -> None:
    assert run_step_problems(a_workflow([1], run)) == expected, "every run step is `make <target>`"


def test_nightly_yaml_shards_the_feature_tests_by_the_makefile_splits() -> None:  # TC 1.3-a
    workflow = load_workflow("nightly.yaml")

    assert shard_matrix_problems(workflow, makefile_number("FEATURE_SPLITS")) == [], (
        "nightly.yaml must shard the feature tests"
    )
    shard = workflow["jobs"][SHARD_JOB]
    assert shard["strategy"]["fail-fast"] is False, "a failing shard must not cancel the others"
    assert shard["timeout-minutes"] == 60, "a shard stops after 60 minutes"
    assert workflow["jobs"]["unit-shard"]["timeout-minutes"] == 60, "so does a unit shard"
    assert shard["name"] == "Feature tests ${{ matrix.group }}/3", "the shard's check name"
    assert any(
        step.get("run", "").startswith("make test-feature-ci GROUP=${{ matrix.group }}")
        for step in steps_of(workflow, SHARD_JOB)
    ), "a shard runs its group"


@pytest.mark.spec(
    "rp-developer-checks",
    "A test cannot hang the checks",
    "a feature test on a slow nightly runner",
)
def test_only_the_nightly_feature_lane_gives_a_test_longer_than_pytest_ini() -> None:
    def limited(lane: str, ci: str) -> bool:
        printed = subprocess.run(
            ["make", "-n", "--no-print-directory", lane, "GROUP=1", "PYTEST_N=2", f"CI={ci}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return "--timeout=300" in printed

    assert limited("test-feature-ci", "true"), "the nightly feature lane allows 300 s"
    assert not limited("test-feature-ci", ""), "the same lane run locally keeps 120 s"
    assert not limited("test-unit-ci", "true"), "the unit lane keeps 120 s"
    assert not limited("test-generator", "true"), "the generator lane keeps 120 s"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a failing lint in CI",
    confidence="medium",
)
def test_a_shard_uploads_its_coverage_and_results_even_when_it_fails() -> None:
    upload = next(
        step
        for step in steps_of(load_workflow("nightly.yaml"), SHARD_JOB)
        if "upload-artifact" in step.get("uses", "")
    )

    assert upload["if"] == "always()", "a failed shard still uploads"
    assert upload["with"]["name"] == "feature-shard-${{ matrix.group }}", "the artifact name"
    assert upload["with"]["include-hidden-files"] is True, ".coverage.* is a hidden file"
    assert ".coverage.feature.${{ matrix.group }}" in upload["with"]["path"], "coverage is uploaded"
    assert "test-results-feature-${{ matrix.group }}.xml" in upload["with"]["path"], (
        "so are results"
    )


@pytest.mark.parametrize("file", ["nightly.yaml"])
def test_a_feature_shard_uploads_the_coverage_file_the_lane_writes(file: str) -> None:
    """W2: the artifact path and the make target's COVERAGE_FILE must name the same file."""
    printed = subprocess.run(
        ["make", "-n", "--no-print-directory", "test-feature-ci", "GROUP=2"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    written = re.search(r"COVERAGE_FILE=(\S+)", printed)
    upload = next(
        step
        for step in steps_of(load_workflow(file), SHARD_JOB)
        if "upload-artifact" in step.get("uses", "") and "coverage" in step["with"]["path"]
    )
    uploaded = upload["with"]["path"].replace("${{ matrix.group }}", "2").split()

    assert written, "make -n shows no COVERAGE_FILE"
    assert written[1] == ".coverage.feature.2", "the lane writes .coverage.feature.<group>"
    assert written[1] in uploaded, f"{file}: the shard uploads {uploaded}"


def test_the_combine_job_waits_for_the_shards_and_checks_the_floor_once() -> None:
    workflow = load_workflow("nightly.yaml")
    combine = workflow["jobs"][COMBINE_JOB]
    download = next(
        step
        for step in steps_of(workflow, COMBINE_JOB)
        if "download-artifact" in step.get("uses", "")
    )

    assert combine["needs"] in ([SHARD_JOB], SHARD_JOB), "it must wait for the shards"
    assert combine["name"] == "Feature tests (coverage floor)", "the combine job's check name"
    assert combine["timeout-minutes"] == 15, "the combine job stops after 15 minutes"
    assert download["with"] == {"pattern": "feature-shard-*", "merge-multiple": True}, (
        "it merges the shards' artifacts"
    )
    assert [s["run"] for s in steps_of(workflow, COMBINE_JOB) if "run" in s] == [
        "make coverage-combine-feature"
    ], "it combines the coverage and runs nothing else"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
)
def test_every_run_step_of_the_pr_gate_is_a_make_target() -> None:
    assert run_step_problems(load_workflow("ci.yaml")) == [], "ci.yaml runs a tool directly"


CODE_PATHS = [
    "rdf_persistence/**",
    "tests/**",
    "Makefile",
    "pyproject.toml",
    "uv.lock",
    ".github/**",
]
SPINE_GLOBS = ["openspec/**", "**/*.md"]


def paths_ignore_problems(ignored: list[str]) -> list[str]:
    """What is wrong with the PR gate's `paths-ignore`: a spine glob missing, a code path ignored."""
    problems = [f"paths-ignore lacks {glob}" for glob in SPINE_GLOBS if glob not in ignored]
    problems += [
        f"paths-ignore holds the code path {path}" for path in CODE_PATHS if path in ignored
    ]
    return problems


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a PR that changes the spine and the code",
)
@pytest.mark.parametrize(
    ("ignored", "expected"),
    [
        (["docs/**", "openspec/**", "**/*.md"], []),
        (["docs/**", "**/*.md"], ["paths-ignore lacks openspec/**"]),  # TC 1.5-a
        (
            ["openspec/**", "**/*.md", "tests/**"],
            ["paths-ignore holds the code path tests/**"],  # TC 1.5-b
        ),
    ],
    ids=["the spine and Markdown", "no spine glob", "a code path"],
)
def test_the_pr_gate_ignores_the_spine_and_never_code(ignored, expected) -> None:
    assert paths_ignore_problems(ignored) == expected, "paths-ignore: the spine yes, code no"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a PR that changes only the spine",
)
def test_ci_yaml_does_not_run_for_a_spine_only_pull_request() -> None:  # TC 1.5-a
    for event, trigger in load_workflow("ci.yaml")[True].items():
        assert paths_ignore_problems(trigger["paths-ignore"]) == [], f"ci.yaml {event} paths-ignore"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a PR that changes only the spine",
)
@pytest.mark.parametrize("event", ["push", "pull_request"])
def test_docs_yaml_runs_on_the_spine_and_checks_it(event: str) -> None:  # TC 1.5-c
    workflow = load_workflow("docs.yaml")

    assert "openspec/**" in workflow[True][event]["paths"], (
        f"docs.yaml {event} must watch the spine"
    )
    assert any(step.get("run") == "make check-spec" for step in steps_of(workflow, "docs")), (
        "docs.yaml must run make check-spec"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
@pytest.mark.parametrize("target", ["test-feature-ci", "coverage-combine-feature"])
def test_each_feature_make_target_the_pr_gate_calls_exists(target: str) -> None:
    runs = " ".join(
        step["run"]
        for job in load_workflow("nightly.yaml")["jobs"].values()
        for step in job["steps"]
        if "run" in step
    )

    assert f"make {target}" in runs, f"nightly.yaml does not call {target}"
    assert re.search(rf"^{target}:", MAKEFILE, re.MULTILINE), f"the Makefile has no {target}"


RESTORE = "actions/cache/restore"
SAVE = "actions/cache/save"
DURATIONS_KEY = "test-durations-${{ github.run_id }}"
DURATIONS_JOB = "durations"
DURATIONS_NEEDS = ["unit-shard", "feature-shard", "test-generator"]


def uses_of(step: dict, action: str) -> bool:
    return step.get("uses", "").startswith(action)


def is_sharded(job: dict) -> bool:
    return "group" in job.get("strategy", {}).get("matrix", {})


def restore_problems(workflow: dict) -> list[str]:
    """The sharded jobs (a `matrix.group`) that do not restore the durations before their make step."""
    problems = []
    for name, job in workflow["jobs"].items():
        if not is_sharded(job):
            continue
        steps = job["steps"]
        restores = [i for i, step in enumerate(steps) if uses_of(step, RESTORE)]
        makes = [i for i, step in enumerate(steps) if step.get("run", "").startswith("make ")]
        if not restores:
            problems.append(f"{name}: no durations restore")
        elif makes and restores[0] > makes[0]:
            problems.append(f"{name}: the restore comes after make (order)")
    return problems


def upload_problems(workflow: dict) -> list[str]:
    """The durations uploads that would be skipped when their shard fails."""
    return [
        f"{name}: the durations upload lacks `if: always()`"
        for name, job in workflow["jobs"].items()
        for step in job["steps"]
        if uses_of(step, "actions/upload-artifact")
        and step["with"]["name"].startswith("durations-")
        and step.get("if") != "always()"
    ]


def durations_job_problems(workflow: dict) -> list[str]:
    """What is wrong with the job that merges the shards' durations and saves them."""
    job = workflow["jobs"].get(DURATIONS_JOB)
    if job is None:
        return [f"no job {DURATIONS_JOB}"]
    needs = job.get("needs", [])
    needs = [needs] if isinstance(needs, str) else needs
    problems = [f"{DURATIONS_JOB} does not need {n}" for n in DURATIONS_NEEDS if n not in needs]
    if job.get("if") != "${{ !cancelled() }}":
        problems.append(f"{DURATIONS_JOB} lacks `if: !cancelled()`")
    steps = job["steps"]
    restore = next((i for i, s in enumerate(steps) if uses_of(s, RESTORE)), None)
    combine = next(
        (i for i, s in enumerate(steps) if s.get("run") == "make durations-combine"), None
    )
    if combine is None:
        problems.append(f"{DURATIONS_JOB} does not run make durations-combine")
    elif restore is None or restore > combine:
        problems.append(f"{DURATIONS_JOB}: the restore must come before the combine")
    saves = [s for s in steps if uses_of(s, SAVE)]
    if not any(s["with"].get("key") == DURATIONS_KEY for s in saves):
        problems.append(f"{DURATIONS_JOB} does not save under the run-id key")
    return problems


def a_sharded(steps: list[dict]) -> dict:
    return {"jobs": {"shard": {"strategy": {"matrix": {"group": [1]}}, "steps": steps}}}


A_RESTORE = {"uses": "actions/cache/restore@v4"}
A_MAKE = {"run": "make test-unit-ci GROUP=1"}


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "a sharded job restores the newest durations",
)
@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        ([A_RESTORE, A_MAKE], []),
        ([A_MAKE], ["shard: no durations restore"]),  # TC 1.4-a
        ([A_MAKE, A_RESTORE], ["shard: the restore comes after make (order)"]),  # TC 1.4-b
    ],
    ids=["restore first", "no restore", "restore after make"],
)
def test_a_sharded_job_restores_the_durations_before_it_runs_make(steps, expected) -> None:
    assert restore_problems(a_sharded(steps)) == expected, "restore, then make"


def an_upload(**extra) -> dict:
    return {"uses": "actions/upload-artifact@v4", "with": {"name": "durations-unit-1"}, **extra}


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "a failed shard",
)
@pytest.mark.parametrize(
    ("step", "expected"),
    [
        (an_upload(**{"if": "always()"}), []),
        (an_upload(), ["shard: the durations upload lacks `if: always()`"]),  # TC 1.4-c
    ],
    ids=["always", "only on success"],
)
def test_a_durations_upload_runs_even_when_the_shard_fails(step, expected) -> None:
    assert upload_problems(a_sharded([step])) == expected, "a failed shard still uploads"


def a_durations_job(**changes) -> dict:
    job = {
        "needs": DURATIONS_NEEDS,
        "if": "${{ !cancelled() }}",
        "steps": [
            A_RESTORE,
            {"run": "make durations-combine"},
            {"uses": "actions/cache/save@v4", "with": {"key": DURATIONS_KEY}},
        ],
        **changes,
    }
    return {"jobs": {DURATIONS_JOB: job}}


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "a failed shard",
)
@pytest.mark.parametrize(
    ("workflow", "expected"),
    [
        (a_durations_job(), []),
        (
            a_durations_job(**{"if": "success()"}),
            ["durations lacks `if: !cancelled()`"],
        ),  # TC 1.4-c
        (
            a_durations_job(needs=["unit-shard"]),
            ["durations does not need feature-shard", "durations does not need test-generator"],
        ),
        (
            a_durations_job(steps=[{"run": "make durations-combine"}, A_RESTORE]),
            [
                "durations: the restore must come before the combine",
                "durations does not save under the run-id key",
            ],
        ),
        ({"jobs": {}}, ["no job durations"]),
    ],
    ids=["complete", "no cancelled guard", "missing needs", "restore late, no save", "no job"],
)
def test_the_durations_job_merges_after_every_lane_and_saves(workflow, expected) -> None:
    assert durations_job_problems(workflow) == expected, "the durations job's shape"


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "no saved durations",
    confidence="medium",
)
@pytest.mark.parametrize("file", ["nightly.yaml", "ci.yaml"])
def test_every_sharded_job_restores_the_newest_durations_before_it_splits(file: str) -> None:
    workflow = load_workflow(file)

    assert restore_problems(workflow) == [], f"{file}: a shard splits on stale durations"
    for name, job in workflow["jobs"].items():
        for step in job["steps"]:
            if uses_of(step, RESTORE):
                assert step["with"] == {
                    "path": ".test_durations",
                    "key": DURATIONS_KEY,
                    "restore-keys": "test-durations-",
                }, f"{file}: {name} restores the wrong cache"


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "the nightly refreshes the durations",
)
def test_the_nightly_shards_every_lane_and_records_each_one() -> None:
    workflow = load_workflow("nightly.yaml")
    runs = {
        name: [s["run"] for s in job["steps"] if "run" in s]
        for name, job in workflow["jobs"].items()
    }
    sharded = sorted(name for name, job in workflow["jobs"].items() if is_sharded(job))
    unit = "make test-unit-ci GROUP=${{ matrix.group }} STORE_DURATIONS=unit-${{ matrix.group }}"
    feature = (
        "make test-feature-ci GROUP=${{ matrix.group }} STORE_DURATIONS=feature-${{ matrix.group }}"
    )

    assert sharded == ["feature-shard", "unit-shard"], "the nightly shards unit and feature"
    assert unit in runs["unit-shard"], "unit shards record"
    assert feature in runs["feature-shard"], "feature shards record"
    assert runs["feature"] == ["make coverage-combine-feature"], "the feature floor is combined"
    assert "make test-generator STORE_DURATIONS=generator" in runs["test-generator"], (
        "the generator lane records"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "Shards are balanced on durations the nightly keeps fresh",
    "the nightly refreshes the durations",
)
def test_the_nightly_uploads_the_durations_of_every_lane_and_merges_them() -> None:
    workflow = load_workflow("nightly.yaml")
    names = {
        step["with"]["name"]
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if uses_of(step, "actions/upload-artifact")
        and step["with"]["name"].startswith("durations-")
    }
    download = next(
        step
        for step in steps_of(workflow, DURATIONS_JOB)
        if uses_of(step, "actions/download-artifact")
    )

    assert names == {
        "durations-unit-${{ matrix.group }}",
        "durations-feature-${{ matrix.group }}",
        "durations-generator",
    }, "each lane uploads its durations"
    assert upload_problems(workflow) == [], "a failed shard still uploads its durations"
    assert durations_job_problems(workflow) == [], "the durations job merges and saves"
    assert download["with"] == {
        "pattern": "durations-*",
        "merge-multiple": True,
        "path": "temp/durations/",
    }, "it merges the lanes' durations"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
def test_every_run_step_of_the_nightly_is_a_make_target() -> None:
    assert run_step_problems(load_workflow("nightly.yaml")) == [], "nightly.yaml runs a tool"


@pytest.mark.spec(
    "rp-release",
    "The version lives in one file and the release matches the tag",
    "a release carries its wheel",
)
def test_the_release_build_checks_both_wheels_and_uploads_dist() -> None:  # R-13
    runs = [step.get("run", "") for step in steps_of(load_workflow("release.yaml"), "build")]
    built = next(i for i, run in enumerate(runs) if "uv build --all-packages" in run)

    for wheel in ("rdf_persistence", "rdf_persistence_test_control"):
        assert f'test -f "dist/{wheel}-${{VERSION}}-py3-none-any.whl"' in runs[built + 1], wheel
    assert "gh release upload" in runs[-1], "the build uploads"
    assert "dist/*" in runs[-1], "the build uploads dist"
