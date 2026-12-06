"""``install_service``: mounts the generic router on a consumer's FastAPI app (PD-13)."""

import asyncio
import re
from collections.abc import AsyncIterator, Iterable, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager
from functools import partial
from http import HTTPMethod
from pathlib import Path
from types import ModuleType
from typing import Any

from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from pydantic import BaseModel
from starlette.routing import BaseRoute, compile_path

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.identity import Identity
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.openapi import install_openapi
from rdf_persistence.api.entrypoints.problems import install_problem_handlers
from rdf_persistence.api.entrypoints.route_assembly import build_router
from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidator,
    DeleteValidator,
    WriteTransformer,
)
from rdf_persistence.collaboration.services.referrer_naming import located
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.core.domain.exceptions import InvalidIri
from rdf_persistence.events.services.events import EventBus
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import IdSource, draw_id
from rdf_persistence.messaging.services.messagebus import MessageBus
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.tenancy.services.grant_report import report_grants
from rdf_persistence.tenancy.services.iri_policy_guard import guard_iri_policy
from rdf_persistence.tenancy.services.migration_runner import migrate_shared, migrate_tenants
from rdf_persistence.tenancy.services.sweep import sweep
from rdf_persistence.tenancy.services.tenancy import GrantValidator, RootValidator

_GROUP_NAME = re.compile(r"\(\?P<\w+>")

LIFESPAN_STARTED = "rp_lifespan_started"
"""The ``app.state`` attribute that is true while the lifespan the toolkit installs runs (PD-3)."""


