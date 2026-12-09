"""The toy library without its collection classes, shared by the collections-route and listing-membership tests."""

import shutil
from pathlib import Path

from tests.toy import TOY_SCHEMA

IMPORT = "  - rdf_persistence/model/rp_collections\n"


def schema_without_collection_classes(root: Path, *, imports: bool) -> Path:
    """The toy library with no class that mixes in ``ReferenceCollection``; ``imports`` keeps the module imported."""
    project = root / "library"
    ignored = shutil.ignore_patterns("generated", "web", "golden", "__pycache__", "pyproject.toml")
    shutil.copytree(TOY_SCHEMA.parent, project, ignore=ignored)
    books = (project / "books.yaml").read_text()
    assert IMPORT in books, "the fixture imports the collection module"
    books = books.replace(", ReferenceCollection]", "]")
    start, end = books.index("  BookCollection:\n"), books.index("  Display:\n")
    books = books[:start] + books[end:]
    (project / "books.yaml").write_text(books if imports else books.replace(IMPORT, ""))
    return project / "library.yaml"
