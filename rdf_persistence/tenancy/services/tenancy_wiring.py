"""The parts a ``Tenancy`` is built from, wired in one place (split-the-themes D-9, DD-4).

``Tenancy.__init__`` hands its arguments here and assigns what comes back, so the face keeps the
members and ``store_wiring`` keeps the check of the stores.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from functools import partial

from pydantic import BaseModel

from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.domain.layout import (
    stamps_graph_iri,
    system_database_name,
    toolkit_principal_iri,
)
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_scope import SessionInvariants
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services.comment_classes import comment_class_iris
from rdf_persistence.schema.services.served_structure import aggregate_keys, root_paths
from rdf_persistence.tenancy.services.access_records import AccessRecords
from rdf_persistence.tenancy.services.application_database import ApplicationDatabase
from rdf_persistence.tenancy.services.store_wiring import checked_stores
from rdf_persistence.tenancy.services.tenant_lifecycle import TenantLifecycle
from rdf_persistence.tenancy.services.tenant_resources import TenantResources
from rdf_persistence.tenancy.services.tenant_restore import TenantRestore
from rdf_persistence.tenancy.services.tenant_roots import TenantRoots, plain, run_validators
from rdf_persistence.tenancy.services.tenant_routing import DEFAULT_STORE, TenantRouting
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessionOptions, TenantSessions

# the face's own ``tenant_session``: the roots open sessions through it
TenantSession = Callable[..., AbstractAsyncContextManager[Session]]


@dataclass(frozen=True)
class TenancyParts:
    """What ``Tenancy`` is made of: its names and its parts, wired to one another."""

    iris: Iris
    system: str
    toolkit: Principal
    routing: TenantRouting
    sessions: TenantSessions
    records: AccessRecords
    application: ApplicationDatabase
    roots: TenantRoots
    resources: TenantResources
    lifecycle: TenantLifecycle
    restore: TenantRestore


def wire_parts(  # the arguments of ``Tenancy.__init__``, passed on by name (D-9)
    store: Store,
    files: FileStore,
    settings: ServiceSettings,
    *,
    mapper: Mapper,
    root_class: type[BaseModel],
    access_class: type[TenantAccess],
    rules: AccessRules,
    iris: Iris | None,
    invariants: SessionInvariants,
    sessions: TenantSessionOptions,
    grant_validators: Sequence[Callable[..., None]],
    root_validators: Sequence[Callable[..., None]],
    stamps: Sequence[tuple[str, str]],
    stores: Mapping[str, Store],
    tenant_session: TenantSession,
    log: logging.Logger,
) -> TenancyParts:
    """The parts of a tenancy over ``store``, the routing first, then the records that remember through it.

    Raises:
        ValueError: ``invariants`` has keys other than the schema's own (they are derived from ``mapper``),
            or a store name is refused (``checked_stores``).
        InvalidIri: a root's IRIs can be the comment activity graph, or no session could store the root under
            the ``activity_template``.
    """
    keys = aggregate_keys(mapper.view)
    if invariants.keys and list(invariants.keys) != keys:
        raise ValueError(
            "Tenancy derives the unique keys from its mapper: pass invariants without keys or "
            "with the schema's own"
        )
    # not DEFAULT_IRIS: resource names need the settings' prefix, which DEFAULT_IRIS lacks (PD-12j)
    iris = iris or Iris(settings)
    iris._require_roots_usable(root_paths(mapper.view))
    system = system_database_name(settings.prefix)
    toolkit = Principal(id=str(toolkit_principal_iri(settings.base)))
    stamps_graph = stamps_graph_iri(settings.base)
    routing = TenantRouting(checked_stores(store, stores, access_class, DEFAULT_STORE))
    opened = TenantSessions(
        mapper=mapper,
        iris=iris,
        clock=sessions.clock,
        keys=keys,
        system=system,
        listings=sessions.listings,
        guards=sessions.guards,
        dependent_records=invariants.dependent_records,
        on_commit=sessions.on_commit,  # the sessions of tenant and application databases, never the system's
        removals=invariants.removals,  # the refusal of removals, given to every session (PD-7)
        dependence=invariants.dependence,
        limits=sessions.limits,
        comment_classes=comment_class_iris(mapper.view),
    )
    records = AccessRecords(
        store=store,
        system=system,
        iris=iris,
        mapper=mapper,
        access_class=access_class,
        # the roles a grant may name, judged under this tenancy's IRI policy (consumer-gap-fixes D-4)
        rules=rules.with_iris(iris),
        check_grants=partial(run_validators, plain(grant_validators)),
        sessions=opened,
        toolkit=toolkit,
        creator_role=settings.creator_role,
        remember=routing.remember,
    )
    application = ApplicationDatabase(
        mapper.view, prefix=settings.prefix, iris=iris, store=store, sessions=opened
    )
    roots = TenantRoots(
        mapper=mapper,
        root_class=root_class,
        iris=iris,
        root_validators=root_validators,
        tenant_session=tenant_session,
        records=records,
    )
    resources = TenantResources(
        store=store,
        files=files,
        system=system,
        iris=iris,
        stores=routing.stores(),
        stamps=stamps,  # (schema id, current version) of each chain, written to a new database (PD-10)
        stamps_graph=stamps_graph,
        has_record=records.has_record,
        application_name=application.name,
        log=log,
    )
    lifecycle = TenantLifecycle(
        store=store,
        files=files,
        system=system,
        iris=iris,
        toolkit=toolkit,
        sessions=opened,
        routing=routing,
        records=records,
        roots=roots,
        resources=resources,
        log=log,
    )
    restore = TenantRestore(
        store=store,
        files=files,
        system=system,
        iris=iris,
        base=settings.base,
        stamps=stamps,
        stamps_graph=stamps_graph,
        sessions=opened,
        routing=routing,
        records=records,
        roots=roots,
        application=application,
        resources=resources,
        log=log,
    )
    return TenancyParts(
        iris,
        system,
        toolkit,
        routing,
        opened,
        records,
        application,
        roots,
        resources,
        lifecycle,
        restore,
    )
