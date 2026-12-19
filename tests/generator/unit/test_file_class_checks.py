"""The file-class boundary rule (file-routes-per-class D-1): a file tag only on a class that keeps a file."""

import pytest

from rdf_persistence_generation.generated.rp_generation import BoundaryRule

from .checks import boundary_problems as problems_of
from .golden import Breaker

RULE = f"[{BoundaryRule.FILE_CLASS.value}]"
TAGS = {
    "rp_max_file_bytes": "1024",
    "rp_media_type_from_extension": "true",
    "rp_load_as_graph": "true",
}


@pytest.mark.spec(
    "rp-metamodel",
    "The metamodel declares the file-class tags",
    "a file tag on a class that keeps no file",
)
@pytest.mark.parametrize("tag", TAGS)
@pytest.mark.parametrize(
    ("module", "path", "element", "refused"),
    [
        ("books.yaml", "      rp_path: books\n", "Book", True),
        ("scans.yaml", "      rp_path: scans\n", "Scan", False),
    ],
    ids=["no-stored-file", "stored-file"],
)
def test_a_file_tag_is_only_for_a_class_that_is_or_derives_from_stored_file(
    break_toy: Breaker, tag: str, module: str, path: str, element: str, refused: bool
) -> None:
    """TC-1.1c, TC-2.1a, TC-2.1c: the tag on a class without ``StoredFile`` is a ``file_class`` problem naming the class."""
    problems = problems_of(break_toy(module, path, path + f"      {tag}: {TAGS[tag]}\n"))
    named = [p for p in problems if RULE in p]
    if not refused:
        assert named == [], f"{element} keeps a file: {named}"
        return
    assert len(named) == 1, f"one problem for {element}: {problems}"
    assert f"{RULE} {element}:" in named[0], f"the class is named: {named}"
    assert tag in named[0], f"the tag is named: {named}"
