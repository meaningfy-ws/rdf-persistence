"""A refused policy file names the file and the entry that is at fault."""

from pathlib import Path

import pytest

from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition

pytestmark = pytest.mark.spec("rp-access", "One policy file holds the roles and the agents")

AGENT = "https://example.org/agent/importer"


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("- nope\n", "entry 1"),
        ("- {level: tenant, actions: [read]}\n", "entry 1: "),
        ("- {role: editor, level: nowhere, actions: [read]}\n", "entry 1 (role 'editor')"),
        ("roles: nope\n", "'roles'"),
        ("agents: nope\n", "'agents'"),
        ("slots: nope\n", "'slots'"),
        ("agents: [nope]\n", "agent 1"),
        ("agents:\n  - {actions: [read]}\n", "agent 1: "),
        (f"agents:\n  - {{agent: '{AGENT}', actions: [fly]}}\n", f"agent 1 (agent '{AGENT}')"),
    ],
    ids=[
        "role-not-a-mapping",
        "role-unnamed",
        "role-named",
        "roles-not-a-list",
        "agents-not-a-list",
        "slots-not-a-list",
        "agent-not-a-mapping",
        "agent-unnamed",
        "agent-named",
    ],
)
def test_a_refusal_names_the_file_and_what_is_at_fault(
    tmp_path: Path, text: str, named: str
) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(InvalidRoleDefinition) as raised:
        load_policy(path)

    message = str(raised.value)
    assert message.startswith(f"{path}: "), "the refusal names the file"
    assert named in message, "the refusal names the entry at fault"
