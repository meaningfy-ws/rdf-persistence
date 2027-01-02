"""Attacks on the shared checks: each must fail when it should, and run nothing it was not asked to.

Every Makefile run happens in ``tmp_path`` with a ``curl`` on PATH that stands in for the network.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import TESTS_ROOT_DIR

ROOT = TESTS_ROOT_DIR.parent
MAKEFILE = (ROOT / "Makefile").read_text(encoding="utf-8")
GATE = "The full gate runs the tier's shared checks"
RECORDS = "Architecture records are checked"
PASSED = "Full verification suite passed"


def pinned(name: str) -> str:
    found = re.search(rf"^{name}\s*=\s*(\S+)", MAKEFILE, re.MULTILINE)
    assert found, f"the Makefile does not set {name}"
    return found.group(1)


def script(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def run(cwd: Path, *command: str, curl: str = "exit 22", **env: str) -> subprocess.CompletedProcess:
    script(cwd / "fakebin/curl", curl)
    base = {k: v for k, v in os.environ.items() if not k.startswith("MAKE")}
    base |= {"UV_NO_SYNC": "1", "UV_OFFLINE": "1", "SEMGREP_ENABLE_VERSION_CHECK": "0"}
    base["PATH"] = f"{cwd / 'fakebin'}{os.pathsep}{base['PATH']}"
    return subprocess.run(
        command, cwd=cwd, env=base | env, capture_output=True, text=True, timeout=110
    )


def copy_into(tmp_path: Path, *names: str) -> None:
    for name in names:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        if (ROOT / name).is_dir():
            shutil.copytree(ROOT / name, tmp_path / name)
        else:
            shutil.copy(ROOT / name, tmp_path / name)


# --- check-all: the CHECKS and ADVISORY recipe ---------------------------------------------------


def full_gate(tmp_path: Path, failing: set[str], *args: str) -> subprocess.CompletedProcess:
    """The real recipe and variables of ``check-all`` over the fake checks a, b and c."""
    variables = re.findall(r"^(?:CHECKS|ADVISORY|JOBS)\b.*$", MAKEFILE, re.MULTILINE)
    recipe = re.search(r"^check-all: check-map.*\n((?:\t.*\n)+)", MAKEFILE, re.MULTILINE)
    if not recipe:
        pytest.fail("no check-all recipe")  # not an AssertionError: never an expected failure
    checks = "".join(
        f"{name}:\n\t@touch ran-{name}\n" + ("\t@false\n" if name in failing else "")
        for name in "abc"
    )
    (tmp_path / "Makefile").write_text(
        "\n".join([".DEFAULT_GOAL := help", *variables, "help:\n\t@echo help"])
        + f"\ncheck-all:\n{recipe.group(1)}{checks}"
    )
    return run(tmp_path, "make", "check-all", *args)


@pytest.mark.spec("rp-developer-checks", GATE)
@pytest.mark.parametrize("advisory", ["", "c"], ids=["no-advisory", "with-advisory"])
def test_a_failing_check_in_the_middle_fails_the_gate_and_the_later_ones_run(
    tmp_path: Path, advisory: str
) -> None:
    result = full_gate(tmp_path, {"b"}, "CHECKS=a b c", f"ADVISORY={advisory}")

    assert result.returncode != 0
    assert (tmp_path / "ran-c").exists(), "the check after the failing one did not run"
    assert PASSED not in result.stdout


@pytest.mark.spec("rp-developer-checks", GATE)
def test_a_failing_advisory_check_is_reported_and_does_not_block(tmp_path: Path) -> None:
    result = full_gate(tmp_path, {"c"}, "CHECKS=a b", "ADVISORY=c")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "advisory checks failed: c" in result.stdout


@pytest.mark.xfail(  # #1235
    strict=True,
    raises=AssertionError,
    reason="under the floor, architecture-records-adoption D-40, #1235: an empty CHECKS passes",
)
@pytest.mark.spec("rp-developer-checks", GATE)
def test_a_gate_with_no_check_at_all_does_not_pass(tmp_path: Path) -> None:
    result = full_gate(tmp_path, set(), "CHECKS=")

    assert result.returncode != 0, f"nothing was checked, yet: {result.stdout}"


# --- hostile make variables ----------------------------------------------------------------------


UNQUOTED = pytest.mark.xfail(  # #1235
    strict=True,
    raises=AssertionError,
    reason="under the floor, architecture-records-adoption D-40, #1235: variables reach the shell unquoted",
)


@pytest.mark.spec(none="tooling")
@pytest.mark.parametrize(
    ("target", "variable", "value"),
    [
        ("check-integrity", "BASE", "develop; touch pwned"),
        pytest.param("check-fit", "CHANGE", "x; touch pwned", marks=UNQUOTED),
        pytest.param("records-flip", "CHANGE", "$$(touch pwned)", marks=UNQUOTED),
    ],
)
def test_a_hostile_variable_is_not_run_by_the_shell(
    tmp_path: Path, target: str, variable: str, value: str
) -> None:
    copy_into(tmp_path, "Makefile", "test-targets.mk")

    run(tmp_path, "make", target, **{variable: value})

    assert not (tmp_path / "pwned").exists(), f"make {target} ran the text of {variable}"


# --- the fetched rules and tools -----------------------------------------------------------------


@pytest.mark.spec("rp-developer-checks", RECORDS)
@pytest.mark.parametrize("stale", [False, True], ids=["nothing-fetched", "older-rules"])
def test_a_failed_download_of_the_rules_fails_the_check(tmp_path: Path, stale: bool) -> None:
    copy_into(tmp_path, "Makefile", "test-targets.mk")
    if stale:
        (tmp_path / ".quality").mkdir()
        (tmp_path / ".quality/.version").write_text("v0.0.0\n")

    result = run(tmp_path, "make", "check-records")

    assert result.returncode != 0
    assert "cannot download skillery" in result.stdout
    assert "records pass" not in result.stdout


@pytest.mark.spec(none="tooling")
def test_a_tool_with_a_wrong_checksum_is_removed_and_fails(tmp_path: Path) -> None:
    lock = "scripts/quality/semgrep.lock"
    copy_into(tmp_path, "Makefile", "test-targets.mk", "scripts/quality/tools.sha256", lock)
    (tmp_path / ".quality").mkdir()
    (tmp_path / ".quality/.version").write_text(pinned("QUALITY_VERSION") + "\n")
    script(tmp_path / ".quality/venv/bin/semgrep", f"echo {pinned('SEMGREP_VERSION')}")
    shutil.copy(tmp_path / lock, tmp_path / ".quality/venv/semgrep.lock")
    planted = 'while [ "$1" != -o ]; do shift; done; printf "#!/bin/sh\\n" > "$2"'

    result = run(tmp_path, "make", "quality-tools", curl=planted)

    assert result.returncode != 0
    assert "checksum mismatch" in result.stdout, result.stdout + result.stderr
    assert not list((tmp_path / ".quality/bin").iterdir()), "the unverified binary stayed"


# --- the Semgrep gate on the packages ------------------------------------------------------------

QUERY = "def q(iri):\n    return {}\n"
F_STRING = 'f"SELECT ?p WHERE {{ <{iri}> ?p ?o }}"'
SEEN = {
    "rdf_persistence/f_string.py": QUERY.format(F_STRING),
    "rdf_persistence/with a space.py": QUERY.format('"DROP GRAPH <%s>" % iri'),
    "test-control/nested/deep.py": QUERY.format(F_STRING),
}
MISSED = {
    "delete-where-concatenated": '"DELETE WHERE { <" + iri + "> ?p ?o }"',
    "ask-format": '"ASK {{ <{}> ?p ?o }}".format(iri)',
    "delete-data-f-string": 'f"DELETE DATA {{ <{iri}> a <urn:T> }}"',
}
BARE = {"rdf_persistence/silenced.py": QUERY.format(F_STRING + "  # nosemgrep")}


def planted_tree(tmp_path: Path, planted: dict[str, str]) -> None:
    """A tree that holds only the planted files and what the Semgrep gate reads."""
    quality = ROOT / ".quality"
    fetched = quality / ".version"
    if not (
        (quality / "venv/bin/semgrep").exists()
        and (quality / "external").is_dir()
        and fetched.exists()
        and fetched.read_text().strip() == pinned("QUALITY_VERSION")
    ):
        pytest.skip("the shared check tools are not fetched: make quality-tools")
    copy_into(
        tmp_path,
        "Makefile",
        "test-targets.mk",
        ".semgrepignore",
        "scripts/quality/external_sources.py",
        "scripts/quality/tools.sha256",
        "scripts/quality/semgrep.lock",
    )
    (tmp_path / ".quality").symlink_to(quality)
    for folder in ("rdf_persistence", "rdf_persistence_generation", "test-control", "tests"):
        (tmp_path / folder).mkdir()
    for name, text in planted.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)


def semgrep_gate(tmp_path: Path, planted: dict[str, str]) -> subprocess.CompletedProcess:
    """``make check-semgrep`` over the planted tree."""
    planted_tree(tmp_path, planted)
    return run(tmp_path, "make", "check-semgrep")


@pytest.mark.slow
@pytest.mark.spec("rp-developer-checks", GATE, "the packages gate and the tests report")
def test_a_planted_sparql_injection_fails_the_gate(tmp_path: Path) -> None:
    result = semgrep_gate(tmp_path, SEEN)

    assert result.returncode != 0
    unseen = [name for name in SEEN if name not in result.stdout]
    assert not unseen, f"not reported: {unseen}\n{result.stdout}{result.stderr}"


@pytest.mark.slow
@pytest.mark.xfail(  # #1235
    strict=True,
    raises=AssertionError,
    reason="under the floor, architecture-records-adoption D-40, #1235: the SPARQL rule misses this form",
)
@pytest.mark.parametrize("expression", MISSED.values(), ids=MISSED.keys())
@pytest.mark.spec("rp-developer-checks", GATE, "the packages gate and the tests report")
def test_a_query_form_the_rule_misses_fails_the_gate(tmp_path: Path, expression: str) -> None:
    """One form per file, so no other match can widen the rule's range over it."""
    name = "rdf_persistence/planted.py"
    source = QUERY.format(expression)
    compile(source, name, "exec")
    planted_tree(tmp_path, {name: source})

    result = run(
        tmp_path,
        str(ROOT / ".quality/venv/bin/semgrep"),
        *("scan", "--metrics=off", "--json", "--error"),
        *("--config", ".quality/semgrep/rules", "rdf_persistence"),
    )

    # pytest.fail is no AssertionError: a broken run stays a failure, not the expected one.
    if result.returncode not in (0, 1):
        pytest.fail(f"semgrep did not run: {result.returncode} {result.stderr}")
    report = json.loads(result.stdout)
    if report["errors"] or name not in report["paths"]["scanned"]:
        pytest.fail(f"semgrep did not scan {name}: {report['errors']}")
    assert result.returncode == 1, f"no finding for {expression}"


