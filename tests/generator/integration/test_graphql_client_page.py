"""The operations of ``howto/graphql-client.adoc`` fit the schema printed for the tutorial's service.

The example is generated from its committed models, the page's ``toolkit=`` line is put into its
``app.py`` as the reader does it, and ``rp-graphql-schema app:kit`` prints in its own process.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from graphql import build_schema, parse, validate

from rdf_persistence_generation.cli import main as generate

pytestmark = pytest.mark.spec("rp-graphql-surface", "A command prints the GraphQL schema")

ROOT = Path(__file__).parents[3]
EXAMPLE = ROOT / "examples" / "toy-library"
PAGE = ROOT / "docs/modules/ROOT/pages/howto/graphql-client.adoc"
END = "\n)\n# end::service[]"


def test_the_pages_operations_are_valid_against_the_printed_schema(tmp_path: Path) -> None:
    page = PAGE.read_text(encoding="utf-8")
    (setting,) = re.findall(r"^ +toolkit=ToolkitSettings\(.+\),$", page, re.MULTILINE)
    (operations,) = re.findall(r"\[source,graphql\]\n----\n(.+?)\n----", page, re.DOTALL)

    shutil.copytree(EXAMPLE / "models", tmp_path / "models")
    shutil.copy(EXAMPLE / "pyproject.toml", tmp_path)
    assert generate(["--project", str(tmp_path / "pyproject.toml")]) == 0, "the example generates"
    app = (EXAMPLE / "app.py").read_text(encoding="utf-8")
    assert END in app, "the example's install_service call ends where the reader adds the line"
    app = app.replace(END, f"\n{setting}{END}").replace(
        "import install_service", "import ToolkitSettings, install_service"
    )
    (tmp_path / "app.py").write_text(app, encoding="utf-8")

    printed = subprocess.run(
        [sys.executable, "-m", "rdf_persistence.api.entrypoints.graphql_dump", "app:kit"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert printed.returncode == 0, printed.stderr
    document = parse(operations)
    assert len(document.definitions) == 3, "the page shows three operations"
    assert validate(build_schema(printed.stdout), document) == [], "each operation fits the schema"
