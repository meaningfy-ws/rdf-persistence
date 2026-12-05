"""The test-control tools are their own distribution, released in lockstep with the library.

Refs: robustness-at-run-time DEC-9, D-7, TC-3.3a to TC-3.3c.
"""

import json
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec(
    "rp-testkit", "The test-control tools are their own distribution", confidence="medium"
)

ROOT = Path(__file__).resolve().parents[3]
MEMBER = "rdf-persistence-test-control"
MEMBER_PYPROJECT = "test-control/pyproject.toml"
LOCK_JSONPATH = "$.package[?(@.name.value=='rdf-persistence-test-control')].version"


def _toml(relative: str) -> dict:
    return tomllib.loads((ROOT / relative).read_text(encoding="utf-8"))


def _extra_files() -> list[dict]:
    config = json.loads((ROOT / "release-please-config.json").read_text(encoding="utf-8"))
    return config["packages"]["."]["extra-files"]


@pytest.mark.spec(
    "rp-testkit", "The test-control tools are their own distribution", "one version for both"
)
def test_the_member_and_its_pin_carry_the_release_version() -> None:
    """TC-3.3a: the member's version, its pin and its lock entry equal VERSION."""
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    member = _toml(MEMBER_PYPROJECT)["project"]
    locked = {p["name"]: p["version"] for p in _toml("uv.lock")["package"]}

    assert member["version"] == version, "the member's version is the release version"
    assert f"rdf-persistence=={version}" in member["dependencies"], "the pin is the release version"
    assert locked[MEMBER] == version, "the lock records the release version"


@pytest.mark.spec(
    "rp-testkit", "The test-control tools are their own distribution", "one version for both"
)
def test_release_please_bumps_the_member_with_the_library() -> None:
    """TC-3.3a: the three extra-files entries that keep the two distributions in lockstep."""
    entries = _extra_files()

    assert {"type": "toml", "path": MEMBER_PYPROJECT, "jsonpath": "$.project.version"} in entries, (
        "the member's version is bumped"
    )
    assert {"type": "generic", "path": MEMBER_PYPROJECT} in entries, "the pin is bumped"
    assert {"type": "toml", "path": "uv.lock", "jsonpath": LOCK_JSONPATH} in entries, (
        "the member's lock entry is bumped"
    )
    pin_line = next(
        line
        for line in (ROOT / MEMBER_PYPROJECT).read_text(encoding="utf-8").splitlines()
        if '"rdf-persistence==' in line
    )
    assert "# x-release-please-version" in pin_line, "the generic updater finds the pin"


def test_the_member_ships_its_module_and_depends_on_the_library_and_pytest_tools() -> None:
    """TC-3.3b: one module, and exactly the library plus the test tools."""
    member = _toml(MEMBER_PYPROJECT)
    names = {dep.split("==")[0] for dep in member["project"]["dependencies"]}

    assert member["tool"]["uv"]["build-backend"]["module-name"] == "rdf_persistence_test_control", (
        "its module"
    )
    assert names == {"rdf-persistence", "pytest", "pytest-testmon", "pytest-xdist"}, (
        "its dependencies"
    )


def test_the_library_wheel_still_ships_only_its_two_packages() -> None:
    """TC-3.3c: the move of the tools out did not widen the root distribution."""
    backend = _toml("pyproject.toml")["tool"]["uv"]["build-backend"]

    assert backend["module-name"] == ["rdf_persistence", "rdf_persistence_generation"], (
        "the root modules"
    )
