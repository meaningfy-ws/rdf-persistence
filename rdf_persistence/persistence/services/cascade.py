"""The dependence of a transaction: the parts it writes, the cascade of a removal and the diagnosis
after a refused commit (dependent-aggregates PD-3 to PD-11, session-and-converter-structure PD-1).

``Cascade`` holds what the transaction learns about wholes and their parts. It takes plain values and
callables, never the session or the transaction, so ``session`` imports this module and not the
other way round.
"""

from collections.abc import Awaitable, Callable, Collection, Sequence

from rdflib import RDF, URIRef
from rdflib.query import ResultRow

from rdf_persistence.core.domain.exceptions import (
    CommitTooLarge,
    Conflict,
    Forbidden,
    InUse,
    InvalidIri,
    NotFound,
)
from rdf_persistence.core.domain.generated.rp_core import DependenceLink
from rdf_persistence.core.domain.sparql import SparqlTerm, Triple
from rdf_persistence.persistence.services.dependence import (
    discovered,
    discovery_query,
    holding_wholes_query,
    late_part_roots_query,
    link_of,
    no_late_part_guard,
    pointed_whole,
    reached_by_mark,
    whole_ask,
    whole_guard,
)

Refusal = Conflict | NotFound | Forbidden | RuntimeError


def veiled(error: Refusal, whole: str) -> Refusal:
    """``error``, raised for a cascaded part the caller may not read, as the same kind of error
    naming ``whole`` and "a dependent part" only; the original stays its cause, for logs (PD-10,
    A-6). The type is kept, so the answer's status is the same."""
    text = f"{whole} cannot be removed: a dependent part of it refuses or changed"
    if isinstance(error, Conflict):
        return type(error)(text, iris=(whole,))
    return type(error)(text)


