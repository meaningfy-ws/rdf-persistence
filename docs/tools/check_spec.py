"""Fail on OpenSpec's strict findings, but for the long requirements the baseline accepts.

OpenSpec 2.4.1 strict refuses requirement text over 500 characters. The requirements written
before it are listed in openspec/long-requirements.txt and pass; a new one must be short.

    npx -y @fission-ai/openspec@2.4.2 validate --all --strict --json | python3 -I docs/tools/check_spec.py
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "openspec/long-requirements.txt"
_LONG = "Requirement text is very long"
_SPEC = "spec"
_INFO = "INFO"  # a note; strict does not fail on it
_INDEX = re.compile(r"requirements\[(\d+)\]")
_NAMED = re.compile(r'^(?:ADDED|MODIFIED) "(.+)": ')


def _requirement_names(spec: Path) -> list[str]:
    return [
        line.removeprefix("### Requirement:").strip()
        for line in spec.read_text(encoding="utf-8").splitlines()
        if line.startswith("### Requirement:")
    ]


def _long_key(item: dict, issue: dict, root: Path) -> str | None:
    """The baseline key of a long-requirement finding, or None for any other finding."""
    if _LONG not in issue["message"]:
        return None
    if item["type"] == _SPEC:
        index = _INDEX.fullmatch(issue["path"])
        if not index:
            return None
        names = _requirement_names(root / "openspec/specs" / item["id"] / "spec.md")
        return f"spec:{item['id']}:{names[int(index[1])]}"
    named = _NAMED.match(issue["message"])
    return f"change:{item['id']}:{issue['path']}:{named[1]}" if named else None


def long_keys(report: dict, root: Path = ROOT) -> list[str]:
    return [
        key
        for item in report["items"]
        for issue in item["issues"]
        if (key := _long_key(item, issue, root))
    ]


def problems(report: dict, root: Path, baseline: set[str]) -> list[str]:
    return [
        f"{item['type']} {item['id']} {issue['path']}: {issue['message']}"
        for item in report["items"]
        for issue in item["issues"]
        if issue["level"] != _INFO and _long_key(item, issue, root) not in baseline
    ]


def main() -> int:
    report = json.load(sys.stdin)
    baseline = set(BASELINE.read_text(encoding="utf-8").splitlines())
    found = problems(report, ROOT, baseline)
    for line in found:
        print(line)
    total = len(report["items"])
    print(
        f"check-spec: {total - len({p.split(' ')[1] for p in found})} of {total} items pass"
        + (", findings above" if found else "")
    )
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
