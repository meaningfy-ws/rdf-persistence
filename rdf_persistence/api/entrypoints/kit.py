"""What the routes share: the ports, the settings, and the pieces built from the application's schema (PD-13)."""

import logging
from collections.abc import AsyncIterator, Callable, Iterable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from datetime import timedelta
from functools import partial
from pathlib import Path
from types import ModuleType
from typing import BinaryIO, cast

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel, ValidationError
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated import rp_access, rp_tenancy
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantAccess,
    TenantState,
    TenantSweepReport,
)
from rdf_persistence.access.services.access import AccessRules, load_caller_access
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.identity import Identity, NoIdentity
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.assignee_release import release_everywhere
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.caller_sessions import CallerSessions
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    LookupItem,
    LookupPage,
    Problem,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.services import file_removal
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.lookup import DEFAULT_LIMIT, Lookups
from rdf_persistence.collaboration.domain.generated import (
    rp_collections,
    rp_discussion,
    rp_workflow,
)
from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidator,
    AggregateValidators,
    DeleteValidator,
    DeleteValidators,
    WriteTransformer,
    WriteTransformers,
)
from rdf_persistence.collaboration.services.assignments import Assignments
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.schema_sessions import schema_invariants
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.collaboration.services.write_guards import WriteGuards
from rdf_persistence.core.adapters.generated.rp_core_adapters import LogContext
from rdf_persistence.core.adapters.telemetry import error_type, log_extra
from rdf_persistence.core.domain.exceptions import (
    DatabaseGone,
    MessageLimitExceeded,
    NotFound,
    StoreNotWired,
)
from rdf_persistence.core.domain.generated import rp_core
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.services.artifacts import CONTEXT_FILE
from rdf_persistence.events.adapters.generated.rp_events_adapters import EventEnvelope
from rdf_persistence.events.services.event_hub import EventHub
from rdf_persistence.events.services.events import EventBus, context_link
from rdf_persistence.events.services.relay import Relay
from rdf_persistence.files.domain.generated import rp_files
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.domain.layout import graph_iri, system_database_name
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iris import IdSource, Iris, draw_id
from rdf_persistence.messaging.services.messagebus import MessageBus
from rdf_persistence.migrations.services.migrations import chain_of, current_version
from rdf_persistence.persistence.services.decoding import error_text
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import Mapper, generated_models_of
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.store import (
    Store,
    ToolkitStore,
    TracedStore,
    system_name_of,
)
from rdf_persistence.provenance.domain.generated import rp_provenance
from rdf_persistence.provenance.domain.generated.rp_provenance import Activity
from rdf_persistence.provenance.services.provenance import activity_class_named
from rdf_persistence.schema.services.schema import service_view
from rdf_persistence.schema.services.schema_structure import (
    client_written_roots,
    derived_slots,
    family,
    write_set,
)
from rdf_persistence.schema.services.served_structure import (
    iri_types,
    root_paths,
    tenant_access_class,
    whole_class_iris,
)
from rdf_persistence.schema.services.vocabulary import TOOLKIT_MIGRATIONS, metamodel
from rdf_persistence.tenancy.services import tenant_dump, tenant_sweep
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
    TenantDump,
    TenantSummary,
)
from rdf_persistence.tenancy.services.tenancy import (
    DEFAULT_STORE,
    GrantValidator,
    RootValidator,
    Tenancy,
)

log = logging.getLogger(__name__)


def toolkit_store(raw: Store) -> ToolkitStore:
    """The store the kit's services use: ``raw`` traced under its system name, then guarded (DEC-6)."""
    return ToolkitStore(TracedStore(raw, system_name_of(raw)))


def _checked_refusal_problems(
    classes: Iterable[type[BaseModel]],
) -> tuple[type[BaseModel], ...]:
    """``classes`` as a tuple (read once); ``TypeError`` naming the first that is not a subclass of ``Problem``."""
    classes = tuple(classes)
    for cls in classes:
        if not (isinstance(cls, type) and issubclass(cls, Problem)):
            raise TypeError(f"refusal problem {cls!r} is not a subclass of Problem")
    return classes


def _identity_or_none_wired(identity: Identity | None) -> Identity:
    """``identity``, or a ``NoIdentity`` when none is given."""
    return identity if identity is not None else NoIdentity()


def _workflows_of(
    workflows: Sequence[Path] | Workflows, view: SchemaView, rules: AccessRules
) -> Workflows:
    """A given ``Workflows`` re-checked against ``view`` and ``rules`` and kept; else the one loaded from the files."""
    if isinstance(workflows, Workflows):
        workflows.require_consistent(view, rules)
        return workflows
    return Workflows.from_files(workflows, view, rules)


