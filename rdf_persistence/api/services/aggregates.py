"""The use cases of the generic API on one aggregate: create, replace and delete (PD-13, PD-14).

A body becomes validated triples (``Documents``), a session commits them to the tenant's database,
and the aggregate is read back so the caller can answer with what was stored. What the route keeps
for itself is HTTP: negotiation, headers and status.
"""

from collections.abc import Callable
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.reference_check import require_references
from rdf_persistence.api.services.stored_classes import StoredClasses
from rdf_persistence.api.services.write_planning import WritePlanning
from rdf_persistence.api.services.write_transforms import WriteTransforms
from rdf_persistence.api.services.written_triples import WrittenTriples
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import Reference
from rdf_persistence.persistence.services.generated.rp_persistence_services import PlannedWrite
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.write_request import changed_text
from rdf_persistence.schema.services.schema_roots import iri_type_of
from rdf_persistence.tenancy.services.tenancy import Tenancy


class Aggregates:
    """Reads, creates, replaces and deletes the aggregates of a tenant on behalf of a principal."""

    def __init__(
        self,
        documents: Documents,
        tenancy: Tenancy,
        iris: Iris = DEFAULT_IRIS,
        *,
        transformers: WriteTransformers | None = None,
    ) -> None:
        self._documents = documents
        self._tenancy = tenancy
        self._iris = iris
        self._types = {rp_path: iri_type_of(cls) for rp_path, cls in documents.aggregates.items()}
        self._stored_classes = StoredClasses(documents)
        self._transforms = WriteTransforms(
            documents, transformers, self._stored_classes.require_class
        )
        self._written = WrittenTriples(documents)
        self._planning = WritePlanning(
            documents,
            tenancy,
            self._stored_classes,
            self._transforms,
            self._written,
            self._new_iri,
        )

    def iri_of(self, tenant: str, rp_path: str, aggregate_id: str) -> str:
        """The IRI of the aggregate served at ``rp_path`` whose id in a path is ``aggregate_id``.

        Raises:
            NotFound: ``aggregate_id`` is not an id the IRI policy mints.
        """
        return str(self._iris.aggregate(tenant, self._types[rp_path], rp_path, aggregate_id))

    def transforms(self, cls: ClassDefinition) -> bool:
        """Whether a write transformer applies to an aggregate of ``cls`` (the class, an ancestor or a descendant)."""
        return self._transforms.transforms(cls)

    async def read(
        self,
        tenant: str,
        principal: Principal,
        iri: str,
        cls: ClassDefinition,
        *,
        guard: ScopeGuard | None,
    ) -> Stored:
        """The aggregate ``iri``, as stored; ``guard`` is the caller's check (``None``: system reach, said outright).

        Raises:
            NotFound: The aggregate has no graph, or is not of ``cls`` (a class derived from it will do).
        """
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            stored = await session.get_graph(iri)
        self._stored_classes.require_class(stored, iri, cls)
        return stored

    async def create(
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        rp_path: str,
        data: bytes,
        media_type: str,
        represented_as: str = JSON,
        *,
        guard: ScopeGuard | None,
    ) -> tuple[str, Stored]:
        """Store the body ``data`` as a new aggregate of ``cls`` served at ``rp_path``; answers its minted IRI and what was stored.

        ``represented_as`` is the representation the caller will be answered in; a write the
        aggregate has no such form for is refused before anything is stored. ``guard`` is the
        caller's check (none: system reach), which also tells what the writer may read.

        Raises:
            NotAcceptable: The aggregate has no form in ``represented_as``; nothing was stored.
            InvalidBody: The body is not a valid ``cls`` (see ``Documents.parse`` and ``validate``), or,
                with parts beside their root, names a part (PD-7).
        """
        iri = self._new_iri(tenant, cls, rp_path)
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            data, media_type = await self._transforms.transformed(
                session, cls, iri, data, media_type, creating=True
            )
            triples, named, references = await self._written.triples(
                tenant, data, media_type, cls, iri, creating=True
            )
            self._written.require_no_parts(cls, named)
            self._documents.require_form(triples, represented_as)
            async with session.transaction() as t:  # the check and the write are one transaction
                await t.add_graph(iri, triples)
                await require_references(t, tenant, references)
            return iri, await session.get_graph(iri)

    async def replace(
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        data: bytes,
        media_type: str,
        if_version: str,
        represented_as: str = JSON,
        *,
        guard: ScopeGuard | None,
    ) -> Stored:
        """Replace the aggregate ``iri`` by the body ``data`` if it is still at ``if_version``; answers what was stored.

        ``represented_as`` is the representation the caller will be answered in; a replacement the
        aggregate has no such form for is refused before anything changes. ``guard`` is the
        caller's check (none: system reach), which also tells what the writer may read.

        What the service stored in the aggregate's ``internal`` slots stays: no body can set them.

        Raises:
            InvalidBody: The body is not a valid ``cls`` rooted at ``iri``, or, with parts beside
                their root, names a part the aggregate does not store (PD-7), or, for a tenant's
                root, gives the tenant another label than its record has (PD-3) or is refused by a
                root validator.
            NotFound: The aggregate has no graph, or is not of ``cls`` (a class derived from it will do),
                or the caller may not see it.
            Forbidden: The body drops, re-mints or states a slot the caller may not read (D-5).
            Conflict: Its version is not ``if_version``; nothing changed.
        """
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            found = await session.stored_graph(iri)
            return await self._replaced(
                session, cls, iri, found, data, media_type, if_version, represented_as, []
            )

    async def update(
        self,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        body: dict[str, Any],
        if_version: str,
        *,
        guard: ScopeGuard | None,
        max_bytes: int | None = None,
    ) -> Stored:
        """``replace`` of what the caller may see, with the slots ``body`` names changed (graphql-read-write D-8).

        A ``null`` drops its slot. A reference already there is not checked again. ``max_bytes`` bounds
        the changed document, counted as the body a REST client sends for it (none: no bound).

        Raises:
            As ``replace``; also InvalidBody for a key that is no slot, Forbidden for a key naming a
            hidden slot, with a value or not, and PayloadTooLarge for a document over ``max_bytes``.
        """
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            found = await session.stored_graph(iri)
            self._stored_classes.require_class(found, iri, cls)
            kind = self._stored_classes.replace_class(found, iri, cls)
            held = found[2]  # the version merged: a newer ``if_version`` must not write it back
            limit = max_bytes if held == if_version else None  # a stale version is a conflict first
            data, already = await self._written.update_body(session, iri, kind, found, body, limit)
            moved = Conflict(changed_text(iri, held), iris=(iri,)) if held != if_version else None
            return await self._replaced(
                session, cls, iri, found, data, JSON_LD, if_version, JSON, already, moved
            )

    async def _replaced(
        self,
        session: Session,
        cls: ClassDefinition,
        iri: str,
        found: Stored,
        data: bytes,
        media_type: str,
        if_version: str,
        represented_as: str,
        already: list[Reference],
        outdated: Conflict | None = None,
    ) -> Stored:
        """``replace`` from the stored graph ``found`` on; ``already`` are the references not checked again.

        ``outdated`` is raised in place of the write, once the body has passed.
        """
        tenant = session.tenant
        kind = self._stored_classes.replace_class(found, iri, cls)
        data, media_type = await self._transforms.transformed(
            session, kind, iri, data, media_type, creating=False, stored=found
        )
        triples, named, references = await self._written.replace_triples(
            session, data, media_type, kind, iri, found
        )
        self._documents.require_form(triples, represented_as)
        if iri == tenant:
            await self._tenancy.vet_root(tenant, triples, session.principal)
        replacement = self._stored_classes.replacement(found, cls, named, iri, triples)
        async with session.transaction() as t:  # the check and the write are one transaction
            if outdated:
                raise outdated
            await t.replace_graph(iri, replacement, if_version)
            if not t.probe.is_stale(iri):  # a stale version is the commit's Conflict, first (#708)
                await require_references(t, tenant, [r for r in references if r not in already])
        return await session.get_graph(iri)

    async def remove(
        self,
        tenant: str,
        principal: Principal,
        iri: str,
        if_version: str,
        cls: ClassDefinition,
        *,
        readable: Readable | None = None,
        guard: ScopeGuard | None,
    ) -> None:
        """Delete the aggregate ``iri`` if it is still at ``if_version``.

        ``readable`` says which referrers the caller may read; it shapes the ``InUse`` of a refusal.
        ``None`` names every referrer in system reach and, with a ``guard``, those the guard lets the
        caller read. ``guard`` is the caller's check, so a delete rule's reader hides what the caller
        may not read (``None``: system reach, said outright).

        Raises:
            NotFound: The aggregate has no graph, or is not of ``cls`` (a class derived from it will do).
            Conflict: Its version is not ``if_version``; nothing changed.
            Refused: (a ``Conflict``) A delete rule refuses; nothing changed.
            InUse: (a ``Conflict``) Its class refuses deletion while referred to and another aggregate
                still refers to it; nothing changed.
        """
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            self._stored_classes.require_class(await session.stored_graph(iri), iri, cls)
            await session.remove(iri, if_version, readable=readable)

    async def write_all(
        self,
        tenant: str,
        principal: Principal,
        writes: list[PlannedWrite],
        *,
        at: Callable[[int | None], None],
        guard: ScopeGuard | None,
        readable: Readable | None,
    ) -> list[PlannedWrite]:
        """Apply ``writes`` in one transaction, all or nothing (PD-12); answers them with ``planned_iri`` set and ``planned_version`` the new version (none for a delete).

        ``at(i)`` is called before the work of write ``i``, in the planning pass and again in the
        commit pass, so a refusal carries its write's index; ``at(None)`` follows the commit pass,
        so a commit refusal names its write itself: ``at(j)`` for the lowest ``j`` whose IRI a
        ``Conflict`` lists, else the index stays ``None``. ``guard`` and ``readable`` are as in
        ``create`` and ``remove``.

        Raises:
            InvalidBody: A body is not valid for its class, or a create names parts, or a replace
                names a part the aggregate does not store.
            NotFound: A replaced or deleted aggregate has no graph, or is not of its class.
            Conflict: (or ``KeyConflict``, ``InUse``, ``Refused``) a version changed, or a guard
                or rule refuses; nothing changed.
        """
        return await self._planning.write_all(
            tenant, principal, writes, at=at, guard=guard, readable=readable
        )

    def _new_iri(self, tenant: str, cls: ClassDefinition, rp_path: str) -> str:
        """The IRI a new aggregate of ``cls`` served at ``rp_path`` gets."""
        return str(self._iris.mint_aggregate(tenant, iri_type_of(cls), rp_path))
