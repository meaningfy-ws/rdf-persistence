"""Why a commit is refused, before it is sent and after its confirmation failed (split-the-session D-1).

``CommitRefusals`` holds the checks over what a transaction collected: a link to a removed root, a
dependent record of one, and the diagnosis after a failed confirmation (PD-4, PD-5, #226). It
takes the scope, the rules, the ledger, the cascade and the reads, never the session or the
transaction, so ``transaction`` imports this module and not the other way round.
"""

from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import Conflict, InUse
from rdf_persistence.core.domain.sparql import fill, join, term
from rdf_persistence.persistence.services.aggregate_reads import AggregateReads
from rdf_persistence.persistence.services.cascade import Cascade
from rdf_persistence.persistence.services.commit_state import Ledger
from rdf_persistence.persistence.services.referrers import (
    Readable,
    dependent_targets,
    referenced_query,
    row_key,
)
from rdf_persistence.persistence.services.session_scope import CommitRules, SessionScope
from rdf_persistence.persistence.services.unique_keys import (
    KeyClaim,
    diagnosis,
    held,
    key_conflict,
)
from rdf_persistence.persistence.services.write_request import (
    ID_TAKEN,
    READ_VERSIONS,
    changed_text,
)
from rdf_persistence.schema.services import vocabulary as v


