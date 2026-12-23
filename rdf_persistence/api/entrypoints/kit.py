"""What the routes share: the ports, the settings, and the pieces built from the application's schema (PD-13)."""

import logging
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Iterable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, aclosing, asynccontextmanager
from datetime import timedelta
from pathlib import Path
from types import ModuleType
from typing import BinaryIO

from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.domain.generated.rp_tenancy import (
    TenantState,
    TenantSweepReport,
)
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.identity import Identity
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.tokens import TokenVerifier
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.caller_sessions import CallerSessions
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    Authorised,
    LookupPage,
    SearchPage,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings
from rdf_persistence.api.entrypoints.kit_access import KitAccess
from rdf_persistence.api.entrypoints.kit_collaboration import KitCollaboration
from rdf_persistence.api.entrypoints.kit_events import KitEvents
from rdf_persistence.api.entrypoints.kit_files import KitFiles, UploadBody
from rdf_persistence.api.entrypoints.kit_lookup import KitLookup
from rdf_persistence.api.entrypoints.kit_tenants import KitTenants
from rdf_persistence.api.entrypoints.kit_wiring import wire
from rdf_persistence.api.entrypoints.kit_writes import KitWrites
from rdf_persistence.api.services.file_hooks import FileHooks
from rdf_persistence.api.services.lookup import DEFAULT_LIMIT, Lookups
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.rule_types import (
    AggregateValidator,
    DeleteValidator,
    WriteTransformer,
)
from rdf_persistence.collaboration.services.workflows import Workflows
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.events.adapters.generated.rp_events_adapters import EventEnvelope
from rdf_persistence.events.services.events import EventBus
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.iris.services.iri_policy import IdSource, draw_id
from rdf_persistence.messaging.services.messagebus import MessageBus
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rp_persistence_services import PlannedWrite
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import (
    TenantDump,
    TenantSummary,
)
from rdf_persistence.tenancy.services.tenancy import GrantValidator, RootValidator

