"""The PR generator workflow runs the generator's shards on the paths that feed it (D-5, DEC-7, DEC-8)."""

import json
import re
import subprocess

import pytest
import yaml

from tests.conftest import TESTS_ROOT_DIR

pytestmark = pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
)

ROOT = TESTS_ROOT_DIR.parent
WORKFLOW = yaml.safe_load(
    (ROOT / ".github" / "workflows" / "generator.yaml").read_text(encoding="utf-8")
)
MAKEFILE = (ROOT / "Makefile").read_text(encoding="utf-8")
# The library's and the generator's own manifests; those under tests/fixtures belong to a fixture model.
OWN_MANIFEST_ROOTS = ("rdf_persistence/", "rdf_persistence_generation/")


def covers(patterns: list[str], path: str) -> bool:
    """Whether a GitHub `paths:` pattern matches ``path``: `**` crosses folders, `*` does not."""
    for pattern in patterns:
        regex = re.escape(pattern).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
        if re.fullmatch(regex, path):
            return True
    return False


def _trigger() -> dict:
    # YAML 1.1 reads the key `on` as True.
    return WORKFLOW.get("on", WORKFLOW.get(True))


def _manifest_inputs() -> set[str]:
    tracked = subprocess.run(
        ["git", "ls-files", "*rp-manifest.json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    inputs: set[str] = set()
    for manifest in tracked:
        if manifest.startswith(OWN_MANIFEST_ROOTS):
            data = json.loads((ROOT / manifest).read_text(encoding="utf-8"))
            inputs.update(item["path"] for item in data["inputs"])
    return inputs


def _steps() -> list[dict]:
    return [step for job in WORKFLOW["jobs"].values() for step in job["steps"]]


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    confidence="medium",
)
def test_the_matcher_lets_double_star_cross_folders_and_single_star_stay_in_one() -> None:
    assert covers(["a/**"], "a/b/c.py"), "** must cross folders"
    assert not covers(["a/*"], "a/b/c.py"), "* must stay in one folder"
    assert not covers(["a/**"], "other/a/b.py"), "a pattern is anchored at the root"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a PR that changes the generator",
)
def test_a_pull_request_into_develop_runs_it() -> None:
    assert _trigger()["pull_request"]["branches"] == ["develop"], "it must run on PRs into develop"
    assert set(_trigger()) == {"pull_request"}, "it runs on pull requests only"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a PR that changes the generator",
)
def test_its_paths_cover_every_input_of_the_generator_manifests() -> None:
    patterns = _trigger()["pull_request"]["paths"]
    inputs = _manifest_inputs()

    assert inputs, "no manifest input found: the check would pass for nothing"
    missing = sorted(path for path in inputs if not covers(patterns, path))
    assert not missing, f"inputs outside the workflow's paths: {missing[:5]}"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a PR runs no unit or generator tests",
    confidence="medium",
)
def test_its_paths_name_the_generator_tests_and_the_files_that_shape_a_lane() -> None:
    patterns = _trigger()["pull_request"]["paths"]
    wanted = ["tests/generator/unit/x.py", "uv.lock", "pyproject.toml", "Makefile", "pytest.ini"]

    assert [p for p in wanted if not covers(patterns, p)] == [], "a lane input is not watched"
    assert not covers(patterns, "docs/index.adoc"), "a docs change must not run the generator"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a generator change",
)
def test_the_matrix_lists_every_group_of_the_makefile_splits() -> None:
    found = re.search(r"^GENERATOR_SPLITS\s*=\s*(\d+)", MAKEFILE, re.MULTILINE)
    assert found, "the Makefile must set GENERATOR_SPLITS"
    splits = int(found.group(1))
    groups = [
        job["strategy"]["matrix"]["group"] for job in WORKFLOW["jobs"].values() if "strategy" in job
    ]

    assert groups == [list(range(1, splits + 1))], f"the matrix must list 1..{splits}"


def test_every_run_step_calls_a_make_target_only() -> None:
    runs = [step["run"].strip() for step in _steps() if "run" in step]

    assert runs, "the workflow runs nothing"
    assert [r for r in runs if not r.startswith("make ")] == [], "a run step is not a make target"


@pytest.mark.parametrize("target", ["test-generator-ci", "coverage-combine-generator"])
def test_each_make_target_it_calls_exists(target: str) -> None:
    runs = " ".join(step["run"] for step in _steps() if "run" in step)

    assert f"make {target}" in runs, f"the workflow does not call {target}"
    assert re.search(rf"^{target}:", MAKEFILE, re.MULTILINE), f"the Makefile has no {target}"


@pytest.mark.spec(
    "rp-developer-checks",
    "CI runs the static checks and the tests in parallel jobs, without containers",
    "a generator change",
)
def test_the_combine_job_waits_for_the_shards_and_merges_their_artifacts() -> None:
    jobs = WORKFLOW["jobs"]
    shard = next(name for name, job in jobs.items() if "strategy" in job)
    combine = next(job for name, job in jobs.items() if name != shard)
    download = next(
        step for step in combine["steps"] if "download-artifact" in step.get("uses", "")
    )

    assert combine["needs"] == [shard] or combine["needs"] == shard, "it must wait for the shards"
    assert download["with"] == {"pattern": "generator-shard-*", "merge-multiple": True}, (
        "it merges the shards"
    )
    assert jobs[shard]["timeout-minutes"] == 30, "a shard stops after 30 minutes (D-5)"
    assert combine["timeout-minutes"] == 15, "the combine job stops after 15 minutes (D-5)"