@pytest.mark.slow
@pytest.mark.spec("rp-developer-checks", GATE, "the packages gate and the tests report")
def test_a_suppression_without_a_reason_fails_the_gate(tmp_path: Path) -> None:
    result = semgrep_gate(tmp_path, BARE)

    assert result.returncode != 0
    assert "rdf_persistence/silenced.py" in result.stdout, result.stdout + result.stderr


# --- the file layout -----------------------------------------------------------------------------


@pytest.mark.spec("rp-developer-checks", GATE)
@pytest.mark.parametrize(
    ("banned", "passes"),
    [
        ("examples/toy-library/.venv/lib/utils.py", True),
        ("rdf_persistence/utils.py", False),
    ],
    ids=["example-venv", "package"],
)
def test_a_banned_file_name_fails_the_layout_check_outside_an_example_venv(
    tmp_path: Path, banned: str, passes: bool
) -> None:
    required = ("rdf_persistence/__init__.py", "tests/conftest.py", "ruff.toml", ".importlinter")
    planted_tree(tmp_path, dict.fromkeys((*required, banned), ""))
    copy_into(tmp_path, ".ls-lint.yml")

    result = run(tmp_path, "make", "check-layout")

    assert (result.returncode == 0) is passes, result.stdout + result.stderr
    assert passes or "utils.py" in result.stdout + result.stderr


