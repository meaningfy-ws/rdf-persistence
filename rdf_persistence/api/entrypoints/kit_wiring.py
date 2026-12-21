"""What ``ServiceKit`` is built from: the objects its constructor wires together (split-the-api-kit D-2, DD-9).

``wire`` builds them from the constructor's arguments and returns them as ``KitParts``; the face
assigns each to the attribute of the same name. ``Gate`` and ``CallerSessions`` take the kit itself, so
the face builds them. This module never imports the kit.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import cast

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel

from rdf_persistence.access.domain.generated import rp_access, rp_tenancy
from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.identity import Identity
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.entrypoints.kit_arguments import (
    checked_refusal_problems,
    file_reads,
    identity_or_none_wired,
    toolkit_store,
    workflows_of,
)
from rdf_persistence.api.entrypoints.kit_arguments import write_transformers as transformers_of
from rdf_persistence.api.entrypoints.kit_sparql import gated_sparql
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.gated_sparql import GatedSparql
from rdf_persistence.collaboration.domain.generated import (
    rp_collections,
    rp_discussion,
    rp_workflow,
)
from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidators,
    DeleteValidators,
)
from rdf_persistence.collaboration.services.rule_types import (
    AggregateValidator,
    DeleteValidator,
    WriteTransformer,
)
from rdf_persistence.collaboration.services.schema_sessions import schema_invariants
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.domain.generated import rp_core
from rdf_persistence.core.services.artifacts import CONTEXT_FILE
from rdf_persistence.events.services.event_hub import EventHub
from rdf_persistence.events.services.events import EventBus, context_link
from rdf_persistence.events.services.relay import Relay
from rdf_persistence.files.domain.generated import rp_files
from rdf_persistence.files.services.file_classes import FileClasses
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.domain.layout import system_database_name
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iri_policy import IdSource
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.migrations.services.migrations import chain_of, current_version
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import (
    GeneratedModels,
    Mapper,
    generated_models_of,
)
from rdf_persistence.persistence.services.session_scope import OnCommit
from rdf_persistence.persistence.services.store import Store, ToolkitStore
from rdf_persistence.provenance.domain.generated import rp_provenance
from rdf_persistence.schema.services.schema_families import write_set
from rdf_persistence.schema.services.served_structure import (
    iri_types,
    root_paths,
    tenant_access_class,
    whole_class_iris,
)
from rdf_persistence.schema.services.service_views import service_view
from rdf_persistence.schema.services.vocabulary import TOOLKIT_MIGRATIONS, metamodel
from rdf_persistence.tenancy.services.tenancy import (
    GrantValidator,
    RootValidator,
    Tenancy,
)
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessionOptions


@dataclass(frozen=True)
class KitParts:
    """The objects ``wire`` builds; the face of the kit keeps each as the attribute of the same name."""

    refusal_problems: tuple[type[BaseModel], ...]
    view: SchemaView
    toolkit: ToolkitSettings
    chains: tuple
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
    dependence: tuple
    wholes: frozenset
    schema_folder: Path
    write_set: list
    tenancy: Tenancy
    aggregates: Aggregates
    event_bus: EventBus | None
    hub: EventHub
    relay: Relay
    sparql: GatedSparql


def _wrapped_stores(
    store: Store, default_store: ToolkitStore, stores: Mapping[str, Store]
) -> dict[int, ToolkitStore]:
    """One wrapper per raw store, so Tenancy's identity check sees a store wired twice (PD-16)."""
    wrapped = {id(store): default_store}
    for other in stores.values():
        wrapped.setdefault(id(other), toolkit_store(other))
    return wrapped


def _body_limits(settings: ServiceSettings) -> tuple[int, int]:
    """The settings' body and restore limits, which ``ServiceSettings`` defaults."""
    assert settings.max_body_bytes is not None, "ServiceSettings defaults it"
    assert settings.max_restore_bytes is not None, "ServiceSettings defaults it"
    return settings.max_body_bytes, settings.max_restore_bytes


def _context_url(settings: ServiceSettings, prefix: str) -> str:
    """The URL of the JSON-LD context, from the service's own base, never from a request: a Host header is the caller's to forge."""
    mounted = prefix.strip("/")
    return f"{settings.base}{mounted + '/' if mounted else ''}{CONTEXT_FILE}"