class ServiceKit:
    """The collaborators of the routes. The consumer's composition root wires the ports in.

    A consumer's own route uses ``require`` and ``require_aggregate`` to get the same token check and
    access check the toolkit's routes have.

    Attributes:
        view: The schema view of the service. It is shared by every kit built from the same schema
            file (``service_view``): never modify it; copy it (``deepcopy``) or ``load_schema`` your own.
    """

    def __init__(
        self,
        *,
        schema: Path,
        generated: ModuleType,
        store: Store,
        files: FileStore,
        identity: Identity | None = None,
        verifier: TokenVerifier,
        rules: AccessRules | AccessPolicy,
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
        stores: Mapping[str, Store] = {},
        event_bus: EventBus | None = None,
        toolkit: ToolkitSettings | None = None,
        refusal_problems: Iterable[type[BaseModel]] = (),
    ) -> None:
        """Build the kit; ``migrations``, ``prefix``, ``id_source``, the validators, ``workflows``, ``stores``, ``event_bus``, ``toolkit`` and ``refusal_problems`` are ``install_service``'s arguments of those names.

        ``refusal_problems`` are kept as the tuple ``kit.refusal_problems``.

        ``workflows`` is the paths of the workflow files, which the kit loads and checks against its
        own schema and rules; or a ``Workflows`` the consumer built earlier (to ask it
        ``for_class`` before the kit exists), which the kit re-checks (``require_consistent``) and
        keeps as ``kit.workflows``, the same object. Pass paths unless you need the ``Workflows``
        first; then build it over ``service_view`` of the kit's schema and the rules you pass.

        ``identity`` is the port to the identity provider's account administration. Left out, ``kit.identity``
        is a ``NoIdentity``: each of its methods raises ``IdentityNotWired`` (a 500 ``internal-error`` in a
        route), so a service that never administers accounts needs no identity adapter.

        ``toolkit`` (a fresh ``ToolkitSettings`` unless given) is kept as ``kit.toolkit``; the kit hands its
        ``limits`` to the documents, the mapper and the restore, its ``events`` to the hub and the relay, and
        the router its ``sse`` to the events route.

        ``store`` stays the default store as ``kit.store``; each of ``stores`` is wrapped in a ``ToolkitStore``
        for the tenancy (tenant-stores PD-3).

        The relay is built here, with ``event_bus`` (a constructor argument: the relay holds it).

        ``chains`` holds the toolkit's chain of migrations and then the consumer's, each with its
        schema id, as the migration runner takes them.

        Raises:
            InvalidWorkflow: A workflow file is not valid, or a class names a workflow no file defines;
                or a given ``Workflows`` names a role the kit's rules lack, or maps a class or class
                IRI to another workflow than the kit's schema says (the message names it).
            InvalidMigration: A chain of migration files, the toolkit's or the consumer's, is not valid.
            ValueError: A key of ``aggregate_validators`` is not a root class of the schema or a parent
                of one (the message names it); or a name in ``stores`` is ``default``, or one raw store
                is wired under two names (the default store included); ``Tenancy`` raises it and the
                message names the key.
                The same for a key of ``delete_validators``, and for one of ``write_transformers``, which
                is also refused when no class written through the generic routes is or derives from it.
            TypeError: A rule of ``aggregate_validators``, ``delete_validators`` or ``write_transformers`` is not callable, or
                a class of ``refusal_problems`` is not a subclass of ``Problem`` (the message names it).
        """
        self.refusal_problems = _checked_refusal_problems(refusal_problems)
        view = service_view(schema)
        self.view = view
        self.toolkit = toolkit or ToolkitSettings()
        # None at first, assignable: a handler's dependencies are often parts of this kit, so the bus
        # is built after it (message-bus PD-17)
        self.bus: MessageBus | None = None
        self.chains = (
            chain_of(metamodel(), TOOLKIT_MIGRATIONS),
            chain_of(view, migrations),
        )
        self.listings = Listings(view)
        self.store = toolkit_store(store)
        # one wrapper per raw store, so Tenancy's identity check sees a store wired twice (PD-16)
        wrapped = {id(store): self.store}
        for other in stores.values():
            wrapped.setdefault(id(other), toolkit_store(other))
        self.files = files
        self.identity = _identity_or_none_wired(identity)
        self.verifier = verifier
        self.iris = Iris(settings, *iri_types(view), id_source=id_source)
        self.iris.require_roots_apart(root_paths(view))
        policy = rules if isinstance(rules, AccessPolicy) else AccessPolicy.from_rules(rules)
        self.policy = policy.with_iris(self.iris)
        self.settings = settings
        mounted = prefix.strip("/")
        # from the service's own base, never from a request: a Host header is the caller's to forge
        self.context_url = f"{settings.base}{mounted + '/' if mounted else ''}{CONTEXT_FILE}"
        assert settings.max_body_bytes is not None, "ServiceSettings defaults it"
        self.max_body_bytes: int = settings.max_body_bytes
        assert settings.max_restore_bytes is not None, "ServiceSettings defaults it"
        self.max_restore_bytes: int = settings.max_restore_bytes
        self.gate = Gate(self)
        self._sessions = CallerSessions(self)
        self.system_database = system_database_name(settings.prefix)
        self.generated_folder = Path(next(iter(generated.__path__)))
        self.documents = Documents(
            view, self.generated_folder, self.iris, limits=self.toolkit.limits
        )
        self.documents.require_frames()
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
        mapper = Mapper(view, models, limits=self.toolkit.limits)
        self.mapper, self.models = mapper, models
        self.workflows = _workflows_of(workflows, view, self.rules)
        invariants = schema_invariants(view, self.toolkit.limits)
        self.dependence = tuple(invariants.dependence)
        self.wholes = whole_class_iris(self.dependence)
        self.schema_folder = schema.parent
        self.write_set = write_set(view, self.schema_folder)
        access_class = cast(type[TenantAccess], models.named(tenant_access_class(view).name))
        self.tenancy = Tenancy(
            self.store,
            files,
            settings,
            mapper=mapper,
            root_class=models.named(self.documents.tenant_root.name),
            access_class=access_class,
            rules=self.rules,
            iris=self.iris,
            listings=self.listings,
            guards=WriteGuards(
                mapper,
                models,
                self.listings,
                self.workflows,
                validators=AggregateValidators(view, aggregate_validators, schema.parent),
                delete_validators=DeleteValidators(view, delete_validators, schema.parent),
            ),
            removals=invariants.removals,
            grant_validators=grant_validators,
            root_validators=root_validators,
            dependent_records=invariants.dependent_records,
            dependence=self.dependence,
            limits=self.toolkit.limits,
            stamps=[(schema_id, current_version(chain)) for schema_id, chain in self.chains],
            on_commit=self._publish,
            stores={name: wrapped[id(other)] for name, other in stores.items()},
        )
        self.aggregates = Aggregates(
            self.documents,
            self.tenancy,
            self.iris,
            transformers=self._write_transformers(write_transformers, self.schema_folder),
        )
        self.event_bus = event_bus
        self.hub = EventHub(events=self.toolkit.events)
        self.relay = Relay(
            self.tenancy,
            view,
            models,
            mapper,
            event_bus,
            self.hub,
            deployment=settings.deployment or "",
            context=context_link(settings.public_url, prefix),
            events=self.toolkit.events,
        )

    @property
    def rules(self) -> AccessRules:
        """The role table of ``policy``; assigning one keeps the policy's agent ceilings (a test may swap it)."""
        return self.policy.rules

    @rules.setter
    def rules(self, rules: AccessRules) -> None:
        self.policy = self.policy.with_rules(rules)

    def _write_transformers(
        self, mapping: Mapping[str, Sequence[WriteTransformer]], folder: Path
    ) -> WriteTransformers:
        """The registry over the classes the generic routes write: the served ones the client writes (PD-6)."""
        view, models, mapper = self.view, self.models, self.mapper
        written = [cls.name for cls in client_written_roots(view)]

        def decode(name: str, iri: str, graph: Graph, tracked_in: URIRef | None) -> BaseModel:
            return mapper.from_graph(models.named(name), iri, graph, tracked_in)

        registry = WriteTransformers(
            view,
            mapping,
            folder,
            decode=decode,
            written=written,
            tenant_root=self.documents.tenant_root.name,
        )
        for name in written:
            for kind in family(view, name, concrete=True):
                slots = derived_slots(view, kind.name)
                if slots and not registry.select(kind.name):
                    raise ValueError(f"{kind.name}: no write transformer derives {' '.join(slots)}")
        return registry

    async def _publish(self, activity: Activity, session: Session) -> None:
        """The sessions' ``on_commit``: hand the activity to the bus, if one is set by now (PD-17), then wake the relay."""
        if self.bus is not None:
            await self.bus.publish(activity, session)
        self.relay.wake()

    async def receive(self, envelope: EventEnvelope, body: bytes) -> None:
        """What the event bus delivers to this deployment: hand another deployment's activity to the bus (PD-10).

        Returning acks the message; what is raised is not acked and comes again at the next start.
        Skipped, logged and acked: a message of this deployment's own origin, one received with no
        bus, one of an unknown class (or of a class that is not an activity) or whose body does not
        validate, one for a tenant this deployment lacks or whose id is no IRI, and one over the
        bus's message limit.

        Raises:
            TenantBehind: The tenant's migration failed at start-up.
            StoreUnavailable: The store does not answer.
        """
        if envelope.origin == self.settings.deployment:
            log.debug(
                "skipped an event this deployment published",
                extra=log_extra(
                    LogContext(step="receive-own-event", activity_class_iri=envelope.activity_class)
                ),
            )
        elif self.bus is None:
            log.debug(
                "skipped an event: the kit has no message bus",
                extra=log_extra(
                    LogContext(step="receive-no-bus", activity_class_iri=envelope.activity_class)
                ),
            )
        elif (activity := self._incoming(envelope, body)) is not None:
            await self._hand_over(envelope.tenant, activity, self.bus)

    def _incoming(self, envelope: EventEnvelope, body: bytes) -> Activity | None:
        """The activity the message carries; None, logged, if its class is unknown here or its body invalid."""
        try:
            cls = activity_class_named(self.view, self.models, envelope.activity_class)
            return cls.model_validate_json(body)
        except (LookupError, ValidationError) as error:
            # no exc_info: a validation error's traceback would print the body's values (PD-8)
            log.warning(
                "skipped an event whose class is unknown or whose body is invalid",
                extra=log_extra(
                    LogContext(
                        step="receive-invalid-event",
                        activity_class_iri=envelope.activity_class,
                        event_origin=envelope.origin,
                        error_type=error_type(error),
                        error_detail=error_text(error),
                    )
                ),
            )
            return None

    async def _hand_over(self, tenant: str, activity: Activity, bus: MessageBus) -> None:
        """Publish ``activity`` to ``bus`` in a session of the toolkit on ``tenant``, once the store answers."""
        toolkit = self.tenancy.toolkit.id
        try:
            # only a schema with no application class is a skip (D-6); a LookupError later is a failure
            opening = (
                self.application_session(toolkit)
                if tenant == self.tenancy.application
                else self.session(tenant, toolkit)
            )
        except (LookupError, ValueError) as error:
            log.warning(
                "skipped an event whose tenant has no session here",
                exc_info=error,
                extra=log_extra(
                    LogContext(
                        step="receive-no-session",
                        activity_id=activity.id,
                        tenant_id=tenant,
                        error_type=error_type(error),
                    )
                ),
            )
            return
        try:
            async with AsyncExitStack() as stack:
                try:
                    session = await stack.enter_async_context(opening)
                    # the probe: the database is there, the store answers
                    await session.is_recorded(activity.id)
                except ValueError as error:  # a tenant that is no IRI (D-19); never the observers'
                    log.warning(
                        "skipped an event whose tenant is no IRI",
                        exc_info=error,
                        extra=log_extra(
                            LogContext(
                                step="receive-invalid-tenant",
                                activity_id=activity.id,
                                tenant_id=tenant,
                                error_type=error_type(error),
                            )
                        ),
                    )
                    return
                await bus.publish(activity, session)
        except (DatabaseGone, NotFound) as error:
            log.warning(
                "skipped an event of a tenant this deployment lacks",
                exc_info=error,
                extra=log_extra(
                    LogContext(
                        step="receive-unknown-tenant",
                        activity_id=activity.id,
                        tenant_id=tenant,
                        error_type=error_type(error),
                    )
                ),
            )
        except MessageLimitExceeded as error:
            log.error(
                "an incoming event exceeded the message limit",
                exc_info=error,
                extra=log_extra(
                    LogContext(
                        step="receive-message-limit",
                        activity_id=activity.id,
                        message_limit=error.limit,
                        error_type=error_type(error),
                    )
                ),
            )

    def tenant_iri(self, tenant_id: str) -> str:
        """The IRI of the tenant whose id is ``tenant_id`` in a path.

        Raises:
            NotFound: ``tenant_id`` is not an id the IRI policy mints, so no tenant has it.
        """
        return str(self.iris.tenant(tenant_id))

    async def require(
        self, authorization: str | None, tenant_id: str, action: Action
    ) -> Authorised:
        """The caller's principal and access to the tenant, once its token is verified and it may take
        ``action`` there; ``checked_target`` is the tenant IRI.

        ``authorization`` is the ``Authorization`` header of the request; ``tenant_id`` is the tenant's
        id in the path.

        Raises:
            InvalidToken: No bearer token, or one the verifier refuses.
            NotFound: The tenant is not a tenant, or not visible to the caller.
            Forbidden: The caller may see the tenant but not take ``action`` in it.
        """
        caller = await self.gate.caller(authorization)
        access = await self.gate.tenant_access(caller, tenant_id, action)
        return self.gate.authorised(caller, access, access.tenant)

    async def require_principal(self, tenant: str, principal: str, action: Action) -> Authorised:
        """The access of ``principal`` to the tenant, once it may take ``action`` there, for trusted code
        that acts for a principal without a request, such as a background job.

        No token is verified: the caller is trusted to name a principal that a verified request gave
        it, never one read from an incoming message. The grants are read at the call, and no global
        role counts. ``checked_target`` is the tenant IRI.

        Args:
            tenant: The IRI of the tenant.
            principal: The IRI of the principal to act for.
            action: What the principal means to do there.

        Raises:
            NotFound: The tenant has no access record, is not active, is not a tenant IRI, or the
                principal sees nothing of it.
            Forbidden: A Prohibition of ``action`` on the tenant, or ``action`` is not permitted.
        """
        caller = VerifiedCaller(principal=principal, global_roles=[])
        access = await self.gate.check(caller, tenant, tenant, action)
        return self.gate.authorised(caller, access, tenant)

    async def require_aggregate(
        self,
        authorization: str | None,
        tenant_id: str,
        rp_path: str,
        aggregate_id: str,
        action: Action,
    ) -> Authorised:
        """Like ``require``, for ``action`` on one aggregate, whose rules (a Prohibition on it) apply too.

        The answer holds the IRI of the aggregate that was checked, to act on.

        Raises:
            InvalidToken: No bearer token, or one the verifier refuses.
            NotFound: The tenant or the aggregate id is not one, or not visible to the caller.
            Forbidden: The caller may see the aggregate but not take ``action`` on it.
        """
        caller = await self.gate.caller(authorization)
        return await self.gate.aggregate_access(caller, tenant_id, rp_path, aggregate_id, action)

    def authorise(self, checked: Authorised, iri: str, action: Action) -> Authorised:
        """Like ``require_aggregate``, for a further aggregate known by its IRI, from the access already held.

        ``checked`` is what ``require`` or ``require_aggregate`` answered: its principal, global roles
        and access to the tenant are used as they are. No store is read and no token is verified, so a
        grant revoked since ``checked`` was answered still counts. The answer holds ``iri`` as
        ``checked_target``.

        Args:
            checked: An authorisation on a tenant or on one of its aggregates.
            iri: The IRI of the tenant or of one of its aggregates.
            action: What the caller means to do there.

        Returns:
            The same principal, global roles and tenant access as ``checked``, with ``iri`` as the
            target that was checked.

        Raises:
            ValueError: ``checked`` was answered by ``require_application``, which is no tenant
                authorisation; use ``require_application`` again for application data.
            NotFound: ``iri`` is not the tenant or one of its aggregates, or the caller can see
                nothing of it.
            Forbidden: A Prohibition forbids ``action`` on ``iri``, or the caller may see it but not
                take ``action``.
        """
        if checked.caller_access.tenant == str(self.iris.application):
            raise ValueError(
                "authorise needs an authorisation on a tenant; "
                "an application authorisation comes from require_application"
            )
        caller = self.caller_of(checked)
        self.policy.decide(caller, checked.caller_access, iri, action)
        return self.gate.authorised(caller, checked.caller_access, iri)

    @staticmethod
    def caller_of(checked: Authorised) -> VerifiedCaller:
        """The verified caller ``checked`` was answered for: its principal, global roles and agent (D-3)."""
        return VerifiedCaller(
            principal=checked.principal, global_roles=checked.global_roles, agent=checked.agent
        )

    def require_tenant_creator(self, caller: VerifiedCaller) -> None:
        """Raise unless the caller may create a tenant: by ``settings.tenant_creator_roles``, then its agent's ceiling.

        The check of ``POST /{tenant_segment}``, for a consumer's own route that creates a tenant, such as one
        that calls ``restore_tenant``. An unset setting means nobody may create.

        Raises:
            Forbidden: No global role of the caller is in the setting, or its agent lacks ``modify``.
        """
        self.policy.decide_tenant_creation(caller, self.settings.tenant_creator_roles or ())

    async def bucket_of(self, tenant: str) -> str:
        """The tenant's file bucket: the database name its access record stores (PD-6a).

        Raises:
            NotFound: The tenant has no access record.
        """
        record, _ = await self.tenancy.get(tenant)
        return record.database_name

    async def store_of(self, tenant: str) -> Store:
        """The store that holds the database of ``tenant``: its default store or a wired one (tenant-stores PD-9).

        Raises:
            NotFound: The tenant has no access record.
            StoreNotWired: The record names a store this service does not wire.
        """
        return await self.tenancy.store_of(tenant)

    async def sweep_tenant(
        self,
        tenant: str,
        *,
        remove: bool = False,
        remove_blobs: bool = False,
        older_than: timedelta = timedelta(hours=1),
    ) -> TenantSweepReport:
        """Find the loaded graphs no commit owns and the blobs no graph names in the active tenant,
        older than ``older_than``; delete the graphs if ``remove`` and the blobs if ``remove_blobs``.

        A dry run by default. Pass ``remove_blobs`` only when every blob key of the tenant is stored
        in ``rp:fileKey``. See ``rdf_persistence.tenancy.services.tenant_sweep.sweep_tenant``.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The tenant is being deleted.
        """
        return await tenant_sweep.sweep_tenant(
            self.tenancy,
            await self.store_of(tenant),
            self.files,
            self.iris,
            tenant,
            remove=remove,
            remove_blobs=remove_blobs,
            older_than=older_than,
        )

    async def dump_tenant(self, tenant: str, out: BinaryIO) -> TenantDump:
        """Write the active tenant, its graphs and its blobs, to ``out`` as one gzipped tar archive; answers the
        manifest, the archive's first member.

        Stop writes to the tenant for an exact copy: a blob deleted between the listing and its read is left out.
        Writing to ``out`` blocks (a synchronous file or buffer): run the call off the request loop, or give it a
        buffer and send that. Route it behind ``require(..., Action.ADMINISTER)``. See
        ``rdf_persistence.tenancy.services.tenant_dump.dump``.

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The tenant is being deleted; nothing is written.
        """
        return await tenant_dump.dump(
            self.tenancy, await self.store_of(tenant), self.files, self.iris, self.view, tenant, out
        )

    async def restore_tenant(
        self, src: BinaryIO, creator: str, *, store: str = DEFAULT_STORE
    ) -> TenantSummary:
        """Create a new tenant, with a new IRI, from the archive ``dump_tenant`` wrote, which ``src`` holds; ``creator``
        (a principal IRI) is granted the creator role in it and no one else is. The new tenant's database is on the
        wired store named ``store``, ``default`` unless given.

        The archive must come from a service with the same schema, at any version of its migration chain (an
        older one is migrated to the running version before anything is created), and the same IRI policy, and may hold at most
        ``settings.max_restore_bytes`` once decompressed. Restore only an archive your own deployment wrote, or one
        from a party you trust as much as a tenant creator: the restore checks the archive's structure (its graph
        names, its root, its blob keys), not each object against its shapes, and not the workflow rule: the states
        of the aggregates and their transition records are restored as they were dumped. Nothing is created if it is refused,
        and nothing is left if the restore fails. There is no tenant yet, so ``require`` cannot guard it: verify the
        caller with ``gate.caller``, check it with ``require_tenant_creator``, and pass
        ``caller.principal`` as ``creator``. Reading ``src`` blocks (a synchronous file or buffer): run the call off
        the request loop. See ``rdf_persistence.tenancy.services.tenant_dump.restore``.

        Raises:
            InvalidBody: The archive is not a dump this service can restore, or is larger than
                ``max_restore_bytes`` decompressed.
            Conflict: The new tenant's id was taken at the same moment; retry the call.
            PersistenceError: The store or the object store failed, or a start-up sweep dropped the new
                database or bucket meanwhile, or ``store`` is not wired (``StoreNotWired``); nothing is left, except that a failed write of the access record
                leaves an unnamed database and bucket for the start-up sweep.
        """
        if store not in self.tenancy.stores():  # before anything reads ``src``
            raise StoreNotWired(
                f"the store {store!r} is not wired: {sorted(self.tenancy.stores())}"
            )
        return await tenant_dump.restore(
            self.tenancy,
            self.iris,
            self.view,
            src,
            Principal(id=creator),
            max_bytes=self.max_restore_bytes,
            chains=self.chains,
            store=store,
            limits=self.toolkit.limits,
        )

    async def remove_with_files(
        self,
        tenant: str,
        principal: str,
        iri: str,
        if_version: str,
        *,
        readable: Readable | None = None,
        guard: ScopeGuard | None = None,
    ) -> None:
        """Remove the aggregate ``iri`` at ``if_version`` and delete the blobs only it names in
        ``rp:fileKey``. A blob that cannot be deleted is logged; the sweep removes it later.

        A consumer route that has a caller should pass ``guard(caller, access)`` as ``guard``, as the
        generic delete does: the session then checks the caller's rights, and a delete rule's reader
        hides the aggregates the caller may not read (``None``: system reach).

        A consumer route should pass its collaboration's ``readable_referrers`` as ``readable``, to
        have the referrers the caller may read named when the removal is refused as in use; without
        it the refusal names nobody over HTTP (it counts every referrer as hidden).

        It removes whatever aggregate ``iri`` names and checks no class: with an IRI policy whose
        aggregate template names neither the type nor the path, check the type of what is stored
        there before calling it with an id from a request.

        Raises:
            NotFound: The tenant or the aggregate does not exist.
            Conflict: The aggregate is not at ``if_version``; nothing changed.
        """
        await file_removal.remove_with_files(
            self.tenancy,
            self.files,
            tenant,
            Principal(id=principal),
            iri,
            if_version,
            self.mapper,
            readable=readable,
            guard=guard,
        )

    @property
    def lookups(self) -> Lookups:
        """The lookup service over the kit's current rules (a test may swap them)."""
        return Lookups(self.view, self.documents, self.aggregates, self.policy)

    async def lookup(
        self,
        tenant: str,
        caller: VerifiedCaller,
        text: str,
        types: Sequence[str] | None = None,
        limit: int = DEFAULT_LIMIT,
    ) -> LookupPage:
        """The aggregates of the tenant ``text`` finds across types, best match first, at most ``limit`` (D-14, D-17).

        ``tenant`` is the tenant's id in a path and ``caller`` the verified caller. ``types`` are the
        paths to look in (each with its family; none: every served path). The text matches an
        aggregate's IRI exactly, its labels and the slots marked for lookup by contained text, ignoring
        case; aggregates a ``read`` Prohibition hides from the caller are left out, and nothing is counted.

        Raises:
            NotFound: The tenant is not a tenant, or not visible to the caller.
            Forbidden: The caller may see the tenant but not read it.
            BadQuery: The text is empty or over 200 characters, ``limit`` is not between 1 and 200,
                or a type is no path the service serves.
        """
        access = await self.gate.tenant_access(caller, tenant, Action.READ)
        async with self.checked_session(caller, access) as session:
            items = await self.lookups.find(session.catalogue, caller, access, text, types, limit)
        return LookupPage(items=[LookupItem.model_validate(item) for item in items])

    async def aggregates_with[M: BaseModel](
        self, checked: Authorised, cls: type[M], **equals: object
    ) -> AsyncIterator[M]:
        """The aggregates of ``cls`` (its family included) whose slots equal ``equals``, each as its
        most specific stored class (a ``cls`` or a subclass), in IRI order, for the caller of ``checked``: the public, stable read by slot value.

        ``equals`` takes the forms of ``Session.find``: a value, a list (all its items), a
        ``Contains``, ``None`` for absence, a dotted path through references. Each aggregate is
        decoded from its whole graph, so a subject another aggregate stores too stays in both.
        Aggregates a ``read`` Prohibition hides from the caller are left out. A slot a body may not
        show is not checked here (``fine-grained-access``).

        ``checked`` is the answer of ``require`` or ``require_principal``; ``read`` on the tenant is
        checked again here. Nothing is read until the iteration starts.

        Raises:
            NotFound: The tenant is not active or the caller can see nothing of it.
            Forbidden: The caller may see the tenant but not read it.
            BadQuery: A name is not a slot of ``cls`` a listing may filter on, or a value is not a
                value of its slot (see ``Session.find``).
            ValueError: ``cls`` is not an aggregate root with a path.
        """
        caller = self.caller_of(checked)
        access = checked.caller_access
        self.policy.decide(caller, access, access.tenant, Action.READ)
        hidden = self.policy.visible_graphs(caller, access).hidden or []
        asked = self.view.get_class(cls.__name__)
        async with self.checked_session(caller, access) as session:
            async for root, graph in session.find_graphs(cls, hidden, **equals):
                stored = self.documents.stored_class(asked, map(str, graph.objects(root, RDF.type)))
                found = cast(type[M], self.models.named(stored.name))
                yield self.mapper.from_graph(found, str(root), graph, graph_iri(str(root)))

    @asynccontextmanager
    async def collaboration(self, authorised: Authorised) -> AsyncIterator[Collaboration]:
        """A collaboration on the tenant of ``authorised``, acting as its principal with its global roles.

        ``authorised`` must be the answer of ``require``, ``require_aggregate``, ``require_principal``
        or ``authorise``, never one built by hand: the collaboration trusts its principal and global roles, and checks access itself on
        every call.
        """
        caller = self.caller_of(authorised)
        access = authorised.caller_access
        async with self._collaboration(caller, access, self.guard(caller, access)) as opened:
            yield opened

    async def release_assignees(self, tenant: str, caller: VerifiedCaller) -> None:
        """Release, on every aggregate under a workflow, the assignees who may no longer read it.

        Call it after the grants of ``tenant`` changed (the grants route does): it reads the tenant's
        access record and stores each aggregate without the assignees that record no longer lets
        read it, with an ``Assignment`` naming ``caller`` as its agent and the principals released.
        It checks no right of ``caller``: it is a system act after the grant change, which the
        caller's right to administer already allowed. An aggregate it cannot store is logged and
        left; running it again changes nothing once it is done.

        It returns at once when the schema does not import the module rp_workflow, or the tenant
        is not active (a tenant being deleted lets no one read: the release would strip every
        assignee).

        Raises:
            NotFound: The tenant has no access record.
            DatabaseGone: The tenant database does not exist.
        """
        if self.view.get_class("Assignment") is None:
            return
        record, _ = await self.tenancy.get(tenant)
        if record.state != TenantState.ACTIVE:
            return
        access = self.tenancy.caller_access(record)
        async with self.tenancy.tenant_session(
            access.tenant, Principal(id=caller.principal), may_read=lambda _iri: True
        ) as session:
            assignments = Assignments(
                session,
                view=self.view,
                policy=self.policy,
                mapper=self.mapper,
                caller=caller,
                access=access,
                workflows=self.workflows,
            )
            await assignments.release_unreadable()

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: Principal
    ) -> str:
        """Replace the grants of ``tenant`` and release the assignees who may no longer read it; answers the new version.

        Use it where ``Tenancy.set_grants`` would do: the grants route calls it. The release
        names ``principal`` as the agent of each ``Assignment``. A release that fails is logged
        at ERROR and does not undo the grants: the next change of grants finishes it.

        Raises:
            NotFound: The tenant has no access record.
            UnknownRole: A grant names a role not defined at its target's level; nothing changed.
            InvalidGrant: A target is foreign to the tenant or an assignee is not an IRI; nothing changed.
            Conflict: The record is no longer at ``if_version``; nothing changed.
            InvalidBody: A grant validator refuses ``grants``; nothing changed.
        """
        version = await self.tenancy.set_grants(tenant, grants, if_version, principal)
        try:
            await self.release_assignees(
                tenant, VerifiedCaller(principal=principal.id, global_roles=[])
            )
        except Exception as error:  # the grants changed and stay (assignee-release-hardening D-1)
            log.error(
                "could not release the assignees after a change of grants",
                exc_info=True,
                extra=log_extra(
                    LogContext(
                        step="release-assignees-after-grants",
                        tenant_id=tenant,
                        error_type=error_type(error),
                    )
                ),
            )
        return version

    async def release_assignees_everywhere(self) -> None:
        """Release the unreadable assignees of every active tenant that is not set aside, in IRI order.

        The start-up calls it after a migration dropped a role. The toolkit's principal is the agent
        of each ``Assignment``. A tenant whose release fails is logged at ERROR and the next one
        goes on; a listing of the tenants that fails is logged at ERROR too; it never raises.
        """
        caller = VerifiedCaller(principal=self.tenancy.toolkit.id, global_roles=[])
        await release_everywhere(self.tenancy, caller, self.release_assignees)

    @asynccontextmanager
    async def _collaboration(
        self, caller: VerifiedCaller, access: CallerAccess, guard: ScopeGuard
    ) -> AsyncIterator[Collaboration]:
        async with self.tenancy.tenant_session(
            access.tenant, Principal(id=caller.principal), guard=guard
        ) as session:
            yield Collaboration(
                session,
                view=self.view,
                policy=self.policy,
                iris=self.iris,
                mapper=self.mapper,
                models=self.models,
                listings=self.listings,
                caller=caller,
                access=access,
                workflows=self.workflows,
                access_of=partial(
                    load_caller_access,
                    self.store,
                    self.system_database,
                    access.tenant,
                    iris=self.iris,
                ),
            )

    def readable_by(self, caller: VerifiedCaller, access: CallerAccess) -> Callable[[str], bool]:
        """Whether ``caller``, holding ``access``, may read an aggregate IRI: ``guard(caller, access).may_read``."""
        return self.guard(caller, access).may_read

    def guard(self, caller: VerifiedCaller, access: CallerAccess) -> CallerGuard:
        """The guard of ``caller`` holding ``access``: what a session of the caller is opened with."""
        return self._sessions.guard(caller, access)

    def checked_session(
        self, caller: VerifiedCaller, access: CallerAccess
    ) -> AbstractAsyncContextManager[Session]:
        """A session on the tenant of ``access`` that checks every read and write of ``caller``."""
        return self._sessions.checked_session(caller, access)

    def caller_session(
        self, caller: VerifiedCaller, tenant_id: str, action: Action = Action.READ
    ) -> AbstractAsyncContextManager[Session]:
        """``checked_session`` once ``action`` on the tenant of the path id ``tenant_id`` is allowed (one access query).

        Raises:
            NotFound: The tenant is not visible to the caller.
            Forbidden: The caller may see the tenant but not take ``action``.
        """
        return self._sessions.caller_session(caller, tenant_id, action)

    def session(self, tenant: str, principal: str) -> AbstractAsyncContextManager[Session]:
        """A session on the tenant's database for ``principal``: no access is checked; for trusted code; a caller's session is ``checked_session``."""
        return self.tenancy.tenant_session(tenant, Principal(id=principal))

    async def require_application(self, authorization: str | None, action: Action) -> Authorised:
        """The caller's principal, once its token is verified and its global roles permit ``action`` on
        application data; ``checked_target`` is the application IRI.

        The application is no tenant: no grant is read and the store is not called. A role defined at
        level ``system`` permits its actions here as it does in every tenant (PD-9). The answer is for
        ``application_session`` only: it is not an authorisation on any tenant.

        Raises:
            InvalidToken: No bearer token, or one the verifier refuses.
            Forbidden: The caller's global roles do not permit ``action``.
        """
        caller = await self.gate.caller(authorization)
        self.policy.decide_application(caller, action)
        application = str(self.iris.application)
        access = CallerAccess(tenant=application, state=TenantState.ACTIVE)
        return self.gate.authorised(caller, access, application)

    def application_session(self, principal: str) -> AbstractAsyncContextManager[Session]:
        """A session on the application database for ``principal``; it takes application classes only.

        The session checks no right: call ``require_application`` first and pass it the principal it
        answers.

        Raises:
            LookupError: The schema declares no application class.
        """
        return self.tenancy.application_session(Principal(id=principal))

    def application_iri(self, cls: type[BaseModel]) -> str:
        """A new aggregate IRI of the application for the application class ``cls``.

        Raises:
            InvalidIri: ``cls`` is not an application class, a class served from the application database.
        """
        return self.tenancy.application_iri(cls)