# --- the record checks ---------------------------------------------------------------------------


@pytest.mark.spec("rp-developer-checks", RECORDS)
def test_a_present_record_naming_a_missing_file_fails(tmp_path: Path) -> None:
    schema = ROOT / ".quality/architecture-records/records.yaml"
    if not schema.exists():
        pytest.skip("the record schema is not fetched: make quality-fetch")
    copy_into(tmp_path, "architecture", "openspec/changes")
    table = tmp_path / "architecture/modules/architecture/examples/components.csv"
    text, count = re.subn(
        r"^(C-1,[^,]*),(?:draft|present),,",
        r"\1,present,no/such/file.py,",
        table.read_text(),
        flags=re.M,
    )
    assert count == 1, "components.csv has no row C-1 with an empty realised_by"
    table.write_text(text)

    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/quality/check_records.py")]
        + ["architecture", str(schema), "openspec/changes"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert "no/such/file.py" in result.stdout + result.stderr


@pytest.mark.spec("rp-developer-checks", RECORDS)
@pytest.mark.parametrize("reader", ["", "Somebody Else"], ids=["empty", "unlisted"])
def test_only_a_listed_person_records_a_reading(tmp_path: Path, reader: str) -> None:
    copy_into(tmp_path, "architecture")
    read_back = tmp_path / "read-back.txt"

    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/quality/check_page.py")]
        + ["architecture", str(read_back), "--record", reader],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0, result.stdout
    assert not read_back.exists(), "a reading was recorded"


# --- check_style.py and check_port_contracts.py --------------------------------------------------

SETUP = '[[gate]]\noutcome = "setup"\nto = "{}"\n'


def check_style(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/quality/check_style.py"), str(root)],
        capture_output=True,
        text=True,
    )


def styled(tmp_path: Path, record: str, table: str | None) -> subprocess.CompletedProcess:
    (tmp_path / "development-style.toml").write_text(record)
    if table is not None:
        (tmp_path / "scripts/quality").mkdir(parents=True)
        (tmp_path / "scripts/quality/style-gate.tsv").write_text(table)
    return check_style(tmp_path)


@pytest.mark.spec(none="tooling")
@pytest.mark.parametrize(
    ("record", "table", "code"),
    [
        ('style = "engineered"\n' + SETUP.format("engineered"), None, 2),
        ('style = "engineered"\n' + SETUP.format("engineered"), "low-code harden low-code\n", 2),
        ("style = \n", "", 2),
        ('style = "low-code"\n' + SETUP.format("low-code"), "", 1),
        ('style = "anything"\n' + SETUP.format("anything"), "", 1),
    ],
    ids=["no-table", "spaces-for-tabs", "bad-toml", "empty-table", "unknown-style"],
)
def test_a_broken_style_record_or_table_does_not_pass(
    tmp_path: Path, record: str, table: str | None, code: int
) -> None:
    result = styled(tmp_path, record, table)

    assert result.returncode == code, result.stdout + result.stderr


@pytest.mark.spec(none="tooling")
def test_an_import_of_the_prototype_is_found_in_a_file_with_a_space(tmp_path: Path) -> None:
    (tmp_path / "prototype").mkdir()
    (tmp_path / "a file.py").write_text("import os, prototype.spike\n")

    result = check_style(tmp_path)

    assert result.returncode == 1
    assert "a file.py: import" in result.stdout


@pytest.mark.xfail(  # #1235
    strict=True,
    raises=AssertionError,
    reason="under the floor, architecture-records-adoption D-40, #1235: a missing root passes",
)
@pytest.mark.spec(none="tooling")
def test_a_root_that_does_not_exist_is_not_clean(tmp_path: Path) -> None:
    result = check_style(tmp_path / "no-such-folder")

    if result.returncode not in (0, 2):
        pytest.fail(f"check_style did not run: {result.stderr}")
    assert result.returncode == 2, "exit 0 for a folder that cannot be read"


PORT = """from abc import ABC, abstractmethod


class Outer:
    class StoreABC(ABC):
        @abstractmethod
        async def get(self):
            \"\"\"Get.

            Raises:
                Missing: when unknown.
            \"\"\"


class Memory(Outer.StoreABC):
    pass
"""


@pytest.mark.spec(none="tooling")
@pytest.mark.parametrize(
    ("source", "tests", "code", "named"),
    [
        (PORT, "", 1, "StoreABC: no StoreContract"),
        (PORT, "class StoreContract:\n    pass\n", 1, "no pytest.raises(Missing)"),
        (PORT, "class StoreContract:\n    pass\n", 1, "Memory: no TestMemory"),
        ("def broken(:\n", "", 2, "cannot parse"),
        (None, "", 2, "cannot read"),
    ],
    ids=["no-contract", "async-raises", "nested-no-test", "syntax-error", "no-package"],
)
def test_a_port_without_its_proof_does_not_pass(
    tmp_path: Path, source: str | None, tests: str, code: int, named: str
) -> None:
    if source is not None:
        (tmp_path / "package/adapters").mkdir(parents=True)
        (tmp_path / "package/adapters/store.py").write_text(source)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/contract.py").write_text(tests)

    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/quality/check_port_contracts.py"), "package", "tests"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )

    assert result.returncode == code, result.stdout + result.stderr
    assert named in result.stdout + result.stderr
