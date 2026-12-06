"""The session's reads of aggregates: one, many, by value, by listing (split-the-session D-1).

``AggregateReads`` is built by ``Session`` with the scope, the rules and the listings; the
session's public read members delegate to it, with their docstrings (D-6).
"""

from collections.abc import AsyncIterator, Iterable, Sequence
from typing import cast

from pydantic import BaseModel
from rdflib import BNode, Graph, Literal, URIRef

from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.generated.rp_core import KeyDuplicate, RegistryKind
from rdf_persistence.core.domain.sparql import (
    SparqlTerm,
    fill,
    fill_terms,
    fragment,
    join,
    term,
    term_list,
)
from rdf_persistence.persistence.services.find_filters import filters
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    AggregateHead,
    Condition,
    ListPlan,
    ListProjection,
    ListRequest,
)
from rdf_persistence.persistence.services.listing import Listings, condition_patterns
from rdf_persistence.persistence.services.referrers import (
    READ_REFERRERS,
    referrers_pattern,
    row_of,
)
from rdf_persistence.persistence.services.session_scope import CommitRules, SessionScope
from rdf_persistence.persistence.services.stored_triples import tracking_of
from rdf_persistence.persistence.services.unique_keys import duplicates, duplicates_query
from rdf_persistence.provenance.services.provenance import first_class
from rdf_persistence.schema.services import vocabulary as v

# What a read of an aggregate answers: its triples with the bookkeeping, the graph that holds them
# (where the tracking statements are made, PD-7) and its version token.
Stored = tuple[Graph, URIRef, str]

READ_STORED = """
SELECT ?version ?created ?creator ?contributor ?type WHERE {
  GRAPH $graph {
    $graph $p_version ?version .
    OPTIONAL { $graph $p_created ?created }
    OPTIONAL { $graph $p_creator ?creator }
    OPTIONAL { $graph $p_contributor ?contributor }
    OPTIONAL { $root a ?type }
  }
}
"""
READ_GRAPH = "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $graph { ?s ?p ?o } }"
READ_ROOT_VALUES = "SELECT ?p ?o WHERE { GRAPH $graph { $iri ?p ?o FILTER (?p IN ($predicates)) } }"
READ_ROOT_TEXTS = "SELECT ?s ?o WHERE { VALUES (?s ?g) { $pairs } GRAPH ?g { ?s $predicate ?o } }"
READ_NAMED_KEYS = (
    "SELECT DISTINCT ?key WHERE { GRAPH ?g { ?s $p_file_key ?key } FILTER (?key IN ($keys)) }"
)
# The registered aggregates among $members: each one's types and version (PD-6).
READ_HEADS = """
SELECT ?m ?type ?version WHERE {
  VALUES ?m { $members }
  GRAPH $registry { ?g $p_kind $aggregate ; $p_owned_by ?m }
  GRAPH ?g { ?m a ?type . ?g $p_version ?version }
}
"""
# The whole graph of every registered aggregate whose root has $predicate (with the object $object,
# or any), one row per triple and root (PD-28). The predicate pattern comes first, so the store
# starts from the triples that hold it and not from every aggregate.
READ_GRAPHS_WITH = """
SELECT DISTINCT ?root ?s ?p ?o WHERE {
  GRAPH ?g { ?root $predicate $object }
  GRAPH $registry { ?g $p_kind $aggregate ; $p_owned_by ?root }
  GRAPH ?g { ?s ?p ?o }
}
"""
# Is $iri an aggregate of class $type whose graph holds every statement of $patterns (PD-7)?
MATCHES = "ASK { GRAPH $graph { ?root a $type . $patterns FILTER (?root = $iri) } }"


