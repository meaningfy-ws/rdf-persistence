"""The tier's shared checks, read from the commands make lists for them and from the CI workflow."""

import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tests.conftest import TESTS_ROOT_DIR

ROOT = TESTS_ROOT_DIR.parent
# What scripts/quality/check_profile.py reads.
PROFILE_INPUTS = (
    "Makefile",
    "quality-profile.toml",
    "scripts/quality/assurance-tiers.tsv",
    "scripts/quality/assurance-limits.tsv",
    "mypy.ini",
    ".coveragerc",
    ".importlinter",
)
TYPE_CHECKS = (
    "typecheck-generated",
    "typecheck-ts",
    "typecheck-openapi-ts",
    "typecheck-client",
    "typecheck-web",
)
GATE = "The full gate runs the tier's shared checks"
PACKAGES = {"rdf_persistence", "rdf_persistence_generation", "test-control"}
TESTS = str(TESTS_ROOT_DIR)
FAILING_SETS = ("semgrep/rules", "semgrep/suppressions")
SEPARATORS = {";", "&&", "||"}


def commands_of(target: str) -> list[list[str]]:
    """The words of each simple command ``make -n <target>`` lists."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("MAKE")}
    # A listing still expands $(shell uv run ...): it must neither sync nor reach the network.
    env |= {"UV_NO_SYNC": "1", "UV_OFFLINE": "1"}
    listed = subprocess.run(
        ["make", "-n", "--no-print-directory", target],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.replace("\\\n", " ")
    commands: list[list[str]] = []
    for line in listed.splitlines():
        lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        commands.append([])
        for word in lexer:  # a quoted `;` stays inside its word
            if word in SEPARATORS:
                commands.append([])
            else:
                commands[-1].append(word)
    return commands


@pytest.mark.spec("rp-developer-checks", GATE, "the packages gate and the tests report")
def test_the_packages_gate_and_the_tests_report() -> None:
    scans = [words for words in commands_of("check-semgrep") if "scan" in words]

    for rule_set in FAILING_SETS:
        gated = {
            word
            for words in scans
            if "--error" in words and any(w.endswith(rule_set) for w in words)
            for word in words
        }
        assert gated >= PACKAGES, f"{rule_set} does not fail on {PACKAGES - gated}"
    of_tests = [words for words in scans if TESTS in words]
    assert of_tests, "no command scans tests/"
    assert not [w for w in of_tests if "--error" in w], "a scan of tests/ fails on a finding"


@pytest.mark.spec("rp-developer-checks", GATE, "the full gate keeps the type checks")
def test_the_full_gate_keeps_the_type_checks() -> None:
    listed = commands_of("check-all")

    for target in TYPE_CHECKS:
        checkers = [words for words in commands_of(target) if {"tsc", "mypy"} & set(words)]
        assert checkers, f"{target} lists no type checker"
        assert all(words in listed for words in checkers), f"check-all leaves {target} out"


@pytest.mark.spec(
    "rp-developer-checks", "Architecture records are checked", "the full gate reads the records"
)
def test_the_full_gate_reads_the_records() -> None:
    words = {word for command in commands_of("check-all") for word in command}

    for script in ("scripts/quality/check_records.py", "scripts/quality/check_page.py"):
        assert script in words, f"check-all does not run {script}"


@pytest.mark.spec("rp-developer-checks", GATE, "an enforced check removed from the gate")
@pytest.mark.parametrize(
    ("removed", "code", "named"),
    [("", 0, ""), ("check-records", 1, "check-records is enforced")],
    ids=["as-written", "without-check-records"],
)
def test_an_enforced_check_removed_from_the_gate(
    tmp_path: Path, removed: str, code: int, named: str
) -> None:
    for name in PROFILE_INPUTS:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    if removed:
        makefile = tmp_path / "Makefile"
        text, count = re.subn(
            rf"^(CHECKS = .*?) {removed}\b", r"\1", makefile.read_text(), flags=re.MULTILINE
        )
        assert count == 1, f"CHECKS does not list {removed}"
        makefile.write_text(text)

    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/quality/check_profile.py"), str(tmp_path)],
        capture_output=True,
        text=True,
    )

    assert result.returncode == code, result.stdout + result.stderr
    assert named in result.stdout, f"the finding does not name {removed}"


@pytest.mark.spec(none="tooling")
@pytest.mark.parametrize(
    ("added", "code"),
    [
        ("", 0),
        ("\ncheck-makefile: export SOME_SETTING = 1\n", 0),
        ("\nlint:\n\t@ true\n", 2),
    ],
    ids=["as-written", "a-target-specific-variable", "a-target-defined-twice"],
)
def test_a_makefile_that_defines_a_target_twice_fails(
    tmp_path: Path, added: str, code: int
) -> None:
    shutil.copy(ROOT / "test-targets.mk", tmp_path)
    (tmp_path / "Makefile").write_text((ROOT / "Makefile").read_text() + added)
    env = {k: v for k, v in os.environ.items() if not k.startswith("MAKE")}
    env |= {"UV_NO_SYNC": "1", "UV_OFFLINE": "1"}

    # checkmake is a download, so it is left out: only the repository's own step is under test.
    result = subprocess.run(
        ["make", "-o", "quality-tools", "CHECKMAKE=true", "check-makefile"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == code, result.stdout + result.stderr
    assert ("for target 'lint'" in result.stdout) == bool(code), "the finding names the target"


@pytest.mark.spec("rp-developer-checks", "CI runs the record checks", "the artefacts job")
def test_the_artefacts_job_checks_against_the_base_branch_with_the_full_history() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yaml").read_text(encoding="utf-8"))
    job = workflow["jobs"].get("artefacts")
    assert job, "ci.yaml has no job artefacts"
    checkout = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout"))
    runs = [step["run"] for step in job["steps"] if "run" in step]

    assert runs == ["make install-checks", "make check-artefacts"], f"the job runs {runs}"
    assert job["env"]["BASE"] == "origin/${{ github.base_ref }}", "not against the base branch"
    assert job["env"]["UV_NO_SYNC"] == "1", "uv run would sync every group"
    assert checkout["with"]["fetch-depth"] == 0, "the merge base needs the full history"
