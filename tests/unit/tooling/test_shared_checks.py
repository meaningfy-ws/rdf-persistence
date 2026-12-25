"""The tier's shared checks, read from the commands make lists for them (nothing is run)."""

import os
import shlex
import subprocess

import pytest

from tests.conftest import TESTS_ROOT_DIR

PACKAGES = {"rdf_persistence", "rdf_persistence_generation", "test-control"}
TESTS = str(TESTS_ROOT_DIR)
FAILING_SETS = ("semgrep/rules", "semgrep/suppressions")
SEPARATORS = {";", "&&", "||"}


def commands_of(target: str) -> list[list[str]]:
    """The words of each simple command ``make -n <target>`` lists."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("MAKE")}
    listed = subprocess.run(
        ["make", "-n", "--no-print-directory", target],
        cwd=TESTS_ROOT_DIR.parent,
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


@pytest.mark.spec("rp-developer-checks", "the packages gate and the tests report")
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