class CommitRefusals:
    """The refusals of one commit, read from its ``ledger`` and its ``cascade``.

    ``scope`` and ``rules`` are the session's, ``reads`` its aggregate reads (``heads`` and
    ``referrer_rows``) and ``readable`` the caller's reader of the removed roots, if any.
    """

    def __init__(  # noqa: PLR0913 -- the transaction's six collaborators (D-1)
        self,
        scope: SessionScope,
        rules: CommitRules,
        ledger: Ledger,
        cascade: Cascade,
        reads: AggregateReads,
        readable: Readable | None,
    ) -> None:
        self._scope = scope
        self._rules = rules
        self._ledger = ledger
        self._cascade = cascade
        self._reads = reads
        self._readable = readable

    async def refuse_links_to_removed(self) -> None:
        """An add or replace of this commit that names a removed root of a refusing class is refused
        before anything is sent (PD-5); the types are read only when there is such a link."""
        removals = self._rules.removals
        removed = self._ledger.removed
        named = sorted({target for target, _ in self._ledger.links if target in removed})
        if not named or removals is None:  # links are kept only with removals
            return
        if refused := await self._refusing_among(named):
            root = refused[0]
            rows = {row_key(row): row for target, row in self._ledger.links if target == root}
            ordered = [rows[key] for key in sorted(rows)]
            refusal = await removals.in_use(tuple(refused), root, ordered, self._readable)
            raise self._cascade.veil_in_use(refusal)

    def refuse_dependent_records_of_removed(self) -> None:
        """An add or replace of this commit whose root is a dependent record (a ``dependent_records`` pair)
        of a root the commit removes is refused before anything is sent (#226): the removal's
        cascade would drop the record in the same request, or it would dangle.

        Raises:
            Conflict: Naming the record and the removed root.
        """
        removed = self._ledger.removed
        pairs = self._rules.dependent_records
        if not removed or not pairs:
            return
        for record, triples in sorted(self._ledger.collected.items()):
            if target := min(dependent_targets(record, triples, pairs) & removed, default=None):
                raise Conflict(
                    f"{record} depends on {target}, which the same commit removes",
                    iris=tuple(sorted((record, target))),
                )

    async def _refusing_among(self, roots: list[str]) -> list[str]:
        """The ``roots`` (sorted) that are stored with a refusing class."""
        refusing = {str(c) for c in self._ledger.refusing}
        heads = await self._reads.heads(roots)
        return [h.head_iri for h in heads if refusing & set(h.head_types)]

    async def _referenced_among(self, removed: frozenset[str]) -> tuple[str, ...]:
        """The ``removed`` roots of a refusing class that a root outside ``removed`` refers to, in
        IRI order."""
        candidates = await self._refusing_among(sorted(removed))
        if not candidates:
            return ()
        query = referenced_query(
            candidates, removed, self._scope.registry, self._rules.dependent_records
        )
        return tuple(sorted(str(r.target) for r in await self._scope.rows(query)))

    async def _still_referenced(self) -> InUse | None:
        """The refusal for the removed roots of a refusing class that another aggregate refers to now,
        or ``None``: the rows of the first such root go to ``removals``, those of a referrer this
        transaction removes left out (PD-4). Two reads, whatever the number of roots."""
        removals = self._rules.removals
        if removals is None or not removals.refusing:
            return None
        removed = self._ledger.removed
        if not (roots := await self._referenced_among(removed)):
            return None
        rows = [r for r in await self._reads.referrer_rows(roots[0]) if r.referrer not in removed]
        if not rows:  # the referrer went between the two reads: a lost race
            return None
        refusal = await removals.in_use(roots, roots[0], rows, self._readable)
        return self._cascade.veil_in_use(refusal)

    async def _claims_held(self) -> list[KeyClaim]:
        """The claims of the transaction that another aggregate holds now (PD-9)."""
        text = diagnosis(self._ledger.key_claims, self._scope.registry, self._ledger.excluded())
        return held(self._ledger.key_claims, await self._scope.query(text))

    async def _versions_found(self) -> dict[URIRef, str | None]:
        """The version each graph of the transaction holds now, ``None`` for a graph with none."""
        text = fill(
            READ_VERSIONS,
            graphs=join(
                term(graph)
                for graph in {
                    **self._ledger.roots,
                    **self._ledger.required,
                    **self._ledger.relied,
                    **dict.fromkeys(self._cascade.whole_graphs()),
                }
            ),
            p_version=term(v.VERSION),
        )
        rows = await self._scope.rows(text)
        return {URIRef(r.g): None if r.version is None else str(r.version) for r in rows}

    def _refused(self, graph: URIRef, found: str | None) -> str | None:
        """Why the graph, found at ``found``, refuses the change as it was read, in words about its
        root (PD-20a); None if it does not."""
        root, read_at = self._ledger.roots[graph], self._ledger.read_at[graph]
        if read_at is None:
            return None if found is None else f"{root} already exists"
        return None if found == read_at else changed_text(root, found)

    def _reasons(self, found: dict[URIRef, str | None]) -> dict[str, str]:
        """Root -> why the commit was refused for it, in the order of the sorted roots: the changes
        that no longer fit, and the required graphs that have no version now."""
        reasons = {}
        for graph in sorted(self._ledger.roots, key=self._ledger.roots.__getitem__):
            if (reason := self._refused(graph, found.get(graph))) is not None:
                root = self._ledger.roots[graph]
                if whole := self._cascade.cascaded_whole(root):  # never name the part (PD-10)
                    root, reason = whole, f"a part of {whole} changed since the delete read it"
                reasons[root] = reason
        for graph, root in self._ledger.required.items():
            if found.get(graph) is None:
                reasons[root] = changed_text(root, None)
        for graph, (root, version) in self._ledger.relied.items():
            if (now := found.get(graph)) != version:
                reasons[root] = changed_text(root, now)
        return dict(sorted(reasons.items()))

    async def _taken_activity(self) -> str | None:
        """The IRI of this commit's served activity if either graph of records holds it already (PD-8)."""
        served = self._ledger.served
        if served is None or not self._rules.record_activities:
            return None
        placed = self._ledger.placed_activity()
        taken = await self._scope.ask(
            ID_TAKEN, provenance=term(self._scope.provenance), id=term(URIRef(placed))
        )
        return placed if taken else None

    async def _refused_by_store(self) -> Conflict | None:
        """The refusal no version explains, in the order of PD-4: a key another aggregate holds, a
        removed root still referenced, an activity IRI already taken; none if there is no such cause."""
        if self._ledger.key_claims and (held := await self._claims_held()):
            return key_conflict(held, within_commit=False)
        if (refusal := await self._still_referenced()) is not None:
            return refusal
        if taken := await self._taken_activity():
            return Conflict(f"the activity {taken} already exists")
        return None

    async def diagnose(self) -> None:
        """The confirmation failed: either nothing was written, or the commit applied and another
        writer changed a graph before the ``ASK``. Returns in the second case, else raises (PD-4).

        Two limits of the diagnosis after a failed confirmation (PD-4), documented and not changed:

        * A transaction of removes only whose commit applied, and whose removed root another writer
          added again before the confirming ``ASK``, raises a ``Conflict`` though the commit applied
          (a false conflict, as for an overwritten write).
        * An add whose graph holds triples but no version triple raises a ``Conflict`` with empty
          ``iris`` and the message "lost a race with another writer", since the diagnosis finds no version to blame.
        """
        found = await self._versions_found()
        if any(found.get(graph) == token for graph, token in self._ledger.wrote.items()):
            return  # all or nothing: the commit applied, and a later writer changed some graph
        await self._cascade.refuse_gone_wholes(found, self._ledger.required)
        await self._cascade.refuse_late_parts(self._ledger.removed_graphs())
        reasons = self._reasons(found)
        if not reasons and (refusal := await self._refused_by_store()) is not None:
            raise refusal
        raise Conflict(
            "; ".join(reasons.values())
            or "the commit lost a race with another writer; read again and retry",
            iris=tuple(reasons),
        )
