"""The public faces: each face's ``__all__``, table and ``TYPE_CHECKING`` block agree (INV-1)."""

import ast
from importlib import import_module
from pathlib import Path

import pytest

import rdf_persistence.api as api_face

SERVICE_NAMES = (
    "Authorised", "LabelUpdate", "MemberPage", "Problem", "ProblemKind", "ReferrerPage",
    "ServiceKit", "SseSettings", "TenantCreate", "ToolkitSettings", "WriteBatch",
    "WriteBatchResult", "WriteOperation", "WriteResult", "expected_version", "install_mcp",
    "install_service", "limited_body", "matched_version", "remove_with_files", "settings_from_env",
)  # fmt: skip


def _block_pairs(path: Path) -> set[tuple[str, str]]:
    """The (module, name) pairs of the ``TYPE_CHECKING`` block, asserting each is in alias form."""
    tree = ast.parse(path.read_text())
    (block,) = [
        n for n in tree.body if isinstance(n, ast.If) and ast.unparse(n.test) == "TYPE_CHECKING"
    ]
    pairs = set()
    for node in block.body:
        assert isinstance(node, ast.ImportFrom), ast.unparse(node)
        for alias in node.names:
            assert alias.asname == alias.name, f"{node.module}.{alias.name} not in alias form"
            pairs.add((node.module, alias.name))
    return pairs


def test_service_face_lists_the_21_names_sorted():
    assert tuple(api_face.__all__) == SERVICE_NAMES
    assert list(api_face.__all__) == sorted(api_face.__all__)


@pytest.mark.parametrize("name", SERVICE_NAMES)
def test_service_face_name_is_the_defining_object(name):
    defining = import_module(api_face._LAZY_MODULES[name])
    assert getattr(api_face, name) is getattr(defining, name)


def test_service_face_block_equals_table():
    table = {(module, name) for name, module in api_face._LAZY_MODULES.items()}
    assert _block_pairs(Path(api_face.__file__)) == table


def test_service_face_unknown_name_raises():
    with pytest.raises(AttributeError, match="rdf_persistence.api"):
        api_face.nope  # noqa: B018