def install_service(
    app: FastAPI,
    *,
    schema: Path,
    generated: ModuleType,
    store: Store,
    files: FileStore,
    identity: Identity | None = None,
    verifier: TokenVerifier,
    rules: AccessRules | AccessPolicy | Path,
    settings: ServiceSettings,
    migrations: Path,
    prefix: str = "",
    id_source: IdSource = draw_id,
    grant_validators: Sequence[GrantValidator] = (),
    root_validators: Sequence[RootValidator] = (),
    aggregate_validators: Mapping[str, Sequence[AggregateValidator]] = {},
    delete_validators: Mapping[str, Sequence[DeleteValidator]] = {},
    write_transformers: Mapping[str, Sequence[WriteTransformer]] = {},
    workflows: Sequence[Path] | Workflows = (),
    bus: MessageBus | None = None,
    stores: Mapping[str, Store] = {},
    event_bus: EventBus | None = None,
    toolkit: ToolkitSettings | None = None,
    refusal_problems: Iterable[type[BaseModel]] = (),
    declined_moves: Iterable[str] = (),
) -> ServiceKit:
    """Serve the application's schema on ``app``: its routes, its problem responses, its start-up.

    ``schema`` is the root LinkML file and ``generated`` the package the generator wrote for it (the
    context, frames and shapes are read from its folder). ``rules`` is the access rules, an
    ``AccessPolicy`` (rules and agent ceilings), or the path of the policy file. The routes are those of the schema now, so a
    class added to it is served after a restart. Start-up creates the system database if it is
    missing, records the IRI policy or refuses to start when it differs from the recorded one
    (``IriPolicyChanged``), creates the application database, migrates the shared databases
    (``MigrationFailed`` stops the start), runs the sweep, then migrates the tenants, before the app
    serves. The policy comes first: the sweep reads the access records through it. The shared
    databases are migrated before the sweep, which decodes the access records in their current shape.
    A tenant whose migration fails is set aside: its requests answer ``503`` (``tenant-behind``) and
    the other tenants are served.

    ``migrations`` is the folder of the application's migration files, one chain for the schema's
    ``version``; the toolkit's own chain ships in the package. Both are checked here, so a bad chain
    stops the service before it serves.

    ``prefix`` is the path the routes are mounted under; the ``Link`` header names the context at
    ``settings.base`` plus that prefix, never at the ``Host`` the request came with. A request body
    may hold at most ``settings.max_body_bytes``. ``id_source`` draws the raw ids of new tenants and
    objects: for tests that need to force a clash; leave it out in a running service.

    ``grant_validators`` and ``root_validators`` are the consumer's own rules on tenant writes: each
    refuses a write by raising ``InvalidBody`` (422), before anything is written (see ``Tenancy``).

    ``aggregate_validators`` maps the name of a class of the schema to the rules a consumer enforces on
    the write of a root of that class, or of a class derived from it, whichever way it is written
    (see ``AggregateValidator``). A key that is not a root class of the schema, or a parent of one,
    stops the start-up (``ValueError``, naming it).

    ``delete_validators`` maps the name of a class to the rules that refuse the removal of a root of
    that class, or of a class derived from it: each is called as ``(old, principal, reader)`` and
    refuses by raising ``Refused``, which the generic delete answers as the 409 ``refused`` problem
    with the message as its ``detail``. They run on
    every removal through a transaction, a cascade's included, and are keyed and checked like
    ``aggregate_validators``.

    ``write_transformers`` maps the name of a class of the schema to the rules that derive fields of the
    body a client sends to the generic create or replace of a root of that class, or of a class derived
    from it (see ``WriteTransformer``). A key that is not a root class of the schema, a parent of one,
    or that no class written through the generic routes is or derives from (the tenant root, a class
    the consumer writes through a session) stops the start-up (``ValueError``, naming it).

    ``workflows`` are the paths of the workflow files, one per workflow, that the classes of the schema
    name with the ``workflow`` annotation. They are checked here, so a bad file stops the service
    before it serves. Pass a ``Workflows`` instead when you need it before the kit exists (to ask
    ``for_class`` for a rule): build it over ``service_view`` of the same schema and the same rules;
    the kit re-checks it (``InvalidWorkflow`` on a mismatch) and keeps that object as ``kit.workflows``.

    ``identity`` is the port to the identity provider's account administration (``kit.identity``). Leave
    it out when the service never administers accounts: ``kit.identity`` is then a ``NoIdentity``, whose
    every method raises ``IdentityNotWired`` (a 500 ``internal-error`` in a route).

    ``bus`` is the message bus the commits of tenant and application databases are published to; it is
    ``kit.bus``, which the consumer may also set later, once the handlers' dependencies exist.

    ``store`` is the ``default`` store, which holds the system database and the tenants the generic
    ``POST`` creates (DEC-1). ``stores`` are further stores by name; a consumer creates a tenant on one
    with ``kit.tenancy.create(..., store=name)``. A name is never ``default``, and one ``Store`` object is
    wired once. Start-up refuses (``StoreNotWired``) an access record that names a store not wired here,
    before any route is served.

    ``event_bus`` carries the commits to the other deployments (aggregate-events). Its consumer starts
    with the app, with ``kit.receive``, and stops with it. Every commit is relayed (to the live
    subscribers too) whether or not there is an event bus.

    ``toolkit`` holds the deployment values of the toolkit's own pieces (a fresh ``ToolkitSettings``,
    every default, unless given): the kit gives ``limits`` to its documents, mapper and restore,
    ``events`` to its hub and relay, and the events route its ``sse``. The ``http``, ``jwks`` and
    ``directory`` groups are for the adapters your composition root builds.

    ``refusal_problems`` are the classes of problem a rule may refuse with, by raising ``RuleRefusal``:
    each is a subclass of ``Problem`` (else ``TypeError``, naming it). Every write that runs the rules
    (the generic create, replace and every other guarded write) answers a refusal whose problem is
    exactly one of them, at 409 or 422, as the rule built it, extra fields included; any other
    refusal is a 500 ``internal-error``, logged once. They are listed in the OpenAPI document: as
    component schemas, in the ``409`` and ``422`` of the generic create and replace, and in every
    operation's ``default``.

    ``declined_moves`` names the served root classes under a workflow whose ``POST …/transitions`` the
    toolkit does not mount, so the consumer serves its own: the ``GET`` history stays, and a ``POST``
    with no consumer route answers 405. A consumer route added after this call that repeats the
    method and path of a route the toolkit mounted stops the start-up (``ValueError``): decline the
    move first to serve your own on its path.

    Returns the kit the routes share, for the consumer's own routes: its ``tenancy``, ``store``,
    ``files`` and ``identity``, and ``require`` and ``require_aggregate``, the token and access check
    of the toolkit's routes.

    Raises:
        ValueError: A class of ``refusal_problems`` is named like a component schema of the document,
            like another listed class or like one FastAPI names (``HTTPValidationError``,
            ``ValidationError``); or a definition it brings has one of FastAPI's two names (any
            body) or the name of a component already there with another body; the message names
            it. An equal shared definition is listed once.
        ValueError: A key of ``aggregate_validators`` or ``delete_validators`` is not a root class or a parent of one.
        ValueError: A key of ``write_transformers`` is not a root class or a parent of one, or no class
            the generic routes write is or derives from it (the message names the key).
        ValueError: ``stores`` has the key ``default``, or one ``Store`` object is wired under two names
            (the default included); the message names the key.
        ValueError: ``declined_moves`` names a class that is no served root class under a workflow;
            the message names it.
        ValueError: ``event_bus`` is given and ``settings.deployment`` is empty: the deployments
            could not tell their own messages from the others'.
        ValueError: (at start-up) a route added after this call has the method and path (parameter
            names aside) of a route the toolkit mounted; the message names both, and, for the move,
            ``declined_moves``. Nothing is created before it.
        StoreNotWired: (at start-up) an access record names a store that is not wired.
        InvalidIri: the verifier mints principals by another ``principal_template`` than ``settings``
            say (build it with ``iris=Iris(settings)``).
        InvalidRoleDefinition: ``rules`` is a file that is not a valid list of role definitions;
            the message names the entry.
        InvalidWorkflow: A workflow file is not valid, or a class of the schema names a workflow no
            file defines; the message names the file or the workflow and the element.
        InvalidMigration: A chain of migration files is not valid (a fork, a gap, a file that does not
            load); the message names the files.
        IriPolicyChanged: (at start-up) ``settings.iri_policy`` differs from the recorded policy.
        MigrationFailed: (at start-up) a migration of the system or the application database failed.
        LookupError: The schema has no tenant root class, or no (or several) access record classes.
        OSError: The generated folder lacks the context, the shapes, a frame or the OpenAPI components.
    """
    if event_bus is not None and not settings.deployment:
        raise ValueError(
            "an event bus needs settings.deployment: it names the origin of each message"
        )
    kit = ServiceKit(
        schema=schema,
        generated=generated,
        store=store,
        files=files,
        identity=identity,
        verifier=verifier,
        rules=AccessPolicy.from_document(load_policy(rules)) if isinstance(rules, Path) else rules,
        settings=settings,
        migrations=migrations,
        prefix=prefix,
        id_source=id_source,
        grant_validators=grant_validators,
        root_validators=root_validators,
        aggregate_validators=aggregate_validators,
        delete_validators=delete_validators,
        write_transformers=write_transformers,
        workflows=workflows,
        stores=stores,
        event_bus=event_bus,
        toolkit=toolkit,
        refusal_problems=refusal_problems,
    )
    kit.bus = bus
    _require_same_principals(kit)
    install_problem_handlers(
        app,
        settings.base,
        partial(located, kit.view, kit.iris),
        refusal_problems=kit.refusal_problems,
    )
    first = len(app.router.routes)
    app.include_router(build_router(kit, frozenset(declined_moves)), prefix=prefix)
    ours = app.router.routes[first:]
    install_openapi(app, kit)
    _run_at_startup(app, kit, ours)
    return kit


