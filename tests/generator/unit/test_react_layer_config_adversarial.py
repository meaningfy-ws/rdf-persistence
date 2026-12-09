"""Adversarial tests of the React layer's key and folder (react-layer task 1.2, DD-3).

The key ``react-layer`` is read by ``config._toml_entries``, which every ``rp-generate`` run and every
pytest session's freshness check passes through; ``rp_react/`` is a generated folder that
``rp-generate --check`` must keep honest. Every docstring says "found <defect>" when the test failed
on its first run, or "probe of ..." when it passed.
"""

import json
from argparse import Namespace
from pathlib import Path

import pytest

from rdf_persistence_generation.cli import main
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.exceptions import ConfigError
from rdf_persistence_generation.manifest import stale_targets
from rdf_persistence_generation.testkit import freshness

from .golden import PYPROJECT, SCHEMA, check, project

pytestmark = pytest.mark.spec(
    "rp-generation", "A TypeScript target may hold the React layer", confidence="medium"
)

ENTRY = '[[tool.rp-generate]]\nschema = "{schema}"\npackage = "app.{name}.generated"\n'
LAYER_PROJECT = (
    '[tool.rp-generate]\nschema = "m.yaml"\npackage = "app.domain.generated"\n'
    'migrations = "migrations"\ntypescript = "web/m"\ntypescript-client = true\nreact-layer = true\n'
)
LAYER = Path("web/m/rp_react")


def _entry(name: str, *lines: str) -> str:
    return ENTRY.format(schema=f"{name}.yaml", name=name) + "".join(f"{line}\n" for line in lines)


def _read(tmp_path: Path, text: str) -> list:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(text, encoding="utf-8")
    return read_targets(pyproject)


@pytest.mark.parametrize(
    ("text", "refused"),
    [
        pytest.param(
            _entry("a", 'typescript = "web/a"', "react-layer = true")
            + _entry(
                "b", 'typescript = "web/b"', "toolkit-typescript = true", "typescript-client = true"
            ),
            "a.yaml: react-layer needs typescript-client",
            id="key-on-one-entry-client-on-another",
        ),
        pytest.param(
            _entry("a", 'typescript = "web/a"')
            + _entry(
                "b",
                'typescript = "web/b"',
                "toolkit-typescript = true",
                "typescript-client = true",
                "react-layer = true",
            ),
            None,
            id="key-with-the-client-others-bare",
        ),
        pytest.param(_entry("a", "react-layer = false"), None, id="false-explicit-without-client"),
        pytest.param(
            _entry("a", "react-layer = true"),
            "a.yaml: react-layer needs typescript-client",
            id="key-without-typescript-at-all",
        ),
    ],
)
def test_the_key_is_judged_per_entry(tmp_path: Path, text: str, refused: str | None) -> None:
    """Probe of error-matrix row 1 over several entries: the key and the client must share one entry."""
    if refused is None:
        assert _read(tmp_path, text), "the entries read"
        return
    with pytest.raises(ConfigError, match=refused):
        _read(tmp_path, text)


@pytest.mark.parametrize("value", ['"yes"', "1", '"true"', "2"])
def test_a_non_boolean_key_is_read_as_its_neighbour_is(tmp_path: Path, value: str) -> None:
    """Probe of D-2: ``react-layer`` is as strict as ``typescript-client`` (same type, same reader)."""

    def outcome(key: str) -> str:
        lines = ['typescript = "web/a"', f"{key} = {value}"]
        if key == "react-layer":
            lines.insert(1, "typescript-client = true")
        try:
            _read(tmp_path, _entry("a", *lines))
        except ConfigError as error:
            return "refused" if "invalid entry" in str(error) else f"other: {error}"
        return "read"

    assert outcome("react-layer").split()[0] == outcome("typescript-client").split()[0], (
        "the same value is read or refused for both boolean keys"
    )


def test_a_run_from_flags_alone_has_no_layer(tmp_path: Path) -> None:
    """Probe of DD-3: without a TOML table the key defaults to off and the reader does not trip."""
    flags = Namespace(schema_file="m.yaml", package="app.m.generated")
    targets = read_targets(tmp_path / "pyproject.toml", flags)
    assert [t.react_layer for t in targets] == [False], "no TOML, no layer"


class _Config:
    def __init__(self, root: Path) -> None:
        self.rootpath = root

    def getini(self, name: str) -> list[str]:
        return []


class _Session:
    def __init__(self, root: Path) -> None:
        self.config = _Config(root)


