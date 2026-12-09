"""The access records of the system database: read, decode, list and replace them (split-the-themes D-3)."""

from collections.abc import Callable

from pydantic import ValidationError
from rdflib import Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    GrantSet,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.access.domain.generated.rp_tenancy import TenantAccess, TenantState
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.core.domain.exceptions import NotFound, StoredDataInvalid
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.sparql import fill, term
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rp_persistence_services import Page
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.store import Store
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.tenancy.services.generated.rp_tenancy_services import TenantSummary
from rdf_persistence.tenancy.services.tenant_routing import DEFAULT_STORE, store_name_in
from rdf_persistence.tenancy.services.tenant_sessions import TenantSessions

# Every graph that holds an access record, whole: the mapper decodes the records from it.
ASK_RECORDS = "ASK { GRAPH ?graph { ?record $p_state ?state } }"
CONSTRUCT_RECORDS = (
    "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH ?graph { ?record $p_state ?state . ?s ?p ?o } }"
)
RECORD_DESCRIPTION = "Who may do what in the tenant {label}."


class AccessRecords:
    """The access records of the tenants, in the system database of the default store."""

    def __init__(
        self,
        *,
        store: Store,
        system: str,
        iris: Iris,
        mapper: Mapper,
        access_class: type[TenantAccess],
        rules: AccessRules,
        check_grants: Callable[[GrantSet, GrantSet, Principal], None],
        sessions: TenantSessions,
        toolkit: Principal,
        creator_role: str,
        remember: Callable[[str, str], None],
    ) -> None:
        """``store`` holds the system database ``system``; ``check_grants`` runs the grant validators and
        ``remember`` caches the store name of each tenant a read of the records finds."""
        self._store = store
        self._system = system
        self._iris = iris
        self._mapper = mapper
        self._access_class = access_class
        self._rules = rules
        self._check_grants = check_grants
        self._sessions = sessions
        self._toolkit = toolkit
        self._creator_role = creator_role
        self._remember = remember

    async def has_access_records(self) -> bool:
        """True when any graph of the system database holds an access record, found by type and not through the IRI policy."""
        result = await self._store.query(self._system, fill(ASK_RECORDS, p_state=term(v.STATE)))
        return bool(result.askAnswer)

    def new_record(
        self, tenant: str, name: str, label: str, creator: Principal, store: str
    ) -> TenantAccess:
        """The access record of a new tenant on ``store``: active, granting ``creator`` the settings' ``creator_role`` and no one else; it names ``store`` unless that is ``default`` (PD-2)."""
        return self._access_class(
            store_name=None if store == DEFAULT_STORE else store,
            id=str(self._iris.access(tenant)),
            label=label,
            description=RECORD_DESCRIPTION.format(
                label=label.rstrip(".")
            ),  # the template ends the sentence
            state=TenantState.ACTIVE,
            database_name=name,
            grants=[Grant(assignee=creator.id, target=tenant, role=self._creator_role)],
        )

    async def has_record(self, tenant: str) -> bool:
        """True when ``tenant`` has an access record."""
        try:
            await self.get(tenant)
        except NotFound:
            return False
        return True

    async def get(self, tenant: str) -> tuple[TenantAccess, str]:
        """The tenant's access record and its version token.

        Raises:
            NotFound: The tenant has no access record.
        """
        async with self._sessions.open(
            self._system, tenant, self._toolkit, store=self._store
        ) as session:
            return await self.read(session, tenant)

    async def read(self, session: Session, tenant: str) -> tuple[TenantAccess, str]:
        """The tenant's access record and its version token, read in ``session``."""
        iri = str(self._iris.access(tenant))
        graph, graph_name, version = await session.get_graph(iri)
        return self.decoded(iri, graph, graph_name), version

    def decoded(self, iri: str, graph: Graph, graph_name: URIRef) -> TenantAccess:
        """The access record stored at ``iri``.

        Raises:
            StoredDataInvalid: The graph does not hold a valid record; the request is not to blame.
        """
        try:
            return self._mapper.from_graph(self._access_class, iri, graph, graph_name)
        except (ValidationError, ValueError) as error:
            raise StoredDataInvalid(
                f"the access record {iri} cannot be decoded: {error}"
            ) from error

    async def records(self) -> list[TenantAccess]:
        """Every access record, decoded by the mapper from the graphs that hold them."""
        text = fill(CONSTRUCT_RECORDS, p_state=term(v.STATE))
        stored = (await self._store.query(self._system, text)).graph
        if stored is None:
            return []
        record_iris = sorted({str(record) for record in stored.subjects(v.STATE, None)})
        records = [self.decoded(iri, stored, graph_iri(iri)) for iri in record_iris]
        for record in records:
            self._remember(self.tenant_of(record), store_name_in(record))
        return records

    def tenant_of(self, record: TenantAccess) -> str:
        """The IRI of the tenant that ``record`` is the access record of."""
        return str(self._iris.tenant_of_access(record.id))

    async def access_records(self) -> list[TenantAccess]:
        """Every access record, in one query, ordered by IRI; it also fills the routing cache of each tenant."""
        return await self.records()

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: Principal
    ) -> str:
        """Replace the grants and the prohibitions of the tenant's access record; answers the new version.

        Releases no assignee: call ``ServiceKit.set_grants``.

        Raises:
            NotFound: The tenant has no access record.
            UnknownRole: A grant names a role not defined at its target's level (a system-only role
                included); nothing changed.
            InvalidGrant: A target is foreign to the tenant or an assignee is not an IRI; nothing changed.
            Conflict: The record is no longer at ``if_version``; nothing changed.
            InvalidBody: A grant validator refuses ``grants``; nothing changed.
        """
        record, _ = await self.get(tenant)
        self._rules.validate_grants(grants, tenant)
        self._check_grants(
            GrantSet(grants=record.grants, prohibitions=record.prohibitions), grants, principal
        )
        record.grants = grants.grants
        record.prohibitions = grants.prohibitions
        return await self.replaced(tenant, principal, record, if_version)

    async def replaced(
        self, tenant: str, principal: Principal, record: TenantAccess, if_version: str
    ) -> str:
        """Store ``record`` over the tenant's access record, if it still has ``if_version``; answers the new version."""
        return await self._sessions.replace_root(
            self._system, tenant, principal, record, if_version, store=self._store
        )

    async def tenants(self) -> list[TenantSummary]:
        """Every tenant that has an access record, in any state."""
        return sorted(
            (
                TenantSummary(
                    id=self.tenant_of(record), label=record.label, state=TenantState(record.state)
                )
                for record in await self.records()
            ),
            key=lambda summary: summary.id,
        )

    async def visible_tenants(
        self, caller: VerifiedCaller, policy: AccessPolicy, *, limit: int, offset: int
    ) -> Page:
        """One page, ordered by IRI, of the tenants ``caller`` may read, and how many there are in all.

        All the access records are read in one query and the rules are applied to them in memory, so
        the cost in queries does not grow with the number of tenants.

        Raises:
            StoredDataInvalid: A record cannot be decoded.
        """
        visible = []
        for record in await self.records():
            access = self.caller_access(record)
            actions = policy.allowed_actions(caller, access, access.tenant)
            if Action.READ in actions:
                visible.append(
                    TenantSummary(
                        id=access.tenant,
                        label=record.label,
                        state=TenantState(record.state),
                        allowed_actions=actions,
                    )
                )
        visible.sort(key=lambda summary: summary.id)
        return Page(
            items=visible[offset : offset + limit], total=len(visible), limit=limit, offset=offset
        )

    def caller_access(self, record: TenantAccess) -> CallerAccess:
        """What the access check knows of a tenant, from its whole record.

        The tenant is the one the record belongs to; the state, grants and prohibitions are the
        record's own. ``visible_tenants`` and the kit build their access check from it.
        """
        return CallerAccess(
            tenant=self.tenant_of(record),
            state=record.state,
            grants=record.grants,
            prohibitions=record.prohibitions,
        )

    async def database_names(self) -> set[str]:
        """The database (and bucket) names the access records store, for every tenant."""
        return {record.database_name for record in await self.records()}