def _require_same_principals(kit: ServiceKit) -> None:
    """Refuse a verifier that mints principals by another template than the kit's: grants would never match (PD-14c)."""
    ours = kit.iris.effective_policy.principal_template
    theirs = kit.verifier.iris.effective_policy.principal_template
    if ours != theirs:
        raise InvalidIri(
            f"the verifier mints principals by {theirs!r}, the settings say {ours!r}: "
            "build the verifier with iris=Iris(settings)"
        )


def _route_keys(routes: Sequence[BaseRoute]) -> Iterator[tuple[tuple[str, str], str]]:
    """``((method, compiled path), full path)`` of each route of ``routes``, mounts and routes with no method left out."""
    for context in iter_route_contexts(routes):
        if context.path is None or context.methods is None:
            continue
        pattern = _GROUP_NAME.sub("(", compile_path(context.path)[0].pattern)
        for method in sorted(context.methods):
            yield (method, pattern), context.path


def _refuse_shadowed(routes: Sequence[BaseRoute], ours: Sequence[BaseRoute]) -> None:
    """Refuse a route after the toolkit's whose method and path repeat one of the toolkit's: it is never reached (DEC-3, DEC-4)."""
    last = next(i for i, route in enumerate(routes) if route is ours[-1])
    mine = dict(_route_keys(ours))
    for key, path in _route_keys(routes[last + 1 :]):
        if key in mine:
            method = key[0]
            hint = (
                "; decline it with declined_moves"
                if method == HTTPMethod.POST and mine[key].endswith("/transitions")
                else ""
            )
            raise ValueError(
                f"{method} {path} repeats {mine[key]}, which the toolkit serves; "
                f"a route added after install_service is never reached{hint}"
            )


def _run_at_startup(app: FastAPI, kit: ServiceKit, ours: Sequence[BaseRoute]) -> None:
    """Make the app's lifespan refuse a shadowed route, create the system database, guard the IRI policy, create the application database, migrate the shared databases, sweep and migrate the tenants (PD-9), then run the app's own."""
    inner = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(scope_app: FastAPI) -> AsyncIterator[Any]:
        _refuse_shadowed(app.router.routes, ours)
        await kit.tenancy.ensure_system_database()
        await guard_iri_policy(kit.store, kit.tenancy, kit.settings)
        await kit.tenancy.ensure_application_database()
        regranted = await migrate_shared(kit.tenancy, kit.store, kit.chains)
        await report_grants(kit.tenancy, kit.rules)
        await sweep(kit.tenancy, kit.store, kit.files, kit.settings)
        await migrate_tenants(kit.tenancy, kit.store, kit.chains)
        if regranted:
            await kit.release_assignees_everywhere()
        if kit.event_bus is not None:
            await kit.event_bus.start(kit.receive)
        relay = asyncio.create_task(kit.relay.run())
        try:
            async with inner(scope_app) as state:
                setattr(scope_app.state, LIFESPAN_STARTED, True)
                yield state
        finally:
            setattr(scope_app.state, LIFESPAN_STARTED, False)
            relay.cancel()
            await asyncio.gather(relay, return_exceptions=True)
            if kit.event_bus is not None:
                await kit.event_bus.close()

    app.router.lifespan_context = lifespan
