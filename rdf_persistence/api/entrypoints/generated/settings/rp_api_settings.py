from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal as _Decimal
from enum import Enum as _Enum
from typing import (
    Any as _Any,
    ClassVar as _ClassVar,
    Literal as _Literal,
    Optional as _Optional,
    Union as _Union
)

from pydantic import (
    BaseModel as _BaseModel,
    ConfigDict as _ConfigDict,
    Field as _Field,
    RootModel as _RootModel,
    SerializationInfo as _SerializationInfo,
    SerializerFunctionWrapHandler as _SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)
from rdf_persistence.access.adapters.generated.settings.rp_access_settings import (
    DirectorySettings,
    JwksSettings
)
from rdf_persistence.core.adapters.generated.rp_core_adapters import (
    HttpSettings,
    LogContext
)
from rdf_persistence.events.adapters.generated.settings.rp_events_settings import EventSettings
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import LimitSettings


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None


class SseSettings(ConfiguredBaseModel):
    "The lifetime, the access check, the keep-alive and the resume window of the events route."
    max_lifetime_seconds: float = _Field(default=300.0, title="Maximum lifetime", description="The seconds an events connection stays open before the client must reconnect.", ge=0.001, le=31536000)
    access_ttl_seconds: float = _Field(default=1.0, title="Access check lifetime", description="The seconds the caller\u0027s access is trusted before an open connection reads it again.", ge=0.001, le=31536000)
    keep_alive_seconds: float = _Field(default=15.0, title="Keep-alive interval", description="The seconds of silence after which the events route sends a comment line.", ge=0.001, le=31536000)
    resume_window_seconds: float = _Field(default=604800, title="Resume window", description="The seconds back from now a client may resume from with its `Last-Event-ID`.", ge=0.001, le=31536000)


class McpSettings(ConfiguredBaseModel):
    "The endpoint of the MCP surface: where it is mounted, the resource and issuers its tokens name, the agent a call acts through, which groups of tools it serves and the largest page."
    path: str = _Field(default="/mcp", title="MCP path", description="Where the MCP endpoint is mounted on the app.")
    resource: _Optional[str] = _Field(default=None, title="MCP resource", description="The canonical URI of the endpoint, the audience of its tokens (RFC 8707) and the `resource` of its metadata.")
    authorization_servers: _Optional[list[str]] = _Field(default=None, title="MCP authorization servers", description="The issuers a client gets tokens from (RFC 9728).")
    agent: _Optional[str] = _Field(default=None, title="MCP agent", description="The agent a call acts through when its token names none.")
    allow_writes: bool = _Field(default=False, title="MCP allow writes", description="Whether the endpoint lists and serves the write group of tools.")
    allow_deletes: bool = _Field(default=False, title="MCP allow deletes", description="Whether the endpoint lists and serves the delete group of tools.")
    max_page: int = _Field(default=50, title="MCP maximum page", description="The largest page a list tool answers.", ge=1, le=200)


class SparqlSettings(ConfiguredBaseModel):
    "The gated SPARQL surface: whether it is mounted, how long, how large and how wide a query may be, and how many run at once in one process."
    enabled: bool = _Field(default=False, title="SPARQL enabled", description="Whether the app mounts the gated SPARQL route.")
    timeout_seconds: int = _Field(default=10, title="SPARQL timeout", description="The most seconds a query runs.", ge=1, le=300)
    max_result_bytes: int = _Field(default=10485760, title="SPARQL maximum result bytes", description="The largest answer passed on.", ge=1)
    max_query_bytes: int = _Field(default=16384, title="SPARQL maximum query bytes", description="The largest query text.", ge=1, le=1048576)
    max_graphs: int = _Field(default=5000, title="SPARQL maximum graphs", description="The most graphs one dataset names.", ge=1)
    max_concurrent: int = _Field(default=4, title="SPARQL maximum concurrent", description="The gated queries running at once in one process.", ge=1, le=64)


class GraphqlSettings(ConfiguredBaseModel):
    "The GraphQL surface: whether it is mounted and the bounds of one query."
    enabled: bool = _Field(default=False, title="GraphQL enabled", description="Whether the app mounts the GraphQL route.")
    max_depth: int = _Field(default=4, title="GraphQL maximum depth", description="The deepest field nesting a query may have.", ge=1, le=10)
    max_aggregates: int = _Field(default=1000, title="GraphQL maximum aggregates", description="The most aggregates one request reads.", ge=1, le=1000)
    max_root_fields: int = _Field(default=10, title="GraphQL maximum root fields", description="The most root fields, aliases included, one query asks.", ge=1, le=50)
    max_query_bytes: int = _Field(default=16384, title="GraphQL maximum query bytes", description="The largest query text; with writes and deletes off, the largest request body.", ge=1, le=1048576)
    max_result_bytes: int = _Field(default=10485760, title="GraphQL maximum result bytes", description="The largest answer, or message of a subscription.", ge=1)
    allow_writes: bool = _Field(default=False, title="GraphQL allow writes", description="Whether the schema offers the create, update and move mutations.")
    allow_deletes: bool = _Field(default=False, title="GraphQL allow deletes", description="Whether the schema offers the delete mutations.")


class ToolkitSettings(ConfiguredBaseModel):
    "Every group of settings; each group is a new instance of its class with its own defaults, never absent."
    http: HttpSettings = _Field(default_factory=HttpSettings, title="HTTP", description="The HTTP client settings.")
    jwks: JwksSettings = _Field(default_factory=JwksSettings, title="JWKS", description="The key cache and signature settings of the token verifier.")
    directory: DirectorySettings = _Field(default_factory=DirectorySettings, title="Directory", description="The user directory settings.")
    events: EventSettings = _Field(default_factory=EventSettings, title="Events", description="The event bus, relay and hub settings.")
    sse: SseSettings = _Field(default_factory=SseSettings, title="Server-sent events", description="The settings of the events route.")
    limits: LimitSettings = _Field(default_factory=LimitSettings, title="Limits", description="The size and count limits.")
    mcp: McpSettings = _Field(default_factory=McpSettings, title="MCP", description="The settings of the MCP surface.")
    sparql: SparqlSettings = _Field(default_factory=SparqlSettings, title="SPARQL", description="The settings of the gated SPARQL surface.")
    graphql: GraphqlSettings = _Field(default_factory=GraphqlSettings, title="GraphQL", description="The settings of the GraphQL surface.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
SseSettings.model_rebuild()
McpSettings.model_rebuild()
SparqlSettings.model_rebuild()
GraphqlSettings.model_rebuild()
ToolkitSettings.model_rebuild()
