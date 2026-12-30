"""``rp-openapi`` writes an application's OpenAPI document without serving it (typed-ts-client D-4)."""

import json
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI

from rdf_persistence.api.entrypoints.openapi_dump import main

MODULE = "dump_target_app"
UNREACHABLE = "dump_target_unreachable"
SOURCE = """
from fastapi import FastAPI

app = FastAPI(title="Tiny")


@app.get("/ping")
def ping() -> dict[str, str]:
    return {"ping": "pong"}


value = 3
"""


@pytest.fixture
def module_in_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A module in the working folder, which ``main`` puts first on ``sys.path`` itself."""
    (tmp_path / f"{MODULE}.py").write_text(SOURCE)
    (tmp_path / f"{UNREACHABLE}.py").write_text('raise ConnectionError("store unreachable")\n')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    before = set(sys.modules)
    yield tmp_path
    for name in set(sys.modules) - before:
        del sys.modules[name]


def expected_text(module_dir: Path) -> str:
    app = FastAPI(title="Tiny")

    @app.get("/ping")
    def ping() -> dict[str, str]:
        return {"ping": "pong"}

    return json.dumps(app.openapi(), indent=2) + "\n"


@pytest.mark.spec(
    "rp-typescript-client",
    "The served document is written without serving it",
    "a consumer writes its document",
    confidence="high",
)
def test_the_document_is_written_to_the_out_file(module_in_cwd: Path):
    out = module_in_cwd / "openapi.json"

    code = main([f"{MODULE}:app", "--out", str(out)])

    assert code == 0, "a good target exits 0"
    assert out.read_text() == expected_text(module_in_cwd), (
        "the file holds the document, indented, and a newline"
    )


@pytest.mark.spec(
    "rp-typescript-client",
    "The served document is written without serving it",
    "a consumer writes its document",
    confidence="high",
)
def test_the_document_goes_to_stdout_without_out(
    module_in_cwd: Path, capsys: pytest.CaptureFixture[str]
):
    code = main([f"{MODULE}:app"])

    captured = capsys.readouterr()
    assert code == 0, "a good target exits 0"
    assert captured.out == expected_text(module_in_cwd), "stdout holds the same text the file would"


@pytest.mark.spec(
    "rp-typescript-client",
    "The served document is written without serving it",
    "the module does not import",
    confidence="high",
)
@pytest.mark.parametrize(
    ("target", "line_part"),
    [
        ("nomodule:app", "rp-openapi: cannot import nomodule: "),
        (f"{MODULE}:missing", "missing"),
        (f"{MODULE}:value", "no openapi()"),
        (f"{UNREACHABLE}:app", f"cannot import {UNREACHABLE}: store unreachable"),
    ],
    ids=["module-missing", "attribute-missing", "not-an-application", "raises-at-import"],
)
def test_a_bad_target_exits_1_with_one_line_naming_the_cause(
    module_in_cwd: Path, capsys: pytest.CaptureFixture[str], target: str, line_part: str
):
    code = main([target])

    captured = capsys.readouterr()
    assert code == 1, "a target that is not an application exits 1"
    assert captured.out == "", "nothing is written to stdout"
    assert captured.err.startswith("rp-openapi: "), "the line is prefixed with the tool name"
    assert line_part in captured.err, "the line names the cause"
    assert len(captured.err.splitlines()) == 1, "one line"


@pytest.mark.spec("rp-typescript-client", confidence="high")
def test_an_out_file_that_cannot_be_written_exits_1_with_one_line(
    module_in_cwd: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(sys, "argv", ["/venv/bin/rp-openapi"])
    with pytest.raises(SystemExit) as raised:
        main([f"{MODULE}:app", "--out", "missing/openapi.json"])

    captured = capsys.readouterr()
    assert raised.value.code == 1, "a file that cannot be written exits 1"
    assert captured.out == "", "nothing is written to stdout"
    assert captured.err.startswith("rp-openapi: "), "the line is prefixed with the tool name"
    assert "missing/openapi.json" in captured.err, "the line names the file"
    assert len(captured.err.splitlines()) == 1, "one line"


@pytest.mark.spec("rp-typescript-client", confidence="high")
@pytest.mark.parametrize("argv", [["mod"], []], ids=["no-colon", "no-target"])
def test_a_usage_error_exits_2(argv: list[str]):
    with pytest.raises(SystemExit) as raised:
        main(argv)

    assert raised.value.code == 2, "a usage error exits 2"
