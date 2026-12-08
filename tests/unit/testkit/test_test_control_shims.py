"""The old test-control paths are shims for one release (robustness-at-run-time D-7, DD-9; TC-3.2a to c)."""

import importlib
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

import rdf_persistence

pytestmark = pytest.mark.spec(
    "rp-testkit",
    "The test-control tools are their own distribution",
    "the old name during the deprecation release",
)

MODULES = ("run_queue", "selection_data", "changed_tests", "wide_run")
OLD = "rdf_persistence.testkit"
NEW = "rdf_persistence_test_control"
WIDE_RUN_MESSAGE = (
    "301 tests on one process outside make. Narrow to one test file, or run make test-changed; "
    "RP_WIDE_RUN=1 runs it anyway."
)


def _public_names(module: ModuleType) -> list[str]:
    return list(
        getattr(module, "__all__", None) or [n for n in vars(module) if not n.startswith("_")]
    )


def _import_fresh(monkeypatch: pytest.MonkeyPatch, name: str) -> ModuleType:
    monkeypatch.delitem(sys.modules, f"{OLD}.{name}", raising=False)
    # the import statement itself, so no importlib frame stands between the shim and this file
    return __import__(f"{OLD}.{name}", fromlist=["*"])


@pytest.mark.parametrize("name", MODULES)
def test_the_old_name_warns_and_re_exports_the_new_module(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    message = (
        f"rdf_persistence.testkit.{name} moved to {NEW}.{name} "
        f"(distribution rdf-persistence-test-control); this path goes in the next minor release"
    )

    with pytest.warns(FutureWarning) as seen:
        old = _import_fresh(monkeypatch, name)

    new = importlib.import_module(f"{NEW}.{name}")
    moved = [w for w in seen if str(w.message) == message]
    assert len(moved) == 1, (
        f"one FutureWarning with the documented text, got {[str(w.message) for w in seen]}"
    )
    assert moved[0].filename == __file__, (
        f"the warning points at the importer, not the shim: {moved[0].filename}"
    )
    names = _public_names(new)
    assert names, "the new module has public names to re-export"
    assert all(getattr(old, n) is getattr(new, n) for n in names), (
        "each public name is the new module's object"
    )


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("run_queue", ["--workers"]),
        ("selection_data", ["check"]),
        ("changed_tests", []),
    ],
)
def test_the_old_name_run_by_name_behaves_as_the_new_one(
    tmp_path: Path, name: str, args: list[str]
) -> None:
    def run(module: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-m", module, *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    old, new = run(f"{OLD}.{name}"), run(f"{NEW}.{name}")

    assert old.returncode == new.returncode, f"the same exit code: {old.stderr}"
    if name == "run_queue":
        # the count follows the memory free at each run (/proc/meminfo), so two runs may differ (#945)
        assert old.stdout.strip().isdigit(), f"the old name prints a count: {old.stdout!r}"
        assert new.stdout.strip().isdigit(), f"the new name prints a count: {new.stdout!r}"
    else:
        assert old.stdout == new.stdout, "the same output"
    assert "FutureWarning" in old.stderr, f"the warning is on stderr: {old.stderr!r}"
    assert "FutureWarning" not in new.stderr, "the new path does not warn"


@pytest.mark.slow
def test_the_old_wide_run_plugin_still_stops_a_wide_run(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    for variable in ("MAKELEVEL", "CI", "RP_WIDE_RUN"):
        monkeypatch.delenv(variable, raising=False)
    pytester.makepyfile(
        test_many="import pytest\n\n@pytest.mark.parametrize('i', range(301))\ndef test_case(i):\n    pass\n"
    )

    result = pytester.runpytest_subprocess("-p", "no:cacheprovider", "-p", f"{OLD}.wide_run")

    output = result.stdout.str() + result.stderr.str()
    assert result.ret == 4, f"the run is stopped with the usage-error exit, got {result.ret}"
    assert WIDE_RUN_MESSAGE in output, "the same message as the new path"
    assert "FutureWarning" in output, "the old path's warning is shown"


@pytest.mark.filterwarnings("ignore::FutureWarning")
@pytest.mark.parametrize("name", MODULES)
@pytest.mark.spec(
    "rp-testkit",
    "The test-control tools are their own distribution",
    "the old name without the new distribution",
)
def test_the_old_name_without_the_new_distribution_names_the_install_line(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setitem(sys.modules, NEW, None)
    monkeypatch.setitem(sys.modules, f"{NEW}.{name}", None)

    with pytest.raises(ModuleNotFoundError) as raised:
        _import_fresh(monkeypatch, name)

    text = str(raised.value)
    assert "rdf-persistence-test-control" in text, f"the distribution is named: {text}"
    assert (
        f'uv add --dev "rdf-persistence-test-control @ git+https://github.com/meaningfy-ws/rdf-persistence'
        f'@v{rdf_persistence.__version__}#subdirectory=test-control"'
    ) in text, f"the install line is given: {text}"
