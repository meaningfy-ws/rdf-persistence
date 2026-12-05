"""The PR gate's workflow shards the feature tests and combines their coverage once (D-3, DEC-3)."""

import re

import pytest
import yaml

from tests.conftest import TESTS_ROOT_DIR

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


def test_ci_yaml_shards_the_feature_tests_by_the_makefile_splits() -> None:  # TC 1.3-a
    workflow = load_workflow("ci.yaml")

    assert shard_matrix_problems(workflow, makefile_number("FEATURE_SPLITS")) == [], (
        "ci.yaml must shard the feature tests"
    )
    shard = workflow["jobs"][SHARD_JOB]
    assert shard["strategy"]["fail-fast"] is False, "a failing shard must not cancel the others"
    assert shard["timeout-minutes"] == 30, "a shard stops after 30 minutes"
    assert shard["name"] == "Feature tests ${{ matrix.group }}/3", "the shard's check name"
    assert any(
        step.get("run") == "make test-feature-ci GROUP=${{ matrix.group }}"
        for step in steps_of(workflow, SHARD_JOB)
    ), "a shard runs its group"


def test_a_shard_uploads_its_coverage_and_results_even_when_it_fails() -> None:
    upload = next(
        step
        for step in steps_of(load_workflow("ci.yaml"), SHARD_JOB)
        if "upload-artifact" in step.get("uses", "")
    )

    assert upload["if"] == "always()", "a failed shard still uploads"
    assert upload["with"]["name"] == "feature-shard-${{ matrix.group }}", "the artifact name"
    assert upload["with"]["include-hidden-files"] is True, ".coverage.* is a hidden file"
    assert ".coverage.feature.${{ matrix.group }}" in upload["with"]["path"], "coverage is uploaded"
    assert "test-results-feature-${{ matrix.group }}.xml" in upload["with"]["path"], (
        "so are results"
    )


def test_the_combine_job_waits_for_the_shards_and_checks_the_floor_once() -> None:
    workflow = load_workflow("ci.yaml")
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


def test_ci_yaml_does_not_run_for_a_spine_only_pull_request() -> None:  # TC 1.5-a
    for event, trigger in load_workflow("ci.yaml")[True].items():
        assert paths_ignore_problems(trigger["paths-ignore"]) == [], f"ci.yaml {event} paths-ignore"


@pytest.mark.parametrize("event", ["push", "pull_request"])
def test_docs_yaml_runs_on_the_spine_and_checks_it(event: str) -> None:  # TC 1.5-c
    workflow = load_workflow("docs.yaml")

    assert "openspec/**" in workflow[True][event]["paths"], (
        f"docs.yaml {event} must watch the spine"
    )
    assert any(step.get("run") == "make check-spec" for step in steps_of(workflow, "docs")), (
        "docs.yaml must run make check-spec"
    )


@pytest.mark.parametrize("target", ["test-feature-ci", "coverage-combine-feature"])
def test_each_feature_make_target_the_pr_gate_calls_exists(target: str) -> None:
    runs = " ".join(
        step["run"]
        for job in load_workflow("ci.yaml")["jobs"].values()
        for step in job["steps"]
        if "run" in step
    )

    assert f"make {target}" in runs, f"ci.yaml does not call {target}"
    assert re.search(rf"^{target}:", MAKEFILE, re.MULTILINE), f"the Makefile has no {target}"
