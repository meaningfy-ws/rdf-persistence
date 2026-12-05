"""T4: the committed ``examples/toy-library/models/`` is what the converter writes for the tutorial's drawing.

The drawing of ``toy-service.adoc`` step 2 is made with ``QeaBuilder``, checked and converted with the
page's two commands; the files written must equal the committed ones, name for name and byte for byte.
``models/`` is rewritten only by ``RP_REFRESH_GOLDEN=1 uv run pytest <this file>``, never by hand.
"""

import os
from pathlib import Path

import pytest

from rdf_persistence_generation.uml.entrypoints.cli import main as convert
from tests.generator.uml_toy_library import PACKAGE, ROOT_NAME, draw

pytestmark = pytest.mark.spec(
    "rp-developer-checks",
    "The toy-library example runs as its tutorial shows it",
    "the tutorial's drawing yields the example's model",
)

EXAMPLE = Path(__file__).parents[3] / "examples" / "toy-library"
PREFIXES = EXAMPLE / "uml" / "prefixes.yaml"
MODELS = EXAMPLE / "models"
REFRESH_VARIABLE = "RP_REFRESH_GOLDEN"


def _files(folder: Path) -> dict[str, bytes]:
    return {
        str(each.relative_to(folder)): each.read_bytes()
        for each in sorted(folder.rglob("*"))
        if each.is_file()
    }


def test_the_committed_models_are_the_converters_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    qea = draw(tmp_path / "library.qea")
    common = [str(qea), "--package", PACKAGE, "--prefixes", str(PREFIXES)]

    assert convert([*common, "--check"]) == 0, "the page's --check must exit 0"
    assert capsys.readouterr().out == "", "the page's --check must print nothing"

    written = tmp_path / "models"
    assert convert([*common, "--out", str(written), "--root-name", ROOT_NAME]) == 0, (
        "the page's conversion must exit 0"
    )
    assert capsys.readouterr().out == "", "the page's conversion must print nothing"
    produced = _files(written)

    if os.environ.get(REFRESH_VARIABLE):
        for name, content in produced.items():
            target = MODELS / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

    committed = _files(MODELS) if MODELS.is_dir() else {}
    assert set(produced) == set(committed), (
        f"models/ holds other files than the converter writes: refresh with {REFRESH_VARIABLE}=1"
    )
    differing = sorted(name for name in produced if produced[name] != committed.get(name))
    assert not differing, f"models/ differs from the converter's output in {differing}"
