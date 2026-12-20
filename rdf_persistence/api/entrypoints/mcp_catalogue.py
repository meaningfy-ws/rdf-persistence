"""The MCP tools a service lists, built from its schema when it starts (mcp-surface D-6, DD-3).

The catalogue holds the tools of the groups the settings switch on, a description of each served
class, and the call function of each listed tool. A tool's name and description are toolkit constants
and the schema's class names and descriptions: never stored data (DEC-7). Stage 1 defines the read
group; a later group adds rows to ``TOOLS`` and nothing else.
"""

from collections.abc import Awaitable, Callable, Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal
from weakref import WeakKeyDictionary

from mcp import MCPError
from mcp.types import INVALID_PARAMS, Tool, ToolAnnotations
from pydantic import BaseModel

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregatePage,
    AggregateRead,
    ClassArguments,
    ClassDescription,
    CreateArguments,
    DeleteArguments,
    Deleted,
    ListArguments,
    LookupArguments,
    LookupPage,
    MoveArguments,
    ReadArguments,
    ReplaceArguments,
    TenantPageArguments,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import McpSettings
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.openapi_components import component_roots
from rdf_persistence.api.services.components import component_schemas, served_folders
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page
from rdf_persistence.schema.services.schema_structure import is_service_written, stored_file_class

type Call = Callable[[ServiceKit, VerifiedCaller, BaseModel], Awaitable[BaseModel]]

LIST_TENANTS = "list_tenants"
DESCRIBE_CLASS = "describe_class"
LIST_AGGREGATES = "list_aggregates"
READ_AGGREGATE = "read_aggregate"
LOOKUP = "lookup"
CREATE_AGGREGATE = "create_aggregate"
REPLACE_AGGREGATE = "replace_aggregate"
MOVE_AGGREGATE = "move_aggregate"
DELETE_AGGREGATE = "delete_aggregate"

CLASS_NAME = "class_name"
CLASS_NAMES = "class_names"
PROPERTIES = "properties"
ITEMS = "items"
ARRAY = "array"
FIRST_SENTENCE_END = ". "


type Group = Literal["read", "write", "delete"]  # a set of tools one setting switches on (DEC-6)
READ: Group = "read"
WRITE: Group = "write"
DELETE: Group = "delete"


@dataclass(frozen=True)
class ToolRow:
    """What one tool is: its name, group, argument and result classes and its description."""

    name: str
    group: Group
    arguments: type[BaseModel]
    result: type[BaseModel]
    description: str


TOOLS: tuple[ToolRow, ...] = (
    ToolRow(
        LIST_TENANTS,
        READ,
        TenantPageArguments,
        Page,
        "List the tenants the caller may read, one page at a time.",
    ),
    ToolRow(
        DESCRIBE_CLASS,
        READ,
        ClassArguments,
        ClassDescription,
        "Describe a served class: its description, whether it is writable, its workflow states "
        "and the JSON Schema of its body.",
    ),
    ToolRow(
        LIST_AGGREGATES,
        READ,
        ListArguments,
        AggregatePage,
        "List the aggregates of one class in a tenant that the caller may read, one page at a time.",
    ),
    ToolRow(
        READ_AGGREGATE,
        READ,
        ReadArguments,
        AggregateRead,
        "Read one aggregate by its IRI, with its version and the actions the caller may take on it.",
    ),
    ToolRow(
        LOOKUP,
        READ,
        LookupArguments,
        LookupPage,
        "Find aggregates in a tenant by text: an exact IRI, or text contained in their labels and the slots marked for lookup, optionally limited to some classes.",
    ),
    ToolRow(
        CREATE_AGGREGATE,
        WRITE,
        CreateArguments,
        AggregateRead,
        "Create an aggregate of a writable class in a tenant from its JSON document.",
    ),
    ToolRow(
        REPLACE_AGGREGATE,
        WRITE,
        ReplaceArguments,
        AggregateRead,
        "Replace an aggregate by a new JSON document, naming the version that was read.",
    ),
    ToolRow(
        MOVE_AGGREGATE,
        WRITE,
        MoveArguments,
        AggregateRead,
        "Move an aggregate along its workflow to a state, naming the version that was read; a comment is optional.",
    ),
    ToolRow(
        DELETE_AGGREGATE,
        DELETE,
        DeleteArguments,
        Deleted,
        "Delete an aggregate, naming the version that was read; a class that is still referred to may refuse.",
    ),
)


def _first_sentence(text: str) -> str:
    """The text up to its first sentence end, which stays."""
    text = " ".join(text.split())
    end = text.find(FIRST_SENTENCE_END)
    return text if end < 0 else text[: end + 1]