log = logging.getLogger(__name__)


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
        declined_moves: Iterable[str] = (),
    ) -> None:
        """Build the kit; ``migrations``, ``prefix``, ``id_source``, the validators, ``workflows``, ``stores``, ``event_bus``, ``toolkit``, ``refusal_problems`` and ``declined_moves`` are ``install_service``'s arguments of those names.

        ``refusal_problems`` are kept as the tuple ``kit.refusal_problems``, ``declined_moves`` as the frozenset ``kit.declined_moves``.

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
        self._events = KitEvents(self, log)
        self._access = KitAccess(self)
        self._tenants = KitTenants(self)
        self._files = KitFiles(self, log)
        self._lookup = KitLookup(self)
        self._writes = KitWrites(self)
        self._collab = KitCollaboration(self)
        parts = wire(
            schema=schema,
            generated=generated,
            store=store,
            files=files,
            identity=identity,
            verifier=verifier,
            rules=rules,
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
            on_commit=self._events.publish,
        )
        self.refusal_problems = parts.refusal_problems
        self.declined_moves = frozenset(declined_moves)
        self.view = parts.view
        self.toolkit = parts.toolkit
        # None at first, assignable: a handler's dependencies are parts of this kit, so the bus is built after it (message-bus PD-17)
        self.bus: MessageBus | None = None
        self.chains = parts.chains
        self.listings = parts.listings
        self.store = parts.store
        self.files = parts.files
        self.file_classes = parts.file_classes
        self.file_hooks = FileHooks(parts.view)  # install_service sets the consumer's
        self.identity = parts.identity
        self.verifier = parts.verifier
        self.iris = parts.iris
        self.policy = parts.policy
        self.settings = parts.settings
        self.context_url = parts.context_url
        self.max_body_bytes: int = parts.max_body_bytes
        self.max_restore_bytes: int = parts.max_restore_bytes
        self.gate = Gate(self)
        self._sessions = CallerSessions(self)
        self.system_database = parts.system_database
        self.generated_folder = parts.generated_folder
        self.documents = parts.documents
        self.mapper = parts.mapper
        self.models = parts.models
        self.workflows = parts.workflows
        self.dependence = parts.dependence
        self.wholes = parts.wholes
        self.schema_folder = parts.schema_folder
        self.write_set = parts.write_set
        self.tenancy = parts.tenancy
        self.aggregates = parts.aggregates
        self.event_bus = parts.event_bus
        self.hub = parts.hub
        self.relay = parts.relay
        self.sparql = parts.sparql

    async def receive(self, envelope: EventEnvelope, body: bytes) -> None:
        """What the event bus delivers to this deployment: hand another deployment's activity to the bus (PD-10)."""
        await self._events.receive(envelope, body)

    def tenant_iri(self, tenant_id: str) -> str:
        """The IRI of the tenant whose id is ``tenant_id`` in a path."""
        return self._access.tenant_iri(tenant_id)

    async def require(
        self, authorization: str | None, tenant_id: str, action: Action
    ) -> Authorised:
        """The caller's principal and access to the tenant, once its token is verified and it may take
        ``action`` there; ``checked_target`` is the tenant IRI."""
        return await self._access.require(authorization, tenant_id, action)

    async def require_principal(
        self, tenant: str, principal: str, action: Action, *, agent: str | None
    ) -> Authorised:
        """The access of ``principal`` to the tenant, once it may take ``action`` there, for trusted code
        that acts for a principal without a request, such as a background job."""
        return await self._access.require_principal(tenant, principal, action, agent=agent)

    async def require_aggregate(
        self,
        authorization: str | None,
        tenant_id: str,
        rp_path: str,
        aggregate_id: str,
        action: Action,
    ) -> Authorised:
        """Like ``require``, for ``action`` on one aggregate, whose rules (a Prohibition on it) apply too."""
        return await self._access.require_aggregate(
            authorization, tenant_id, rp_path, aggregate_id, action
        )

    def authorise(self, checked: Authorised, iri: str, action: Action) -> Authorised:
        """Deprecated, use ``authorise_related``: it warns, and goes in a later major release."""
        return self._access.authorise(checked, iri, action)

    async def authorise_related(self, checked: Authorised, iri: str, action: Action) -> Authorised:
        """Like ``authorise``, deciding with the caller's relations to ``iri``: a role held only for assignees counts for an assignee."""
        return await self._access.authorise_related(checked, iri, action)

    @staticmethod
    def caller_of(checked: Authorised) -> VerifiedCaller:
        """The verified caller ``checked`` was answered for: its principal, global roles and agent (D-3)."""
        return KitAccess.caller_of(checked)

    def require_tenant_creator(self, caller: VerifiedCaller) -> None:
        """Raise unless the caller may create a tenant: by ``settings.tenant_creator_roles``, then its agent's ceiling."""
        self._access.require_tenant_creator(caller)

    def require_tenant_restorer(self, caller: VerifiedCaller) -> None:
        """Raise unless the caller may restore a tenant; see ``rdf_persistence.api.entrypoints.kit_access.KitAccess.require_tenant_restorer``."""
        self._access.require_tenant_restorer(caller)

    async def bucket_of(self, tenant: str) -> str:
        """The tenant's file bucket: the database name its access record stores; see ``rdf_persistence.api.entrypoints.kit_tenants.KitTenants.bucket_of``."""
        return await self._tenants.bucket_of(tenant)

    async def store_of(self, tenant: str) -> Store:
        """The store that holds the database of ``tenant``; see ``rdf_persistence.api.entrypoints.kit_tenants.KitTenants.store_of``."""
        return await self._tenants.store_of(tenant)

    async def sweep_tenant(
        self,
        tenant: str,
        *,
        remove: bool = False,
        remove_blobs: bool = False,
        older_than: timedelta = timedelta(hours=1),
    ) -> TenantSweepReport:
        """Find the loaded graphs no commit owns and the blobs no graph names in the active tenant; see ``rdf_persistence.api.entrypoints.kit_tenants.KitTenants.sweep_tenant``."""
        return await self._tenants.sweep_tenant(
            tenant, remove=remove, remove_blobs=remove_blobs, older_than=older_than
        )

    async def dump_tenant(self, tenant: str, out: BinaryIO) -> TenantDump:
        """Write the active tenant, its graphs and its blobs, to ``out`` as one gzipped tar archive; see ``rdf_persistence.api.entrypoints.kit_tenants.KitTenants.dump_tenant``."""
        return await self._tenants.dump_tenant(tenant, out)

    async def restore_tenant(
        self, src: BinaryIO, creator: str, *, store: str | None = None
    ) -> TenantSummary:
        """Create a new tenant, with a new IRI, from the archive ``dump_tenant`` wrote; see ``rdf_persistence.api.entrypoints.kit_tenants.KitTenants.restore_tenant``."""
        return await self._tenants.restore_tenant(src, creator, store=store)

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
        """Remove the aggregate ``iri`` at ``if_version`` and the blobs only it names in ``rp:fileKey``; a route passes ``guard`` and ``readable`` and checks the class first; see ``rdf_persistence.api.entrypoints.kit_files.KitFiles.remove_with_files``."""
        await self._files.remove_with_files(
            tenant, principal, iri, if_version, readable=readable, guard=guard
        )

    async def upload(
        self,
        tenant: str,
        principal: str,
        cls: ClassDefinition,
        rp_path: str,
        content_type: str,
        body: UploadBody,
        *,
        represented_as: str = JSON,
        replacing: str | None = None,
        if_version: str | None = None,
        guard: ScopeGuard | None,
    ) -> tuple[str, Stored]:
        """Store a ``multipart/form-data`` body as a new file aggregate, or over ``replacing``; see ``rdf_persistence.api.entrypoints.kit_files.KitFiles.upload``."""
        return await self._files.upload(
            tenant,
            principal,
            cls,
            rp_path,
            content_type,
            body,
            represented_as=represented_as,
            replacing=replacing,
            if_version=if_version,
            guard=guard,
        )

    async def change_document(
        self,
        tenant: str,
        principal: str,
        cls: ClassDefinition,
        iri: str,
        document: bytes,
        if_version: str,
        *,
        represented_as: str = JSON,
        guard: ScopeGuard | None,
    ) -> Stored:
        """Change the JSON document of a file aggregate, keeping its bytes; see ``rdf_persistence.api.entrypoints.kit_files.KitFiles.change_document``."""
        return await self._files.change_document(
            tenant,
            principal,
            cls,
            iri,
            document,
            if_version,
            represented_as=represented_as,
            guard=guard,
        )

    async def content(
        self, tenant: str, principal: str, iri: str, sink: BinaryIO, *, guard: ScopeGuard | None
    ) -> tuple[str, str | None, str]:
        """Write a stored file's bytes to ``sink``; answer its media type, file name and version; see ``rdf_persistence.api.entrypoints.kit_files.KitFiles.content``."""
        return await self._files.content(tenant, principal, iri, sink, guard=guard)

    @property
    def lookups(self) -> Lookups:
        """The lookup service over the kit's current rules (a test may swap them)."""
        return self._lookup.lookups

    async def lookup(
        self,
        tenant: str,
        caller: VerifiedCaller,
        text: str,
        types: Sequence[str] | None = None,
        limit: int = DEFAULT_LIMIT,
    ) -> LookupPage:
        """The aggregates of the tenant ``text`` finds across types, best match first, at most ``limit`` (D-14, D-17)."""
        return await self._lookup.lookup(tenant, caller, text, types, limit)

    async def search(
        self,
        tenant: str,
        caller: VerifiedCaller,
        text: str,
        types: Sequence[str] | None = None,
        *,
        lang: str | None = None,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
    ) -> SearchPage:
        """The aggregates holding every word of ``text``, a page; see ``rdf_persistence.api.entrypoints.kit_lookup.KitLookup.search``."""
        return await self._lookup.search(
            tenant, caller, text, types, lang=lang, limit=limit, offset=offset
        )

    async def aggregates_with[M: BaseModel](
        self, checked: Authorised, cls: type[M], **equals: object
    ) -> AsyncGenerator[M]:
        """The aggregates of ``cls`` (its family included) whose slots equal ``equals``, each as its
        most specific stored class (a ``cls`` or a subclass), in IRI order, for the caller of ``checked``: the public, stable read by slot value."""
        async with aclosing(self._lookup.aggregates_with(checked, cls, **equals)) as found_all:
            async for found in found_all:
                yield found

    async def write_all(
        self, checked: Authorised, writes: Sequence[PlannedWrite]
    ) -> list[PlannedWrite]:
        """Apply ``writes`` in one transaction, all or nothing; see ``rdf_persistence.api.entrypoints.kit_writes.KitWrites.write_all``."""
        return await self._writes.write_all(checked, writes)

    @asynccontextmanager
    async def collaboration(self, authorised: Authorised) -> AsyncIterator[Collaboration]:
        """A collaboration on the tenant of ``authorised``, acting as its principal; see ``rdf_persistence.api.entrypoints.kit_collaboration.KitCollaboration.collaboration``."""
        async with self._collab.collaboration(authorised) as opened:
            yield opened

    async def release_assignees(self, tenant: str, caller: VerifiedCaller) -> None:
        """Release, on every aggregate under a workflow, the assignees who may no longer read it; see ``rdf_persistence.api.entrypoints.kit_collaboration.KitCollaboration.release_assignees``."""
        await self._collab.release_assignees(tenant, caller)

    async def assignable(self, access: CallerAccess, limit: int, offset: int) -> AssignablePage:
        """One page of the principals of the tenant of ``access`` who may be assigned, named when the identity knows them; see ``rdf_persistence.api.entrypoints.kit_collaboration.KitCollaboration.assignable``."""
        return await self._collab.assignable(access, limit, offset)

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: Principal
    ) -> str:
        """Replace the grants of ``tenant`` and release the assignees who may no longer read it; see ``rdf_persistence.api.entrypoints.kit_collaboration.KitCollaboration.set_grants``."""
        return await self._collab.set_grants(tenant, grants, if_version, principal)

    async def release_assignees_everywhere(self) -> None:
        """Release the unreadable assignees of every active tenant; see ``rdf_persistence.api.entrypoints.kit_collaboration.KitCollaboration.release_assignees_everywhere``."""
        await self._collab.release_assignees_everywhere()

    def readable_by(self, caller: VerifiedCaller, access: CallerAccess) -> Callable[[str], bool]:
        """Whether ``caller``, holding ``access``, may read an aggregate IRI: ``guard(caller, access).may_read``."""
        return self._access.readable_by(caller, access)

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
        """``checked_session`` once ``action`` on the tenant of the path id ``tenant_id`` is allowed (one access query)."""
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
