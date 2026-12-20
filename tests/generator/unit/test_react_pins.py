"""The versions of the React layer are one set: the header pins, the web project's lock and B7's client lock."""

import json
from pathlib import Path

import pytest

from rdf_persistence_generation.extensions.typescript.files import REACT_LAYER_PINS

pytestmark = pytest.mark.spec(
    "rp-generation", "A TypeScript target may hold the React layer", confidence="medium"
)

ROOT = Path(__file__).parents[3]
WEB_LOCK = ROOT / "tests" / "fixtures" / "library" / "web" / "package-lock.json"
CLIENT_LOCK = ROOT / "tests" / "client" / "package-lock.json"
# The tools the web project shares with the typed client's project.
SHARED = ("openapi-fetch", "openapi-typescript", "typescript")


def locked(lock: Path) -> dict[str, str]:
    """The version each package of ``lock`` resolved to, by package name."""
    packages = json.loads(lock.read_text(encoding="utf-8"))["packages"]
    prefix = "node_modules/"
    return {
        name.removeprefix(prefix): entry["version"]
        for name, entry in packages.items()
        if name.startswith(prefix) and "/node_modules/" not in name
    }


def pinned() -> dict[str, str]:
    """The ``name@version`` pairs of ``REACT_LAYER_PINS``, by name (a scoped name keeps its first ``@``)."""
    return {pin.rpartition("@")[0]: pin.rpartition("@")[2] for pin in REACT_LAYER_PINS.split(", ")}


@pytest.mark.parametrize("name", sorted(pinned()))
def test_the_web_lock_holds_the_pinned_version(name: str) -> None:
    expected, found = pinned()[name], locked(WEB_LOCK).get(name)
    assert found == expected, (
        f"{name}: REACT_LAYER_PINS says {expected}, the web project's lock holds {found}"
    )


@pytest.mark.parametrize("name", SHARED)
def test_the_web_lock_and_the_client_lock_agree(name: str) -> None:
    web, client = locked(WEB_LOCK).get(name), locked(CLIENT_LOCK).get(name)
    assert web == client, (
        f"{name}: the web project's lock holds {web}, tests/client's lock holds {client}"
    )
