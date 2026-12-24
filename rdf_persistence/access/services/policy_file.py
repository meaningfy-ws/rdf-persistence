"""The policy file: the role definitions and the agent ceilings an application supplies as one YAML file.

A file is a list (the role definitions only) or a mapping with the keys ``roles``, ``agents`` and
``slots``.
Every entry is validated against ``rp_access``; the first fault refuses the whole file.
"""

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    PolicyDocument,
    RoleDefinition,
    RoleLevel,
    SlotRule,
)
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition
from rdf_persistence.core.services.yaml_files import read_yaml

_ROLE_KEY = "role"  # the key of a role definition that names the role
_AGENT_KEY = "agent"  # the key of an agent ceiling that names the agent
_ROLE_LISTS = ("reader_roles", "modifier_roles")  # the role lists of a slot rule
_KEYS = ("roles", "agents", "slots")  # the keys of a policy file that is a mapping


def load_policy(path: Path) -> PolicyDocument:
    """The policy file ``path``, validated against ``rp_access``.

    A list holds role definitions only; a mapping holds ``roles``, ``agents`` and ``slots``, all
    optional.

    Raises:
        InvalidRoleDefinition: The file cannot be read, is not UTF-8, is not YAML, is nested too
            deeply, gives a key twice, is neither a list nor a mapping, has a mapping key other than
            ``roles``, ``agents`` and ``slots``, an entry is invalid (no actions included), a role
            is defined twice at one level, a role that needs a relation permits ``read``, an agent
            is named twice, a slot rule has no role, names a role no ``roles`` entry defines, or
            repeats a class and slot; the message names the file and the entry.
    """
    data = read_yaml(path, "policy file", InvalidRoleDefinition)
    if isinstance(data, list):
        return PolicyDocument(roles=_roles(path, data), agents=[], slots=[])
    if not isinstance(data, dict):
        raise InvalidRoleDefinition(f"{path} must hold a list of role definitions or a mapping")
    for key in data:
        if key not in _KEYS:
            raise InvalidRoleDefinition(
                f"{path}: unknown key {key!r}; a policy file is a list of role definitions or a "
                f"mapping with only {' and '.join(_KEYS)}"
            )
    roles = _roles(path, _entries(path, data, "roles"))
    return PolicyDocument(
        roles=roles,
        agents=_agents(path, _entries(path, data, "agents")),
        slots=_slots(path, _entries(path, data, "slots"), {r.role for r in roles}),
    )


def load_role_definitions(path: Path) -> list[RoleDefinition]:
    """The role definitions in the YAML file ``path``, validated against ``rp_access``.

    Raises:
        InvalidRoleDefinition: The file cannot be read, is not UTF-8, is not YAML, is nested too
            deeply, gives a key twice, is not a list, an entry is invalid (no actions included), or
            a role is defined twice at one level; the message names the file and the entry. The
            file may also be a mapping (``load_policy``); only its roles are returned.
    """
    return load_policy(path).roles or []


def _entries(path: Path, data: dict[Any, Any], key: str) -> list[Any]:
    entries = data.get(key) or []
    if not isinstance(entries, list):
        raise InvalidRoleDefinition(f"{path}: {key!r} must be a list")
    return entries


def _roles(path: Path, entries: list[Any]) -> list[RoleDefinition]:
    definitions: dict[tuple[RoleLevel, str], RoleDefinition] = {}
    for number, entry in enumerate(entries, start=1):
        definition = _definition(path, number, entry)
        key = (RoleLevel(definition.level), definition.role)
        if key in definitions:
            raise InvalidRoleDefinition(
                f"{path}: entry {number} (role {definition.role!r}) is defined twice at level "
                f"{key[0].value}"
            )
        definitions[key] = definition
    return list(definitions.values())


def _agents(path: Path, entries: list[Any]) -> list[AgentCeiling]:
    ceilings: dict[str, AgentCeiling] = {}
    for number, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise InvalidRoleDefinition(f"{path}: agent {number} is not a mapping: {entry!r}")
        named = f" (agent {entry[_AGENT_KEY]!r})" if _AGENT_KEY in entry else ""
        ceiling = _validated(path, f"agent {number}{named}", AgentCeiling, entry)
        if not ceiling.actions:
            raise InvalidRoleDefinition(f"{path}: agent {number}{named}: actions must not be empty")
        if str(ceiling.agent) in ceilings:
            raise InvalidRoleDefinition(f"{path}: agent {ceiling.agent!r} is named twice")
        ceilings[str(ceiling.agent)] = ceiling
    return list(ceilings.values())


def _slots(path: Path, entries: list[Any], defined: set[str]) -> list[SlotRule]:
    rules: dict[tuple[str, str], SlotRule] = {}
    for number, entry in enumerate(entries, start=1):
        rule = _slot_rule(path, number, entry, defined)
        if (rule.class_name, rule.slot_name) in rules:
            raise InvalidRoleDefinition(
                f"{path}: slot {rule.class_name}.{rule.slot_name} has two rules"
            )
        rules[(rule.class_name, rule.slot_name)] = rule
    return list(rules.values())


def _slot_rule(path: Path, number: int, entry: object, defined: set[str]) -> SlotRule:
    if not isinstance(entry, dict):
        raise InvalidRoleDefinition(f"{path}: slot rule {number} is not a mapping: {entry!r}")
    # an absent or null role list is an empty one
    absent: dict[str, list[str]] = {key: [] for key in _ROLE_LISTS if entry.get(key) is None}
    rule = _validated(path, f"slot rule {number}", SlotRule, entry | absent)
    where = f"{path}: slot rule {number} ({rule.class_name}.{rule.slot_name})"
    roles = (*(rule.reader_roles or []), *(rule.modifier_roles or []))
    if not roles:
        raise InvalidRoleDefinition(f"{where}: reader_roles and modifier_roles are both empty")
    undefined = [role for role in roles if role not in defined]
    if undefined:
        raise InvalidRoleDefinition(f"{where}: role {undefined[0]!r} is not defined in roles")
    return rule


def _definition(path: Path, number: int, entry: object) -> RoleDefinition:
    if not isinstance(entry, dict):
        raise InvalidRoleDefinition(f"{path}: entry {number} is not a mapping: {entry!r}")
    named = f" (role {entry[_ROLE_KEY]!r})" if _ROLE_KEY in entry else ""
    definition = _validated(path, f"entry {number}{named}", RoleDefinition, entry)
    if not definition.actions:
        raise InvalidRoleDefinition(f"{path}: entry {number}{named}: actions must not be empty")
    if definition.relation is not None and Action.READ in map(Action, definition.actions):
        raise InvalidRoleDefinition(
            f"{path}: entry {number} (role {definition.role!r}): a role that needs a relation "
            "cannot permit read, which would reveal an object the caller cannot see"
        )
    return definition


def _validated[M: (RoleDefinition, AgentCeiling, SlotRule)](
    path: Path, where: str, model: type[M], entry: dict[Any, Any]
) -> M:
    try:
        return model.model_validate(entry)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(map(str, e['loc']))}: {e['msg']} (got {e['input']!r})"
            for e in error.errors()
        )
        raise InvalidRoleDefinition(f"{path}: {where}: {problems}") from error