def wire(
    *,
    schema: Path,
    generated: ModuleType,
    store: Store,
    files: FileStore,
    identity: Identity | None,
    verifier: TokenVerifier,
    rules: AccessRules | AccessPolicy,
    settings: ServiceSettings,
    migrations: Path,
    prefix: str,
    id_source: IdSource,
    grant_validators: Sequence[GrantValidator],
    root_validators: Sequence[RootValidator],
    aggregate_validators: Mapping[str, Sequence[AggregateValidator]],
    delete_validators: Mapping[str, Sequence[DeleteValidator]],
    write_transformers: Mapping[str, Sequence[WriteTransformer]],
    workflows: Sequence[Path] | Workflows,
    stores: Mapping[str, Store],
    event_bus: EventBus | None,
    toolkit: ToolkitSettings | None,
    refusal_problems: Iterable[type[BaseModel]],
    on_commit: OnCommit,
) -> KitParts:
    """Build what ``ServiceKit`` holds from the constructor's arguments; ``on_commit`` is the sessions' hook.

    The arguments are the constructor's of the same names (see ``ServiceKit.__init__`` for what each
    does and what is raised); ``on_commit`` is the kit's ``KitEvents.publish``.
    """
    checked_problems = checked_refusal_problems(refusal_problems)
    view = service_view(schema)
    toolkit_settings = toolkit or ToolkitSettings()
    chains = (
        chain_of(metamodel(), TOOLKIT_MIGRATIONS),
        chain_of(view, migrations),
    )
    listings = Listings(view)
    default_store = toolkit_store(store)
    wrapped = _wrapped_stores(store, default_store, stores)
    iris = Iris(settings, *iri_types(view), id_source=id_source)
    iris.require_roots_apart(root_paths(view))
    policy = (
        (rules if isinstance(rules, AccessPolicy) else AccessPolicy.from_rules(rules))
        .with_iris(iris)
        .with_slot_rules(view)
    )
    max_body_bytes, max_restore_bytes = _body_limits(settings)
    reads = file_reads(files, view, settings)
    generated_folder = Path(next(iter(generated.__path__)))
    documents = Documents(view, generated_folder, iris, limits=toolkit_settings.limits)
    documents.require_frames()
    models = generated_models_of(
        generated,
        rp_access,
        rp_core,
        rp_tenancy,
        rp_collections,
        rp_discussion,
        rp_files,
        rp_provenance,
        rp_workflow,
    )
    mapper = Mapper(view, models, limits=toolkit_settings.limits, expand_iri=documents.expand_iri)
    kept_workflows = workflows_of(workflows, view, policy.rules)
    invariants = schema_invariants(view, toolkit_settings.limits)
    dependence = tuple(invariants.dependence)
    schema_folder = schema.parent
    access_class = cast(type[TenantAccess], models.named(tenant_access_class(view).name))
    tenancy = Tenancy(
        default_store,
        files,
        settings,
        mapper=mapper,
        root_class=models.named(documents.tenant_root.name),
        access_class=access_class,
        rules=policy.rules,
        iris=iris,
        invariants=invariants,
        sessions=TenantSessionOptions(
            listings=listings,
            guards=WriteGuards(
                mapper,
                models,
                listings,
                kept_workflows,
                validators=AggregateValidators(
                    view, aggregate_validators, schema_folder, files=reads
                ),
                delete_validators=DeleteValidators(
                    view, delete_validators, schema_folder, files=reads
                ),
            ),
            on_commit=on_commit,
            limits=toolkit_settings.limits,
        ),
        grant_validators=grant_validators,
        root_validators=root_validators,
        stamps=[(schema_id, current_version(chain)) for schema_id, chain in chains],
        stores={name: wrapped[id(other)] for name, other in stores.items()},
    )
    aggregates = Aggregates(
        documents,
        tenancy,
        iris,
        transformers=transformers_of(
            write_transformers,
            schema_folder,
            view=view,
            models=models,
            mapper=mapper,
            tenant_root=documents.tenant_root.name,
            files=reads,
        ),
    )
    hub = EventHub(events=toolkit_settings.events)
    return KitParts(
        sparql=gated_sparql(view, documents, tenancy, iris, toolkit_settings),
        refusal_problems=checked_problems,
        view=view,
        toolkit=toolkit_settings,
        chains=chains,
        listings=listings,
        store=default_store,
        files=files,
        file_classes=FileClasses(view, settings),
        identity=identity_or_none_wired(identity),
        verifier=verifier,
        iris=iris,
        policy=policy,
        settings=settings,
        context_url=_context_url(settings, prefix),
        max_body_bytes=max_body_bytes,
        max_restore_bytes=max_restore_bytes,
        system_database=system_database_name(settings.prefix),
        generated_folder=generated_folder,
        documents=documents,
        mapper=mapper,
        models=models,
        workflows=kept_workflows,
        dependence=dependence,
        wholes=whole_class_iris(dependence),
        schema_folder=schema_folder,
        write_set=write_set(view, schema_folder),
        tenancy=tenancy,
        aggregates=aggregates,
        event_bus=event_bus,
        hub=hub,
        relay=Relay(
            tenancy,
            view,
            models,
            mapper,
            event_bus,
            hub,
            deployment=settings.deployment or "",
            context=context_link(settings.public_url, prefix),
            events=toolkit_settings.events,
        ),
    )
