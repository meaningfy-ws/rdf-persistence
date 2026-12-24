"""The objects ``wire`` returns, and the small helpers it builds some of them with (oversized-modules D-2)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel

from rdf_persistence.access.services.identity import Identity
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.entrypoints.kit_arguments import toolkit_store
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.gated_sparql import GatedSparql
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.core.domain.generated.rp_core import DependenceLink
from rdf_persistence.core.services.artifacts import CONTEXT_FILE
from rdf_persistence.events.services.event_hub import EventHub
from rdf_persistence.events.services.events import EventBus
from rdf_persistence.events.services.relay import Relay
from rdf_persistence.files.services.file_classes import FileClasses
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.migrations import SchemaChain
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.store import Store, ToolkitStore
from rdf_persistence.tenancy.services.tenancy import Tenancy


@dataclass(frozen=True)
class KitParts:
    """The objects ``wire`` builds; the face of the kit keeps each as the attribute of the same name."""

    refusal_problems: tuple[type[BaseModel], ...]
    view: SchemaView
    toolkit: ToolkitSettings
    chains: tuple[SchemaChain, ...]
    listings: Listings
    store: ToolkitStore
    files: FileStore
    file_classes: FileClasses
    identity: Identity
    verifier: TokenVerifier
    iris: Iris
    policy: AccessPolicy
    settings: ServiceSettings
    context_url: str
    max_body_bytes: int
    max_restore_bytes: int
    system_database: str
    generated_folder: Path
    documents: Documents
    mapper: Mapper
    models: GeneratedModels
    workflows: Workflows
    dependence: tuple[DependenceLink, ...]
    wholes: frozenset[str]
    schema_folder: Path
    write_set: list[str]
    tenancy: Tenancy
    aggregates: Aggregates
    event_bus: EventBus | None
    hub: EventHub
    relay: Relay
    sparql: GatedSparql


def wrapped_stores(
    store: Store, default_store: ToolkitStore, stores: Mapping[str, Store]
) -> dict[int, ToolkitStore]:
    """One wrapper per raw store, so Tenancy's identity check sees a store wired twice (PD-16)."""
    wrapped = {id(store): default_store}
    for other in stores.values():
        wrapped.setdefault(id(other), toolkit_store(other))
    return wrapped


def body_limits(settings: ServiceSettings) -> tuple[int, int]:
    """The settings' body and restore limits, which ``ServiceSettings`` defaults."""
    assert settings.max_body_bytes is not None, "ServiceSettings defaults it"
    assert settings.max_restore_bytes is not None, "ServiceSettings defaults it"
    return settings.max_body_bytes, settings.max_restore_bytes


def context_url(settings: ServiceSettings, prefix: str) -> str:
    """The URL of the JSON-LD context, from the service's own base, never from a request: a Host header is the caller's to forge."""
    mounted = prefix.strip("/")
    return f"{settings.base}{mounted + '/' if mounted else ''}{CONTEXT_FILE}"