class Cascade:
    """The parts a transaction writes, the parts a removal drags along and what the diagnosis needs
    of them.

    ``graph_of`` is the session's graph of an aggregate IRI, ``query`` runs a ``SELECT`` and keeps
    its rows, and ``asked`` answers an ``ASK`` text.
    """

    def __init__(  # noqa: PLR0913 -- the session's four values and its three callables (PD-1)
        self,
        links: Sequence[DependenceLink],
        root_limit: int,
        registry: URIRef,
        may_read: Callable[[str], bool] | None,
        *,
        graph_of: Callable[[str], URIRef],
        query: Callable[[str], Awaitable[list[ResultRow]]],
        asked: Callable[[str], Awaitable[bool]],
    ) -> None:
        self._links = tuple(links)
        self._root_limit = root_limit  # the most roots a commit may hold (the session's limit)
        self._registry = registry
        self._may_read = may_read
        self._graph_of = graph_of
        self._query = query
        self._asked = asked
        # part -> (its whole, its link), read from the collected triples (PD-3)
        self._parts: dict[str, tuple[str, DependenceLink]] = {}
        # graph of each whole a store guard covers -> (the part, the whole), for the diagnosis (PD-11)
        self._wholes: dict[URIRef, tuple[str, str]] = {}
        # root with a no-late-part guard -> the root it names (PD-7)
        self._unlated: dict[str, str] = {}
        # part the cascade reached -> the explicitly removed root it came from (PD-10)
        self._cascaded: dict[str, str] = {}
        # part written -> the roots its marked slots name; the parts a removal swept (D-3, D-5)
        self._swept_targets: dict[str, set[str]] = {}
        self._swept: set[str] = set()
        self._kept: set[str] = set()  # swept parts the commit writes itself, so keeps or removes

    def _unguarded(self, removed_graphs: Collection[URIRef]) -> list[URIRef]:
        """The graphs no late part is looked for in: the removed ones and the kept swept ones."""
        return sorted({*removed_graphs, *(self._graph_of(p) for p in self._kept)})

    def is_swept(self, root: str) -> bool:
        """Whether the cascade reached ``root`` through a marked slot: a full delete, not a part (D-4)."""
        return root in self._swept

    def note_part(self, iri: str, triples: Sequence[Triple]) -> DependenceLink | None:
        """Keep the whole a part points to (PD-3); its link, or ``None`` when ``iri`` is no part.

        Raises:
            InvalidBody: No pointer value, several, or the part's own IRI (A-7).
        """
        types = (o for s, p, o in triples if s == URIRef(iri) and p == RDF.type)
        link = link_of(types, self._links)
        if link is not None and (whole := pointed_whole(iri, triples, link)) is not None:
            self._parts[str(iri)] = (str(whole), link)
        self._note_swept(iri, triples, link)
        return link

    def _note_swept(self, iri: str, triples: Sequence[Triple], link: DependenceLink | None) -> None:
        """Keep the roots a part's marked slots name; never a whole, a mark is no pointer (D-5)."""
        marks = {URIRef(p) for p in (link.swept_pointers or ())} if link else set()
        targets = {str(o) for s, p, o in triples if s == URIRef(iri) and p in marks}
        if targets:
            self._swept_targets[str(iri)] = targets

    def whole_of(self, part: str) -> str | None:
        """The whole the part ``part`` points to, as ``note_part`` kept it; ``None`` when it stands
        alone (#909)."""
        kept = self._parts.get(str(part))
        return None if kept is None else kept[0]

    def whole_graphs(self) -> list[URIRef]:
        """The graph of each whole a store guard covers, in the order they were guarded."""
        return list(self._wholes)

    def cascaded_whole(self, root: str) -> str | None:
        """The explicitly removed root the cascade reached ``root`` from; none if it did not."""
        return self._cascaded.get(root)

    async def expand(
        self,
        roots: set[str],
        held: Callable[[str], bool],
        remove_read: Callable[[str, str, str | None], Awaitable[None]],
    ) -> None:
        """Every part of a removed root is removed with it (PD-5). A part the transaction holds a
        change for (``held``) is not collected again, but it is still discovered from; a session with
        no links discovers nothing. ``remove_read(part, version, class_iri)`` collects a removal.

        Raises:
            CommitTooLarge: The roots removed and found are more than the session's root limit (PD-6).
        """
        if self._links and roots:
            for part, (whole, class_iri, version) in (await self._discover(roots)).items():
                origin = self._cascaded.get(whole, whole)
                if held(part):
                    if part in self._swept:
                        self._kept.add(part)  # written in this commit: not a late part (D-5)
                    continue
                self._cascaded[part] = origin
                try:
                    await remove_read(part, version, class_iri)
                except (Conflict, NotFound, Forbidden, RuntimeError) as error:
                    if self.named(part) == part:
                        raise
                    raise veiled(error, self._cascaded[part]) from error

    async def _discover(self, roots: set[str]) -> dict[str, tuple[str, str, str]]:
        """Part -> ``(its whole, class, version)`` of every part under ``roots``, in the order of the
        levels, one query per level, each root read once (PD-6, A-7)."""
        limit = self._root_limit
        seen, found, level = set(roots), {}, sorted(roots)
        while level:
            text = discovery_query([URIRef(w) for w in level], self._links, self._registry, limit)
            result = await self._query(text)
            level = []
            for row in result:
                whole, part, class_iri, version = discovered(row)
                if part not in seen:
                    seen.add(part)
                    level.append(part)
                    found[part] = (whole, class_iri, version)
                    if reached_by_mark(row):
                        self._swept.add(part)
            if len(seen) > limit:
                raise CommitTooLarge(
                    f"the removal and its dependent parts are more than the {limit} roots "
                    "one commit holds"
                )
        return found

    def refuse_parts_of_removed(self, removed: Collection[str]) -> None:
        """An add or replace of a part whose whole this commit removes (``removed``, by cascade or
        not) is refused before anything is sent (PD-5, step 2).

        Raises:
            Conflict: A part is added or replaced under a removed root, explicit or cascaded; naming
                both, nothing is sent (A-2, G-1).
        """
        for part, (whole, _) in sorted(self._parts.items()):
            if whole in removed:
                self._refuse(part, whole, "depends on")
        for part, targets in sorted(self._swept_targets.items()):
            for target in sorted(targets & set(removed)):
                self._refuse(part, target, "goes with")

    def _refuse(self, part: str, root: str, verb: str) -> None:
        named = self.named(root)
        raise Conflict(
            f"{part} {verb} {named}, which the same commit removes",
            iris=tuple(sorted((part, named))),
        )

    def named(self, root: str) -> str:
        """The root to name for ``root`` in a refusal: a cascaded part the caller may not read gives
        the removed root it came from (PD-10)."""
        may = self._may_read
        if root in self._cascaded and may is not None and not may(root):
            return self._cascaded[root]
        return root

    def veil_in_use(self, error: InUse) -> InUse:
        """``error`` with every cascaded part the caller may not read replaced by the removed root it
        came from, in ``iris`` and in the message (PD-10); the referrers are the caller's own."""
        hidden = {iri for iri in error.iris if self.named(iri) != iri}
        if not hidden:
            return error
        iris = tuple(sorted({self.named(iri) for iri in error.iris}))
        which = "it" if len(iris) == 1 else "each"
        text = (
            f"{', '.join(iris)} cannot be removed: a dependent part of {which} is still referred to"
        )
        veiled_error = InUse(
            text,
            iris=iris,
            referrers=error.referrers,
            more_count=error.more_count,
            hidden_count=error.hidden_count,
            filtered=error.filtered,
        )
        veiled_error.__cause__ = error
        return veiled_error

    async def check_wholes(
        self, removed: Collection[str], collected: dict[str, tuple[Triple, ...]], first: int
    ) -> list[SparqlTerm]:
        """Every part of this commit has its whole (PD-3, G-2): a whole this commit adds or replaces
        (``collected``) is judged by its collected triples, any other by an ``ASK`` and a guard of
        the request. A whole this commit removes is not judged here. The guards returned are the
        transaction's next ones: the *i*-th has the index ``first + i``.

        Raises:
            NotFound: Naming the whole: it is no aggregate of the tenant, is absent, or is of no
                whole class.
        """
        guards: list[SparqlTerm] = []
        for part, (whole, link) in sorted(self._parts.items()):
            if whole in removed:
                continue
            if whole in collected:
                self._judge_collected(whole, link, collected[whole])
            else:
                guards.append(await self._guard_whole(part, whole, link, first + len(guards)))
        return guards

    @staticmethod
    def _judge_collected(whole: str, link: DependenceLink, triples: Sequence[Triple]) -> None:
        types = {str(o) for s, p, o in triples if s == URIRef(whole) and p == RDF.type}
        if not types & set(link.whole_classes):
            raise NotFound(f"{whole} is not of a class a part may depend on")

    async def _guard_whole(
        self, part: str, whole: str, link: DependenceLink, index: int
    ) -> SparqlTerm:
        try:
            graph = self._graph_of(whole)
        except InvalidIri as error:
            raise NotFound(f"{whole} does not exist in this tenant") from error
        if not await self._asked(whole_ask(graph, URIRef(whole), link)):
            raise NotFound(f"{whole} does not exist or is not of a class a part may depend on")
        guard = whole_guard(graph, URIRef(whole), link, index)
        self._wholes[graph] = (part, whole)
        return guard

    def late_part_guards(self, removed_graphs: Collection[URIRef]) -> list[SparqlTerm]:
        """The one no-late-part guard over the roots of ``unlated`` (PD-7, D-11); none when there
        is no root to guard."""
        if not self._unlated:
            return []
        guard = no_late_part_guard(
            map(URIRef, self._unlated),
            self._unguarded(removed_graphs),
            self._links,
            self._registry,
            0,
        )
        return [guard]

    def note_unlated(self, removed: Collection[str]) -> None:
        """Keep each removed root with the root to name for it, for the diagnosis (PD-10, PD-11);
        none for a session with no links."""
        if self._links:
            self._unlated = {root: self._cascaded.get(root, root) for root in removed}

    async def refuse_gone_wholes(
        self, found: dict[URIRef, str | None], present: Collection[URIRef] = ()
    ) -> None:
        """A whole a part relies on that has no version now, or is of no whole class, is
        ``NotFound``: a retry cannot succeed (PD-11). A whole in ``present`` has a presence guard
        in the commit, so its loss is that guard's ``Conflict`` (#932)."""
        holding: set[str] | None = None  # asked once, for all the wholes, when first needed
        for graph, (_, whole) in sorted(self._wholes.items(), key=lambda item: item[1][1]):
            if graph in present:
                continue
            if found.get(graph) is None:
                raise NotFound(f"{whole} does not exist or is not of a class a part may depend on")
            if holding is None:
                holding = await self._holding_wholes()
            if whole not in holding:
                raise NotFound(f"{whole} does not exist or is not of a class a part may depend on")

    async def _holding_wholes(self) -> set[str]:
        """The wholes, among those a store guard covers, that hold a version and a whole class."""
        pairs = [
            (graph, URIRef(whole), self._parts[part][1])
            for graph, (part, whole) in self._wholes.items()
        ]
        return {str(row.whole) for row in await self._query(holding_wholes_query(pairs))}

    async def refuse_late_parts(self, removed_graphs: Collection[URIRef]) -> None:
        """A part written since discovery under a removed root: ``Conflict`` naming the root (PD-11).
        One query for all the roots; the root named is the first, in sorted order, it returns."""
        if not self._unlated:
            return
        query = late_part_roots_query(
            map(URIRef, self._unlated), self._unguarded(removed_graphs), self._links, self._registry
        )
        late = {str(row.root) for row in await self._query(query)}
        for root, named in sorted(self._unlated.items()):
            if root in late:
                raise Conflict(
                    f"a part of {named} was added since its parts were read; retry", iris=(named,)
                )
