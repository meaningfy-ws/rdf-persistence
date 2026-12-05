"""The policy file: the role definitions and the agent ceilings an application supplies as one YAML file.

A file is a list (the role definitions only) or a mapping with the keys ``roles`` and ``agents``.
Every entry is validated against ``rp_access``; the first fault refuses the whole file.
"""

from pathlib import Path

from pydantic import ValidationError

from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    AgentCeiling,
    PolicyDocument,
    RoleDefinition,
    RoleLevel,
)
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition
from rdf_persistence.core.services.yaml_files import read_yaml

_ROLE_KEY = "role"  # the key of a role definition that names the role
_AGENT_KEY = "agent"  # the key of an agent ceiling that names the agent
_KEYS = ("roles", "agents")  # the keys of a policy file that is a mapping


def load_policy(path: Path) -> PolicyDocument:
    """The policy file ``path``, validated against ``rp_access``.

    A list holds role definitions only; a mapping holds ``roles`` and ``agents``, both optional.

    Raises:
        InvalidRoleDefinition: The file cannot be read, is not UTF-8, is not YAML, is nested too
            deeply, gives a key twice, is neither a list nor a mapping, has a mapping key other than
            ``roles`` and ``agents``, an entry is invalid (no actions included), a role is defined
            twice at one level, a role that needs a relation permits ``read``, or an agent is named
            twice; the message names the file and the entry.
    """
    data = read_yaml(path, "policy file", InvalidRoleDefinition)
    if isinstance(data, list):
        return PolicyDocument(roles=_roles(path, data), agents=[])
    if not isinstance(data, dict):
        raise InvalidRoleDefinition(f"{path} must hold a list of role definitions or a mapping")
    for key in data:
        if key not in _KEYS:
            raise InvalidRoleDefinition(
                f"{path}: unknown key {key!r}; a policy file is a list of role definitions or a "
                f"mapping with only {' and '.join(_KEYS)}"
            )
    return PolicyDocument(
        roles=_roles(path, _entries(path, data, "roles")),
        agents=_agents(path, _entries(path, data, "agents")),
    )


def _entries(path: Path, data: dict, key: str) -> list:
    entries = data.get(key) or []
    if not isinstance(entries, list):
        raise InvalidRoleDefinition(f"{path}: {key!r} must be a list")
    return entries


def _roles(path: Path, entries: list) -> list[RoleDefinition]:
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


def _agents(path: Path, entries: list) -> list[AgentCeiling]:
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


def _validated[M: (RoleDefinition, AgentCeiling)](
    path: Path, where: str, model: type[M], entry: dict
) -> M:
    try:
        return model.model_validate(entry)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(map(str, e['loc']))}: {e['msg']} (got {e['input']!r})"
            for e in error.errors()
        )
        raise InvalidRoleDefinition(f"{path}: {where}: {problems}") from error
