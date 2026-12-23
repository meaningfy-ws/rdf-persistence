"""A batch of writes: each planned, then all committed as one transaction (PD-12)."""

from collections.abc import Callable
from typing import NamedTuple

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.api.services.reference_check import require_batch_references
from rdf_persistence.api.services.stored_classes import StoredClasses
from rdf_persistence.api.services.write_transforms import WriteTransforms
from rdf_persistence.api.services.written_triples import WrittenTriples
from rdf_persistence.core.domain.exceptions import Conflict
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import Reference
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.persistence.services.referrers import Readable
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.transaction import Transaction
from rdf_persistence.tenancy.services.tenancy import Tenancy


class Planned(NamedTuple):
    """One write of ``write_all`` after its planning: its IRI, class and validated triples."""

    write: PlannedWrite
    iri: str
    cls: ClassDefinition
    triples: list[Triple]
    named: set[URIRef]
    references: list[Reference]  # the body's own, checked once the batch is collected (#932)


class WritePlanning:
    """Plans the writes of a batch and applies them in one transaction."""

    def __init__(
        self,
        documents: Documents,
        tenancy: Tenancy,
        stored_classes: StoredClasses,
        transforms: WriteTransforms,
        triples: WrittenTriples,
        new_iri: Callable[[str, ClassDefinition, str], str],
    ) -> None:
        self._documents = documents
        self._tenancy = tenancy
        self._stored_classes = stored_classes
        self._transforms = transforms
        self._triples = triples
        self._new_iri = new_iri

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
        """What ``Aggregates.write_all`` does; its contract is stated there."""
        planned: list[Planned] = []
        done: list[PlannedWrite] = []
        committing = False
        async with self._tenancy.tenant_session(tenant, principal, guard=guard) as session:
            for i, write in enumerate(writes):
                at(i)
                planned.append(await self.plan(session, tenant, write, guard))
            try:
                async with session.transaction(readable=readable) as t:
                    for i, step in enumerate(planned):
                        at(i)
                        done.append(await self._apply(session, t, step))
                    # all collected: a stale write is left to the commit's Conflict (#932, #708)
                    stale = t.probe.is_stale
                    current = [(i, s.references) for i, s in enumerate(planned) if not stale(s.iri)]
                    await require_batch_references(t, tenant, current, at)
                    at(None)
                    committing = True
            except Conflict as error:
                if committing:
                    self._mark_conflicting(planned, error, at)
                raise
        return done

    @staticmethod
    def _mark_conflicting(
        planned: list[Planned], error: Conflict, at: Callable[[int | None], None]
    ) -> None:
        """``at`` the first write whose IRI the commit's ``error`` lists, if any does."""
        named = [i for i, step in enumerate(planned) if step.iri in error.iris]
        if named:
            at(named[0])

    async def plan(
        self,
        session: Session,
        tenant: str,
        write: PlannedWrite,
        guard: ScopeGuard | None,
    ) -> Planned:
        """The IRI (minted for a create) and the validated triples of one write (PD-12 step 1)."""
        cls = self._documents.aggregates[write.planned_rp_path]
        creating = write.planned_method == WriteMethod.POST
        iri = write.planned_iri or ""
        if creating:
            iri = self._new_iri(tenant, cls, write.planned_rp_path)
        if write.planned_method == WriteMethod.DELETE:
            return Planned(write, iri, cls, [], set(), [])
        read = None if creating else await self._planning_read(session, cls, iri, guard)
        kind = cls if read is None else self._stored_classes.replace_class(read, iri, cls)
        body, media_type = await self._transforms.transformed(
            session,
            kind,
            iri,
            (write.planned_body or "").encode(),
            write.planned_media_type or JSON,
            creating=creating,
            stored=read,
        )
        if creating:
            triples, named, refs = await self._triples.triples(
                tenant, body, media_type, kind, iri, creating=True
            )
            self._triples.require_no_parts(cls, named)
        else:
            triples, named, refs = await self._triples.replace_triples(
                session, body, media_type, kind, iri, read
            )
        return Planned(write, iri, cls, triples, named, refs)

    async def _planning_read(
        self, session: Session, cls: ClassDefinition, iri: str, guard: ScopeGuard | None
    ) -> Stored | None:
        """The aggregate ``iri`` as the planning of a replace needs it, else ``None`` (``_apply`` reads it to write).

        A family, a write transformer or a guard with slot rules needs the stored graph (DD-13).
        """
        slots = guard is not None and guard.has_slot_rules
        if len(self._documents.family(cls)) > 1 or self._transforms.transforms(cls) or slots:
            return await session.stored_graph(iri)
        return None

    async def _apply(self, session: Session, t: Transaction, step: Planned) -> PlannedWrite:
        """Collect one write in the transaction ``t``; answers it with its IRI and new version."""
        write, iri = step.write, step.iri
        version: str | None = None
        if write.planned_method == WriteMethod.POST:
            version = await t.add_graph(iri, step.triples)
        else:
            found = await session.stored_graph(iri)
            expected = write.planned_version or ""
            if write.planned_method == WriteMethod.PUT:
                replacement = self._stored_classes.replacement(
                    found, step.cls, step.named, iri, step.triples
                )
                version = await t.replace_graph(iri, replacement, expected)
            else:
                self._stored_classes.require_class(found, iri, step.cls)
                await t.remove(iri, expected)
        return PlannedWrite(
            planned_method=write.planned_method,
            planned_rp_path=write.planned_rp_path,
            planned_iri=iri,
            planned_version=version,
            planned_body=write.planned_body,
        )
