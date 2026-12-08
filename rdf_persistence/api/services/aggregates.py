"""The use cases of the generic API on one aggregate: create, replace and delete (PD-13, PD-14).

A body becomes validated triples (``Documents``), a session commits them to the tenant's database,
and the aggregate is read back so the caller can answer with what was stored. What the route keeps
for itself is HTTP: negotiation, headers and status.
"""

import json
from collections.abc import Callable
from typing import NamedTuple, cast

from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.services.body_completion import not_a_part_message
from rdf_persistence.api.services.document_scope import Reference
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.reference_check import (
    require_batch_references,
    require_references,
)
from rdf_persistence.collaboration.services.aggregate_validators import (
    WriteTransformers,
    run_write_transformers,
)
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, NotFound
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.services.iris import DEFAULT_IRIS, Iris
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.schema.services.schema_structure import iri_type_of
from rdf_persistence.tenancy.services.tenancy import Tenancy


class _Planned(NamedTuple):
    """One write of ``write_all`` after its planning: its IRI, class and validated triples."""

    write: PlannedWrite
    iri: str
    cls: ClassDefinition
    triples: list[Triple]
    named: set[URIRef]
    references: list[Reference]  # the body's own, checked once the batch is collected (#932)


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
        self._transformers = transformers
        self._types = {rp_path: iri_type_of(cls) for rp_path, cls in documents.aggregates.items()}

    def iri_of(self, tenant: str, rp_path: str, aggregate_id: str) -> str:
        """The IRI of the aggregate served at ``rp_path`` whose id in a path is ``aggregate_id``.

        Raises:
            NotFound: ``aggregate_id`` is not an id the IRI policy mints.
        """
        return str(self._iris.aggregate(tenant, self._types[rp_path], rp_path, aggregate_id))

    def _require_class(self, stored: Stored, iri: str, cls: ClassDefinition) -> None:
        """A route answers only for an aggregate of its own class, or one derived from it (PD-30).

        The refusal reads as a missing aggregate, so it tells nothing of what else has the IRI.
        """
        graph, graph_iri, _ = stored
        if not self._documents.serves(cls, (str(t) for t in graph.objects(URIRef(iri), RDF.type))):
            raise NotFound(f"no graph {graph_iri}")

    def _replace_class(self, found: Stored, iri: str, cls: ClassDefinition) -> ClassDefinition:
        """The class a replace body is read as, the class the aggregate ``iri`` is stored as (DEC-2, DEC-3).

        ``found`` is the aggregate as the caller read it; nothing is read here. A class without a
        descendant is its own stored class.

        Raises:
            NotFound: ``found`` is not of ``cls`` (a class derived from it will do).
        """
        if len(self._documents.family(cls)) == 1:
            return cls
        self._require_class(found, iri, cls)
        types = (str(t) for t in found[0].objects(URIRef(iri), RDF.type))
        return self._documents.stored_class(cls, types)

    def transforms(self, cls: ClassDefinition) -> bool:
        """Whether a write transformer applies to an aggregate of ``cls`` (the class, an ancestor or a descendant)."""
        return self._transformers is not None and self._transformers.applies_to(cls.name)

    async def _transformed(
        self,
        session: Session,
        tenant: str,
        principal: Principal,
        cls: ClassDefinition,
        iri: str,
        data: bytes,
        media_type: str,
        *,
        creating: bool,
        stored: Stored | None = None,
    ) -> tuple[bytes, str]:
        """The body and its media type after the write transformers of ``cls`` (PD-7, DEC-5 to DEC-7).

        Runs in the write's ``session``, which it does not open. A class without a transformer is
        left as it is: nothing is read. Else the body is the plain JSON (a JSON-LD one framed first)
        and the answer is that body with the derived slots set, as JSON. ``stored`` is the aggregate
        ``iri`` as the caller already read it; the transformers' ``old`` is then decoded from it, not
        read again, once it is checked to be of ``cls``.
        """
        transformers = self._transformers
        if transformers is None or not self.transforms(cls):
            return data, media_type
        body = await self._plain(tenant, cls, iri, data, media_type, creating=creating)
        named = self._documents.body_class(body, cls)
        rules = transformers.select(named.name)
        if not rules:
            return data, media_type
        if creating:
            old = None
        elif stored is not None:
            self._require_class(stored, iri, cls)  # a lone class is not checked before (D-4)
            old = transformers.decode_stored(iri, stored)
        else:
            old = await self._stored_model(transformers, session, cls, iri)
        body = await run_write_transformers(
            rules,
            old,
            body,
            principal,
            transformers.reader(session, iri),
            fields=self._documents.field_names(named) - {"id", "type"},
        )
        return json.dumps(body).encode(), JSON

    async def _plain(
        self,
        tenant: str,
        cls: ClassDefinition,
        iri: str,
        data: bytes,
        media_type: str,
        *,
        creating: bool,
    ) -> dict:
        """The plain JSON body of a write: JSON as sent, JSON-LD framed as a read gives it (DEC-7)."""
        if media_type == JSON_LD:
            return await self._documents.framed_body(
                data, cls, iri, creating=creating, tenant=tenant
            )
        return self._documents.plain_body(data)

    async def _stored_model(
        self, transformers: WriteTransformers, session: Session, cls: ClassDefinition, iri: str
    ) -> BaseModel:
        """The stored aggregate ``iri`` as its class, for a transformer's ``old``.

        Raises:
            NotFound: The aggregate has no graph, or is not of ``cls``.
        """
        stored = await session.stored_graph(iri)
        self._require_class(stored, iri, cls)
        return transformers.decode_stored(iri, stored)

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
        self._require_class(stored, iri, cls)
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
            data, media_type = await self._transformed(
                session, tenant, principal, cls, iri, data, media_type, creating=True
            )
            triples, named, references = await self._triples(
                tenant, data, media_type, cls, iri, creating=True
            )
            self._require_no_parts(cls, named)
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
            kind = self._replace_class(found, iri, cls)
            data, media_type = await self._transformed(
                session,
                tenant,
                principal,
                kind,
                iri,
                data,
                media_type,
                creating=False,
                stored=found,
            )
            triples, named, references = await self._replace_triples(
                session, tenant, data, media_type, kind, iri, guard, found
            )
            self._documents.require_form(triples, represented_as)
            if iri == tenant:
                await self._tenancy.vet_root(tenant, triples, principal)
            replacement = self._replacement(found, cls, named, iri, triples)
            async with session.transaction() as t:  # the check and the write are one transaction
                await t.replace_graph(iri, replacement, if_version)
                if found[2] == if_version:  # a stale version is the commit's Conflict, first (#708)
                    await require_references(t, tenant, references)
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
            self._require_class(await session.stored_graph(iri), iri, cls)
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
        planned: list[_Planned] = []
        done: list[PlannedWrite] = []
        committing = False
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            for i, write in enumerate(writes):
                at(i)
                planned.append(await self._plan(session, tenant, principal, write, guard))
            try:
                async with session.transaction(readable=readable) as t:
                    stale: set[str] = set()
                    for i, step in enumerate(planned):
                        at(i)
                        done.append(await self._apply(session, t, step, stale))
                    # every write is collected: a target the batch removes does not count; a write
                    # whose version is stale is left to the commit's Conflict (#932, #708)
                    current = [
                        (i, s.references) for i, s in enumerate(planned) if s.iri not in stale
                    ]
                    await require_batch_references(t, tenant, current, at)
                    at(None)
                    committing = True
            except Conflict as error:
                if committing:
                    named = [i for i, step in enumerate(planned) if step.iri in error.iris]
                    if named:
                        at(named[0])
                raise
        return done

    async def _plan(
        self,
        session: Session,
        tenant: str,
        principal: Principal,
        write: PlannedWrite,
        guard: ScopeGuard | None,
    ) -> "_Planned":
        """The IRI (minted for a create) and the validated triples of one write (PD-12 step 1)."""
        cls = self._documents.aggregates[write.planned_rp_path]
        creating = write.planned_method == WriteMethod.POST
        iri = write.planned_iri or ""
        if creating:
            iri = self._new_iri(tenant, cls, write.planned_rp_path)
        if write.planned_method == WriteMethod.DELETE:
            return _Planned(write, iri, cls, [], set(), [])
        read = None if creating else await self._planning_read(session, cls, iri, guard)
        kind = cls if read is None else self._replace_class(read, iri, cls)
        body, media_type = await self._transformed(
            session,
            tenant,
            principal,
            kind,
            iri,
            (write.planned_body or "").encode(),
            write.planned_media_type or JSON,
            creating=creating,
            stored=read,
        )
        if creating:
            triples, named, refs = await self._triples(
                tenant, body, media_type, kind, iri, creating=True
            )
            self._require_no_parts(cls, named)
        else:
            triples, named, refs = await self._replace_triples(
                session, tenant, body, media_type, kind, iri, guard, read
            )
        return _Planned(write, iri, cls, triples, named, refs)

    async def _planning_read(
        self, session: Session, cls: ClassDefinition, iri: str, guard: ScopeGuard | None
    ) -> Stored | None:
        """The aggregate ``iri`` as the planning of a replace needs it, else ``None`` (``_apply`` reads it to write).

        A family, a write transformer or a guard with slot rules needs the stored graph (DD-13).
        """
        slots = guard is not None and guard.has_slot_rules
        if len(self._documents.family(cls)) > 1 or self.transforms(cls) or slots:
            return await session.stored_graph(iri)
        return None

    async def _apply(
        self, session: Session, t: "Transaction", step: "_Planned", stale: set[str]
    ) -> PlannedWrite:
        """Collect one write in the transaction ``t``; answers it with its IRI and new version.

        ``stale`` gains the IRI of a replace whose version is not the stored one: the commit's
        ``Conflict`` comes before that write's references are checked (#708).
        """
        write, iri = step.write, step.iri
        version: str | None = None
        if write.planned_method == WriteMethod.POST:
            version = await t.add_graph(iri, step.triples)
        else:
            found = await session.stored_graph(iri)
            expected = write.planned_version or ""
            if found[2] != expected:
                stale.add(iri)
            if write.planned_method == WriteMethod.PUT:
                replacement = self._replacement(found, step.cls, step.named, iri, step.triples)
                version = await t.replace_graph(iri, replacement, expected)
            else:
                self._require_class(found, iri, step.cls)
                await t.remove(iri, expected)
        return PlannedWrite(
            planned_method=write.planned_method,
            planned_rp_path=write.planned_rp_path,
            planned_iri=iri,
            planned_version=version,
            planned_body=write.planned_body,
        )

    def _new_iri(self, tenant: str, cls: ClassDefinition, rp_path: str) -> str:
        """The IRI a new aggregate of ``cls`` served at ``rp_path`` gets."""
        return str(self._iris.mint_aggregate(tenant, iri_type_of(cls), rp_path))

    @staticmethod
    def _require_no_parts(cls: ClassDefinition, named: set[URIRef]) -> None:
        """A new aggregate may name no part: none is stored yet (PD-7)."""
        if named:
            raise InvalidBody(f"a new {cls.name} cannot name its parts, found {min(named)}")

    def _replacement(
        self,
        found: Stored,
        cls: ClassDefinition,
        named: set[URIRef],
        iri: str,
        triples: list[Triple],
    ) -> list[Triple]:
        """The triples a replace stores: the body's, and the service's ``internal`` values kept.

        Raises:
            NotFound: ``found`` is not an aggregate of ``cls``.
            InvalidBody: The body names a part ``found`` does not have.
        """
        self._require_class(found, iri, cls)
        self._require_own_parts(found, named, iri)
        return [*triples, *self._documents.internal_values(found[0], triples)]

    @staticmethod
    def _require_own_parts(found: Stored, named: set[URIRef], iri: str) -> None:
        """A body may name only parts the stored aggregate has."""
        foreign = named - set(found[0].subjects())
        if foreign:
            raise InvalidBody(not_a_part_message(min(foreign), iri))

    async def _triples(
        self,
        tenant: str,
        data: bytes,
        media_type: str,
        cls: ClassDefinition,
        iri: str,
        *,
        creating: bool,
    ) -> tuple[list[Triple], set[URIRef], list[Reference]]:
        """The validated triples of the body, rooted at ``iri``, the subjects it names (see ``Documents.parse``) and its references (#932)."""
        graph, named = await self._documents.parse(
            data, media_type, cls, iri, creating=creating, tenant=tenant
        )
        triples = await self._validated(graph, completed=False)
        return triples, named, self._documents.references_in(graph)

    async def _replace_triples(
        self,
        session: Session,
        tenant: str,
        data: bytes,
        media_type: str,
        cls: ClassDefinition,
        iri: str,
        guard: ScopeGuard | None,
        stored: Stored | None,
    ) -> tuple[list[Triple], set[URIRef], list[Reference]]:
        """The triples a replace body gives: parsed, completed with what its caller may not read, then validated (D-5).

        ``stored`` is the aggregate as the write read it in ``session``; a ``guard`` always has it.
        With the references of the body as sent: the statements added to complete it are no body's.

        Raises:
            InvalidBody: See ``_triples``; the body names a part outside the caller's view; or the
                completed body does not conform (no slot is named).
            NotFound: The caller may not see the aggregate.
            Forbidden: The body drops, re-mints or states a hidden slot.
        """
        graph, named = await self._documents.parse(
            data, media_type, cls, iri, creating=False, tenant=tenant
        )
        whole, added = await self._completed(session, iri, graph, guard, stored)
        triples = await self._validated(whole, completed=added)
        return triples, named, self._documents.references_in(graph)

    @staticmethod
    async def _completed(
        session: Session, iri: str, graph: Graph, guard: ScopeGuard | None, stored: Stored | None
    ) -> tuple[Graph, bool]:
        """``graph``, a replace body, with the statements its caller may not read kept, and whether any was added (D-5).

        System reach (``guard`` none) keeps nothing apart. ``stored`` is not read again (DD-12).
        """
        if guard is None:
            return graph, False
        whole = await session.completed(iri, graph, stored=stored)
        return whole, whole is not graph

    async def _validated(self, graph: Graph, *, completed: bool) -> list[Triple]:
        """The triples of ``graph``, once it conforms; a ``completed`` graph never has its failure name a slot (D-5).

        Raises:
            InvalidBody: A shape is violated.
        """
        try:
            await self._documents.validate(graph)
        except InvalidBody:
            if completed:  # the message could quote a value the caller may not read
                raise InvalidBody("the body does not conform") from None
            raise
        # rdflib types a graph's terms as Node; a parsed body holds only URIs, literals and blank nodes
        return cast(list[Triple], list(graph))