def _groups_on(settings: McpSettings) -> frozenset[Group]:
    """The groups the settings switch on: the read group always."""
    return frozenset(
        {READ}
        | ({WRITE} if settings.allow_writes else set())
        | ({DELETE} if settings.allow_deletes else set())
    )


def _class_name_nodes(schema: dict[str, Any]) -> list[dict[str, Any]]:
    """The nodes of ``schema`` that name one class: ``class_name``, and the items of ``class_names``."""
    properties = schema.get(PROPERTIES, {})
    nodes: list[dict[str, Any]] = []
    if CLASS_NAME in properties:
        nodes.append(properties[CLASS_NAME])
    if CLASS_NAMES in properties:
        node = properties[CLASS_NAMES]
        arrays = [node, *node.get("anyOf", [])]
        nodes.extend(a[ITEMS] for a in arrays if a.get("type") == ARRAY and ITEMS in a)
    return nodes


def _input_schema(row: ToolRow, served: Mapping[str, str]) -> dict[str, Any]:
    """The argument class's schema, its class names limited to the ``served`` ones, each described."""
    schema = deepcopy(row.arguments.model_json_schema(by_alias=True))
    for node in _class_name_nodes(schema):
        node["enum"] = list(served)
        node["description"] = "\n".join(f"{name}: {line}".rstrip() for name, line in served.items())
    return schema


def _annotations(group: Group) -> ToolAnnotations:
    """Read tools are read-only; a write tool changes without destroying; every tool is closed-world."""
    match group:
        case "read":
            return ToolAnnotations(read_only_hint=True, open_world_hint=False)
        case "write":
            return ToolAnnotations(
                read_only_hint=False, destructive_hint=False, open_world_hint=False
            )
        case "delete":
            return ToolAnnotations(
                read_only_hint=False, destructive_hint=True, open_world_hint=False
            )


class Catalogue:
    """The tools of a service, the description of its served classes and the call of each tool."""

    def __init__(
        self,
        tools: list[Tool],
        classes: Mapping[str, ClassDescription],
        calls: Mapping[str, Call],
    ) -> None:
        self.tools = tools
        self.classes = classes
        self._calls = {tool.name: calls[tool.name] for tool in tools}

    def call(self, name: str) -> Call:
        """The call of the listed tool ``name``.

        Raises:
            MCPError: ``INVALID_PARAMS`` when no listed tool has that name (unknown, or its group is off).
        """
        try:
            return self._calls[name]
        except KeyError:
            raise MCPError(INVALID_PARAMS, f"unknown tool {name}") from None


_DESCRIBED: WeakKeyDictionary[ServiceKit, dict[str, ClassDescription]] = WeakKeyDictionary()


def described_classes(kit: ServiceKit) -> Mapping[str, ClassDescription]:
    """A description of each served class, by name: built once per kit, read by the catalogue and ``describe_class``."""
    if kit not in _DESCRIBED:
        _DESCRIBED[kit] = _describe_classes(kit)
    return _DESCRIBED[kit]


def _describe_classes(kit: ServiceKit) -> dict[str, ClassDescription]:
    """A description of each served class, by name, from the schema and the published components."""
    schemas = component_schemas(served_folders(), kit.generated_folder, component_roots(kit))
    stored_file = stored_file_class(kit.view)
    described: dict[str, ClassDescription] = {}
    for cls in sorted(kit.documents.aggregates.values(), key=lambda c: c.name):
        workflow = kit.workflows.for_class(cls.name)
        described[cls.name] = ClassDescription(
            class_name=cls.name,
            description=cls.description,
            writable=not is_service_written(kit.view, cls, stored_file=stored_file),
            workflow_states=None if workflow is None else list(workflow.workflow_states),
            body_schema=schemas[cls.name],
        )
    return described


def build_catalogue(kit: ServiceKit, settings: McpSettings, calls: Mapping[str, Call]) -> Catalogue:
    """The catalogue of ``kit``'s service for the groups ``settings`` switch on.

    ``calls`` maps each tool's name to its call function; a tool of the groups with no call is not
    listed (a stage adds calls, never rows).
    """
    classes = described_classes(kit)
    served = {
        name: _first_sentence(described.description or "") for name, described in classes.items()
    }
    groups = _groups_on(settings)
    rows = [row for row in TOOLS if row.group in groups and row.name in calls]
    writable = {name: line for name, line in served.items() if classes[name].writable}
    tools = [
        Tool(
            name=row.name,
            description=row.description,
            input_schema=_input_schema(row, writable if row.name == CREATE_AGGREGATE else served),
            output_schema=row.result.model_json_schema(by_alias=True),
            annotations=_annotations(row.group),
        )
        for row in rows
    ]
    return Catalogue(tools, classes, calls)
