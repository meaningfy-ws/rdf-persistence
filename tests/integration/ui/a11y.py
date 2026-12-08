"""The accessibility check of the ``ui`` lane: axe-core on the page, `critical` and `serious` fail (react-layer D-10).

A violation is let through only when ``a11y-accepted.json`` lists its rule and selector, each entry
``{rule, selector, issue, date}``; the file starts empty.
"""

import json
from pathlib import Path

from playwright.sync_api import Page

WEB_DIR = Path(__file__).parents[2] / "fixtures" / "library" / "web"
AXE = WEB_DIR / "node_modules" / "axe-core" / "axe.min.js"
ACCEPTED = Path(__file__).with_name("a11y-accepted.json")
BLOCKING = ("critical", "serious")
RUN = """axe.run().then(result => result.violations.map(violation => ({
    rule: violation.id,
    impact: violation.impact,
    targets: violation.nodes.map(node => node.target.join(" ")),
})))"""


def assert_accessible(page: Page, accepted: Path = ACCEPTED) -> None:
    """Fail on each ``critical`` or ``serious`` axe violation of ``page`` that ``accepted`` does not list."""
    assert AXE.exists(), f"{AXE} is missing: run make web-deps"
    page.add_script_tag(path=str(AXE))
    listed = {(entry["rule"], entry["selector"]) for entry in json.loads(accepted.read_text())}
    found = [
        f"{violation['rule']} ({violation['impact']}): {target}"
        for violation in page.evaluate(RUN)
        if violation["impact"] in BLOCKING
        for target in violation["targets"]
        if (violation["rule"], target) not in listed
    ]
    assert not found, "accessibility violations:\n" + "\n".join(found)
