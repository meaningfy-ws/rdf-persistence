"""The public faces: each face's ``__all__``, table and ``TYPE_CHECKING`` block agree (INV-1)."""

import ast
from importlib import import_module
from pathlib import Path

import pytest

import rdf_persistence as root_face
import rdf_persistence.api as api_face

pytestmark = pytest.mark.spec(
    "rp-package-boundaries", "The service kit has its own face", confidence="medium"
)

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


ROOT = Path(root_face.__file__)


def _eager_pairs(path: Path) -> set[tuple[str, str]]:
    """The (module, name) pairs of the root's run-time imports, asserting each is in alias form."""
    pairs = set()
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("rdf_persistence"):
            for alias in node.names:
                assert alias.asname == alias.name, f"{node.module}.{alias.name} not in alias form"
                pairs.add((node.module, alias.name))
    return pairs


def test_no_name_is_on_both_faces():
    assert not set(SERVICE_NAMES) & set(root_face.__all__)


@pytest.mark.spec(
    "rp-package-boundaries", "The service kit has its own face", "a service name at the root"
)
def test_a_moved_name_is_not_on_the_root():
    with pytest.raises(AttributeError):
        root_face.install_service  # noqa: B018


def test_root_all_is_eager_names_plus_table():
    eager = {name for _, name in _eager_pairs(ROOT)}
    assert not eager & set(root_face._LAZY_MODULES)
    assert set(root_face.__all__) == eager | set(root_face._LAZY_MODULES)
    assert len(root_face.__all__) == len(set(root_face.__all__))


def test_root_block_equals_table():
    table = {(module, name) for name, module in root_face._LAZY_MODULES.items()}
    assert _block_pairs(ROOT) == table


@pytest.mark.parametrize(
    "name",
    [
        "access",
        "collaboration",
        "core",
        "discussion",
        "files",
        "prefixes",
        "provenance",
        "reference_collections",
        "workflow",
    ],
)
def test_root_all_has_no_subpackage(name):
    assert name not in root_face.__all__


@pytest.mark.spec(
    "rp-package-boundaries", "The service kit has its own face", "the testkit and the api"
)
def test_the_testkit_imports_nothing_of_the_service_face():
    offenders = []
    for path in sorted((ROOT.parent / "testkit").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                imported = [f"{node.module}.{alias.name}" for alias in node.names]
            elif isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            else:
                continue
            offenders += [
                f"{path.name}: {name}"
                for name in imported
                if f"{name}.".startswith("rdf_persistence.api.")
            ]
    assert not offenders, f"the testkit imports the service face: {offenders}"