def test_a_session_start_stops_on_the_key_without_the_client(tmp_path: Path) -> None:
    """Probe of DD-3: the freshness check reports the refusal as a stop, not a traceback."""
    project(
        tmp_path,
        pyproject=PYPROJECT + 'typescript = "web/m"\nreact-layer = true\n',
    )
    with pytest.raises(pytest.exit.Exception) as stop:
        freshness.pytest_sessionstart(_Session(tmp_path))  # type: ignore[arg-type]
    assert "react-layer needs typescript-client" in str(stop.value), "the stop names the refusal"
    assert "run `" not in str(stop.value), "a configuration error offers no regenerate hint (PD-6)"


def _generated(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    pyproject = project(folder, SCHEMA, LAYER_PROJECT)
    assert main(["--project", str(pyproject)]) == 0, "the project generates"
    return pyproject


def test_check_reports_an_edited_layer_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Probe of error-matrix row 3: an edited file under rp_react/ fails --check, naming it."""
    pyproject = _generated(tmp_path)
    assert check(pyproject, capsys)[0] == 0, "fresh output passes"
    (tmp_path / LAYER / "index.ts").write_text("// by hand\n", encoding="utf-8")
    code, err = check(pyproject, capsys)
    assert code == 1, "an edited copy fails the check"
    assert "rp_react/index.ts" in err, "the report names the file"


def test_check_reports_a_deleted_layer_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Probe of error-matrix row 3: a deleted file under rp_react/ fails --check."""
    pyproject = _generated(tmp_path)
    (tmp_path / LAYER / "index.ts").unlink()
    code, err = check(pyproject, capsys)
    assert code == 1, "a missing copy fails the check"
    assert "rp_react/index.ts" in err, "the report names the file"


def test_check_reports_a_file_added_to_the_layer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Found: a stray file added under rp_react/ passes --check (row 3 names only an edited copy)."""
    pyproject = _generated(tmp_path)
    (tmp_path / LAYER / "extra.ts").write_text("export const x = 1;\n", encoding="utf-8")
    code, err = check(pyproject, capsys)
    assert code == 1, "an added file in a generated folder fails the check"
    assert "extra.ts" in err, "the report names the file"
    assert "stray file: " in err, "the line says what it is"
    assert "delete it" in err, "the line says what to do"


@pytest.mark.spec(
    "rp-generation",
    "Stale or edited generated output is detected",
    "a file added by hand to a generated folder",
)
@pytest.mark.parametrize(
    ("name", "reported"),
    [("extra.ts", True), ("index.cpython-312.pyc", False)],
    ids=["a stray file", "bytecode"],
)
def test_check_reports_only_content_as_stray(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, reported: bool
) -> None:
    """A clean folder passes; bytecode in it is not content; the pytest guard never stops on a stray."""
    pyproject = _generated(tmp_path)
    assert check(pyproject, capsys)[0] == 0, "a clean generated folder reports no stray"
    (tmp_path / LAYER / name).write_text("x\n", encoding="utf-8")
    code, err = check(pyproject, capsys)
    assert (code == 1) is reported, f"{name}: reported={reported}"
    assert ("stray file" in err) is reported, f"{name}: the report matches"
    targets = read_targets(pyproject)
    assert stale_targets(targets, pyproject.parent) == [], "the guard sees fresh generated code"


@pytest.mark.spec(
    "rp-generation", "A TypeScript target may hold the React layer", "the toy asks for the layer"
)
def test_the_layer_is_a_recorded_output_and_the_index_leaves_it_out(tmp_path: Path) -> None:
    """Probe of D-2: the manifest records rp_react/ files, and the domain index does not export them."""
    _generated(tmp_path)
    manifest = json.loads(
        next((tmp_path / "app/domain/generated").glob("rp-manifest.json")).read_text("utf-8")
    )
    paths = [o["path"] for o in manifest["outputs"]]
    assert any(p.endswith("rp_react/index.ts") for p in paths), "the layer file is an output"
    assert "rp_react" not in (tmp_path / "web/m/index.ts").read_text("utf-8"), "not exported"


def test_two_projects_write_the_same_layer_bytes(tmp_path: Path) -> None:
    """Probe of PD-19: two full runs in different folders write identical rp_react/ bytes."""
    one = _generated(tmp_path / "one").parent / LAYER
    two = _generated(tmp_path / "two").parent / LAYER
    read = lambda root: {p.name: p.read_bytes() for p in sorted(root.iterdir())}  # noqa: E731
    assert read(one) == read(two), "the bytes do not depend on the project's place"