class AggregateReads:
    """The reads of aggregates of one session, through its scope."""

    def __init__(self, scope: SessionScope, rules: CommitRules, listings: Listings | None) -> None:
        self._scope = scope
        self._rules = rules
        self._listings = listings

    async def stored(self, graph: URIRef, root: str) -> tuple[str, Tracked, str | None]:
        """The version and tracking stored for ``graph``, and the class IRI of its ``root`` (the first
        in sorted order, none if it has no type); raises NotFound if it holds none."""
        text = fill(
            READ_STORED,
            graph=term(graph),
            root=term(URIRef(root)),
            p_version=term(v.VERSION),
            p_created=term(v.CREATED),
            p_creator=term(v.CREATOR),
            p_contributor=term(v.CONTRIBUTOR),
        )
        rows = await self._scope.rows(text)
        if not rows:
            raise NotFound(f"no graph {graph}")
        return (
            str(rows[0].version),
            tracking_of(rows),
            first_class(r.type for r in rows if r.type is not None),
        )

    async def get_graph(self, iri: str) -> Stored:
        """The stored triples of the aggregate, the graph IRI that holds them and its version."""
        graph = self._scope.graph(iri)
        result = await self._scope.query(fill(READ_GRAPH, graph=term(graph)))
        stored = result.graph or Graph()
        version = stored.value(graph, v.VERSION)
        if version is None:
            raise NotFound(f"no graph {graph}")
        return stored, graph, str(version)

    async def page(self, plan: ListPlan) -> Graph:
        """The triples of one page of a listing."""
        return await self._scope.catalogue.construct(plan)

    async def referrer_rows(self, iri: str) -> list[ReferrerRow]:
        """What the tenant's aggregate graphs say that refers to ``iri``."""
        text = fill(
            READ_REFERRERS,
            pattern=referrers_pattern(
                URIRef(iri), self._scope.registry, self._rules.dependent_records, SparqlTerm("")
            ),
        )
        rows = [row_of(r) for r in await self._scope.rows(text)]
        guard = self._scope.checking
        if guard is None:
            return rows
        classes: dict[str, set[str]] = {}
        for row in rows:
            classes.setdefault(row.referrer, set()).add(row.referrer_class)
        # the predicate is the statement's subject's: the part's class, else the referrer's own
        return [
            row
            for row in rows
            if not guard.refuses_predicate(
                [row.subject_class] if row.subject_class else classes[row.referrer], row.predicate
            )
        ]

    async def root_values(
        self, iri: str, predicates: Sequence[URIRef]
    ) -> dict[URIRef, set[URIRef | Literal | BNode]]:
        """What the aggregate ``iri`` states of its root with each of ``predicates``.

        Outside a trusted block, a predicate the caller may not read in some class states nothing.
        """
        found = await self.stored_root_values(iri, predicates)
        if (guard := self._scope.checking) is not None:
            for predicate in found:
                if guard.refused_slot(str(predicate)) is not None:
                    found[predicate] = set()
        return found

    async def stored_root_values(
        self, iri: str, predicates: Sequence[URIRef]
    ) -> dict[URIRef, set[URIRef | Literal | BNode]]:
        """As ``root_values``, but no slot rule narrows it: the toolkit's own read of what is stored.

        For a check that must hold whatever the caller may read (a part keeps its whole); never a
        source of what a surface shows. The caller still needs to read the aggregate itself.
        """
        return await self._root_values(self._scope.graph(iri), iri, predicates)

    async def assignees(self, iri: str) -> frozenset[str]:
        """The principals the root ``iri`` is assigned to; the read is checked like any other (D-5)."""
        graph = self._scope.graph(iri)
        values = await self._root_values(graph, iri, [v.WORKFLOW_ASSIGNEES])
        return frozenset(str(o) for o in values[v.WORKFLOW_ASSIGNEES])

    async def _root_values(
        self, graph: URIRef, iri: str, predicates: Sequence[URIRef]
    ) -> dict[URIRef, set[URIRef | Literal | BNode]]:
        text = fill(
            READ_ROOT_VALUES,
            graph=term(graph),
            iri=term(URIRef(iri)),
            predicates=term_list(list(predicates)),
        )
        found: dict[URIRef, set[URIRef | Literal | BNode]] = {p: set() for p in predicates}
        for row in await self._scope.rows(text):
            found[cast(URIRef, row.p)].add(cast(URIRef | Literal | BNode, row.o))
        return found

    async def root_texts(self, iris: Sequence[str], predicate: URIRef) -> dict[str, str]:
        """The text each of ``iris`` states of its root with ``predicate``.

        Outside a trusted block, a predicate the caller may not read in some class gives no text.
        """
        if not iris:
            return {}
        if (guard := self._scope.checking) is not None and guard.refused_slot(str(predicate)):
            return {}
        pairs = join(
            fragment("($s $g)", s=term(URIRef(i)), g=term(self._scope.graph(i)))
            for i in dict.fromkeys(iris)
        )
        text = fill(READ_ROOT_TEXTS, pairs=pairs, predicate=term(predicate))
        found: dict[str, str] = {}
        for row in await self._scope.rows(text):
            if isinstance(row.o, Literal):
                value = str(row.o)
                key = str(row.s)
                found[key] = min(value, found.get(key, value))
        return found

    def not_aggregates(self, iris: Iterable[str]) -> list[str]:
        """The ``iris`` the policy does not mint for an aggregate of this tenant."""
        return [i for i in iris if not self._scope.iris.is_aggregate(self._scope.tenant, i)]

    async def heads(self, iris: Sequence[str]) -> list[AggregateHead]:
        """The IRI, types and version of each of ``iris`` that is a registered aggregate."""
        if not iris:
            return []
        text = fill_terms(
            READ_HEADS,
            v.registry_terms(self._scope.registry),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            p_version=term(v.VERSION),
            members=join(term(URIRef(i)) for i in iris),
        )
        rows = await self._scope.rows(text)
        found: dict[str, tuple[set[str], str]] = {}
        for r in rows:
            types, _ = found.setdefault(str(r.m), (set(), str(r.version)))
            types.add(str(r.type))
        guard = self._scope.checking
        return [
            AggregateHead(head_iri=iri, head_types=sorted(types), head_version=version)
            for iri, (types, version) in sorted(found.items())
            if guard is None or guard.may_read(iri)
        ]

    async def graphs_with(
        self, predicate: URIRef, obj: URIRef | Literal | None = None
    ) -> dict[str, Graph]:
        """The stored triples of each registered aggregate whose root has ``predicate``."""
        text = fill_terms(
            READ_GRAPHS_WITH,
            v.registry_terms(self._scope.registry),
            aggregate=term(v.REGISTRY_KIND_IRIS[RegistryKind.AGGREGATE]),
            predicate=term(predicate),
            object=SparqlTerm("?any") if obj is None else term(obj),
        )
        guard = self._scope.checking
        graphs: dict[str, Graph] = {}
        for row in await self._scope.rows(text):
            if guard is None or guard.may_read(str(row.root)):
                graphs.setdefault(str(row.root), Graph()).add((row.s, row.p, row.o))
        return graphs

    async def matches(self, iri: str, class_iri: str, conditions: Sequence[Condition]) -> bool:
        """Whether the aggregate ``iri`` is of exactly the class ``class_iri`` and holds every condition."""
        return await self._scope.ask(
            MATCHES,
            graph=term(self._scope.graph(iri)),
            type=term(URIRef(class_iri)),
            patterns=condition_patterns("root", conditions),
            iri=term(URIRef(iri)),
        )

    async def find(self, cls: type[BaseModel], **equals: object) -> list[str]:
        """The IRIs of the tenant's aggregates of ``cls`` whose slots equal ``equals``."""
        plan = self._walk_plan(cls, (), equals, ListProjection.IRI)
        return [
            str(root) async for page in self._scope.catalogue.walk(plan) for root, _ in page.items
        ]

    async def find_graphs(
        self, cls: type[BaseModel], hidden: Iterable[str], /, **equals: object
    ) -> AsyncIterator[tuple[URIRef, Graph]]:
        """The aggregates of ``cls`` whose slots equal ``equals``, each as its root IRI and graph."""
        plan = self._walk_plan(cls, hidden, equals, ListProjection.GRAPH)
        async for page in self._scope.catalogue.walk(plan):
            for item in page.items:
                yield item

    def _walk_plan(
        self,
        cls: type[BaseModel],
        hidden: Iterable[str],
        equals: dict[str, object],
        projection: ListProjection,
    ) -> ListPlan:
        if self._listings is None:
            raise RuntimeError("find needs a session opened with listings, e.g. by the service kit")
        definition = self._listings.served_root(cls.__name__)
        request = ListRequest(filters=filters(equals) or None)
        return self._listings.plan(definition, request, hidden).replaced(projection=projection)

    async def named_file_keys(self, keys: Iterable[str]) -> set[str]:
        """The members of ``keys`` that some graph of the tenant database still names in ``rp:fileKey``."""
        wanted = [Literal(k) for k in keys]
        if not wanted:
            return set()
        text = fill(READ_NAMED_KEYS, p_file_key=term(v.FILE_KEY), keys=term_list(wanted))
        rows = await self._scope.rows(text)
        return {str(r.key) for r in rows}

    async def key_duplicates(self) -> list[KeyDuplicate]:
        """The key values two aggregates of the tenant or more hold now, for the keys of the session."""
        found: list[KeyDuplicate] = []
        for key in self._rules.keys:
            result = await self._scope.query(duplicates_query(key, self._scope.registry))
            found.extend(duplicates(key, result))
        return sorted(found, key=lambda d: (d.key_name, d.key_values, d.key_roots))
