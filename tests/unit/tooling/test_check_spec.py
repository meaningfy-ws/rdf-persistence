"""The checks of docs/tools/check_spec.py: OpenSpec's strict findings fail, but for the long
requirements the baseline accepts (the ones written before OpenSpec 2.4.1)."""

import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-developer-checks", confidence="medium")

_SPEC = importlib.util.spec_from_file_location(
    "check_spec", Path(__file__).resolve().parents[3] / "docs/tools/check_spec.py"
)
assert _SPEC, "the check script was found"
assert _SPEC.loader, "the check script has a loader"
check_spec = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_spec)

_LONG = (
    "Requirement text is very long (>500 characters). Move examples and edge cases into scenarios."
)


def _root(tmp_path: Path) -> Path:
    spec = tmp_path / "openspec/specs/rp-x/spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# rp-x\n\n### Requirement: First\n\ntext\n\n### Requirement: Second\n\ntext\n")
    return tmp_path


def _report(*items: dict) -> dict:
    return {"items": list(items)}


def _spec_item(*issues: dict) -> dict:
    return {"id": "rp-x", "type": "spec", "valid": not issues, "issues": list(issues)}


def _change_item(*issues: dict) -> dict:
    return {"id": "ch", "type": "change", "valid": not issues, "issues": list(issues)}


def test_a_long_requirement_of_a_spec_is_keyed_by_its_name(tmp_path):
    report = _report(_spec_item({"level": "WARNING", "path": "requirements[1]", "message": _LONG}))
    assert check_spec.long_keys(report, _root(tmp_path)) == ["spec:rp-x:Second"]


def test_a_long_requirement_of_a_change_is_keyed_by_its_file_and_name(tmp_path):
    message = f'ADDED "New thing": {_LONG}'
    report = _report(_change_item({"level": "WARNING", "path": "rp-x/spec.md", "message": message}))
    assert check_spec.long_keys(report, _root(tmp_path)) == ["change:ch:rp-x/spec.md:New thing"]


def test_a_long_requirement_in_the_baseline_passes(tmp_path):
    report = _report(_spec_item({"level": "WARNING", "path": "requirements[0]", "message": _LONG}))
    assert check_spec.problems(report, _root(tmp_path), {"spec:rp-x:First"}) == []


def test_a_long_requirement_not_in_the_baseline_fails(tmp_path):
    report = _report(_spec_item({"level": "WARNING", "path": "requirements[1]", "message": _LONG}))
    found = check_spec.problems(report, _root(tmp_path), {"spec:rp-x:First"})
    assert found == [f"spec rp-x requirements[1]: {_LONG}"]


def test_an_information_note_passes(tmp_path):
    issue = {"level": "INFO", "path": "file", "message": "skip_specs is set in .openspec.yaml"}
    assert check_spec.problems(_report(_change_item(issue)), _root(tmp_path), set()) == []


def test_any_other_finding_fails_whatever_the_baseline(tmp_path):
    issue = {
        "level": "ERROR",
        "path": "requirements[0]",
        "message": "Requirement must have a scenario",
    }
    found = check_spec.problems(_report(_spec_item(issue)), _root(tmp_path), {"spec:rp-x:First"})
    assert found == ["spec rp-x requirements[0]: Requirement must have a scenario"]
