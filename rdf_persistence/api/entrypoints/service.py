"""``install_service``: mounts the generic router on a consumer's FastAPI app (PD-13)."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from functools import partial
from pathlib import Path
from types import ModuleType

from fastapi import FastAPI
from pydantic import BaseModel

from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.identity import Identity
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.file_commit import AfterCommit
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.kit_arguments import service_rules
from rdf_persistence.api.entrypoints.openapi import install_openapi
from rdf_persistence.api.entrypoints.problems import install_problem_handlers
from rdf_persistence.api.entrypoints.route_assembly import build_router, checked_families
from rdf_persistence.api.entrypoints.service_startup import _run_at_startup
from rdf_persistence.api.services.file_hooks import FileHooks, FileValidator
from rdf_persistence.collaboration.services.referrer_naming import located
from rdf_persistence.collaboration.services.rule_types import (
    AggregateValidator,
    DeleteValidator,
    WriteTransformer,
)
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.core.domain.exceptions import InvalidIri
from rdf_persistence.core.domain.lifespan import LIFESPAN_STARTED
from rdf_persistence.events.services.events import EventBus
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iri_policy import IdSource, draw_id
from rdf_persistence.messaging.services.messagebus import MessageBus
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.tenancy.services.tenancy import GrantValidator, RootValidator

__all__ = ["LIFESPAN_STARTED", "install_service", "require_same_principals"]


def install_service(
    app: FastAPI,
    *,
    schema: Path,
    generated: ModuleType,
    store: Store,
    files: FileStore,
    identity: Identity | None = None,
    verifier: TokenVerifier,
    rules: AccessRules | AccessPolicy | Path | None = None,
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
    declined_routes: Collection[str] = (),
    declined_file_classes: Iterable[str] = (),
    file_validators: Mapping[str, Sequence[FileValidator]] = {},
    after_commit: Mapping[str, Sequence[AfterCommit]] = {},
    publish_behaviour: bool = True,
) -> ServiceKit:
    """Serve the application's schema on ``app``: its routes, its problem responses, its start-up.

    ``schema`` is the root LinkML file and ``generated`` the package the generator wrote for it (the
    context, frames and shapes are read from its folder). ``rules`` is the access rules, an
    ``AccessPolicy`` (rules and agent ceilings), or the path of the policy file; left out, the creator
    role holds every action on its tenant, with a warning. The routes are those of the schema now, so a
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

    ``declined_routes`` names the families of toolkit routes the consumer serves itself, among
    ``comments``, ``assignees``, ``files`` and ``tenant-dump``: a declined family has no route and
    no OpenAPI operation. A repeated route of a family points at it in the start-up error.

    ``declined_file_classes`` names the served root classes with the ``StoredFile`` mixin whose file
    routes (upload, content read, content replace, delete) the toolkit does not mount, so the consumer
    serves its own: no route and no OpenAPI operation for them, while the read, listing, referrers and
    collections routes stay, and every other file class keeps its file routes. A consumer route added
    after this call that repeats a file route the toolkit mounted stops the start-up (``ValueError``),
    naming ``declined_file_classes`` and ``declined_routes``. The family ``files`` of ``declined_routes``
    declines the file routes of every class.

    ``file_validators`` maps a file class (``StoredFile``, or a class derived from it, that is or is an
    ancestor of a served root class) to ``FileValidator`` rules, called with ``(file_name, media_type,
    content)`` on every upload and bytes replacement, the most general class's first, before the bytes
    are put. A rule only refuses: ``InvalidBody`` is 422, ``RuleRefusal`` its own problem, any other
    error 500; a result other than ``None`` is a ``TypeError``. A key that is no such class is a
    ``ValueError`` naming it; a rule that is not callable, a ``TypeError``.

    ``after_commit`` maps a file class, keyed as ``file_validators`` (same errors), to ``AfterCommit``
    callbacks, called with a ``FileCommit`` (tenant, aggregate IRI, version, principal and ``change``:
    ``upload``, ``replace`` or ``document``) once an upload, a bytes replacement or a document change
    is committed, the most general class's first, before the answer. A callback that raises is logged
    at ``warning`` (step ``after-commit-failed``) and the answer and the next callback are unchanged;
    a removal calls none.

    ``publish_behaviour`` (default true) serves ``GET /shapes.ttl`` and ``GET /workflows.json``,
    public, beside the context; false mounts and describes neither.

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
        ValueError: ``declined_routes`` names a family other than the four; the message names it.
        ValueError: ``declined_file_classes`` names a class that is no served root class with the
            ``StoredFile`` mixin (the message names the first, sorted), or any class while
            ``declined_routes`` holds ``files``.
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
    declined = checked_families(declined_routes)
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
        rules=service_rules(rules, settings),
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
        declined_moves=declined_moves,
    )
    kit.bus = bus
    kit.file_hooks = FileHooks(
        kit.view,
        file_validators,
        served=(cls.name for cls in kit.documents.aggregates.values()),
        after_commit=after_commit,
    )
    require_same_principals(kit, kit.verifier)
    install_problem_handlers(
        app,
        settings.base,
        partial(located, kit.view, kit.iris),
        refusal_problems=kit.refusal_problems,
    )
    first = len(app.router.routes)
    assembly = build_router(
        kit,
        kit.declined_moves,
        declined,
        frozenset(declined_file_classes),
        publish_behaviour,
    )
    app.include_router(assembly.router, prefix=prefix)
    ours = app.router.routes[first:]
    install_openapi(app, kit, publish_behaviour)
    _run_at_startup(
        app, kit, ours, frozenset((method, prefix + path) for method, path in assembly.file_routes)
    )
    return kit


def require_same_principals(kit: ServiceKit, verifier: TokenVerifier) -> None:
    """Refuse a ``verifier`` (the kit's, or the one ``install_mcp`` is given) that mints principals by another template than the kit's, as ``InvalidIri``: grants would never match (PD-14c)."""
    ours = kit.iris.effective_policy.principal_template
    theirs = verifier.iris.effective_policy.principal_template
    if ours != theirs:
        raise InvalidIri(
            f"the verifier mints principals by {theirs!r}, the settings say {ours!r}: "
            "build the verifier with iris=Iris(settings)"
        )
