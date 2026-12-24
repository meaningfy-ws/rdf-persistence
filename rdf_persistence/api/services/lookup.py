"""The lookup across types by text (catalogue-port D-14, D-17, D-18).

``Lookups`` turns a text into a ``LookupPlan`` (the IRIs the text may stand for, the slots to read in the
served classes in scope, the graphs the caller may not read), asks the Catalogue for the roots in rank
order, then reads their labels in one more summary read, so that a label is shown as a summary shows it.
"""

from collections.abc import Sequence
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import RDF, Graph, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import BadQuery, NotFound
from rdf_persistence.core.domain.sparql import is_absolute_iri
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    ListPlan,
    ListProjection,
    LookupKind,
    LookupPlan,
    LookupRow,
)
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_families import family
from rdf_persistence.schema.services.schema_slots import label_slots
from rdf_persistence.schema.services.served_structure import lookup_slots

# The longest text a lookup takes, and the page it answers when no limit is asked.
MAX_TEXT = 200
DEFAULT_LIMIT = 20


class Lookups:
    """The lookup of one service: its schema, its documents, its aggregates' IRIs and its access rules."""

    def __init__(
        self, view: SchemaView, documents: Documents, aggregates: Aggregates, policy: AccessPolicy
    ) -> None:
        self._view = view
        self._documents = documents
        self._aggregates = aggregates
        self._policy = policy

    def scope(self, types: Sequence[str] | None) -> dict[str, ClassDefinition]:
        """The served classes the lookup covers by the path they are served at: those of ``types`` (paths), all when none.

        Raises:
            BadQuery: A type is no path the service serves.
        """
        served = self._documents.aggregates
        if types is None:
            return dict(served)
        unknown = next((name for name in types if name not in served), None)
        if unknown is not None:
            raise BadQuery(f"type: {unknown!r} is not a path this service serves")
        return {name: served[name] for name in types}

    def candidates(self, tenant: str, text: str, scope: dict[str, ClassDefinition]) -> list[str]:
        """The IRIs ``text`` may stand for: itself when absolute, its expansion when compact, and the IRI of the aggregate it names at each path of ``scope``."""
        found = [iri for iri in (text, self._documents.expand_iri(text)) if is_absolute_iri(iri)]
        for rp_path in scope:
            try:
                found.append(self._aggregates.iri_of(tenant, rp_path, text))
            except NotFound:  # not an id the IRI policy mints
                continue
        return list(dict.fromkeys(found))

    def classes(self, scope: dict[str, ClassDefinition]) -> list[ClassDefinition]:
        """The concrete classes of the families of ``scope``, each once."""
        found = {
            kind.name: kind
            for cls in scope.values()
            for kind in family(self._view, cls.name, concrete=True)
        }
        return list(found.values())

    def _rows(
        self, caller: VerifiedCaller, access: CallerAccess, classes: list[ClassDefinition]
    ) -> list[LookupRow]:
        """The slots to read in each class: its label slots, then its marked ones, as far as the caller may read them (D-18)."""
        rows: list[LookupRow] = []
        for cls in classes:
            readable = self._policy.readable_slots(caller, access, cls)
            labels = {slot.name for slot in label_slots(self._view, cls)}
            for slot in lookup_slots(self._view, cls):
                if readable is not None and json_name(slot) not in readable:
                    continue
                rows.append(
                    LookupRow(
                        class_iri=self._iri(cls),
                        row_predicate=str(self._view.get_uri(slot, expand=True)),
                        row_kind=LookupKind.LABEL if slot.name in labels else LookupKind.MARKED,
                    )
                )
        return rows

    def _iri(self, cls: ClassDefinition) -> str:
        return str(self._view.get_uri(cls, expand=True))

    def plan(
        self,
        caller: VerifiedCaller,
        access: CallerAccess,
        text: str,
        scope: dict[str, ClassDefinition],
        limit: int,
    ) -> LookupPlan:
        """The plan that finds ``text`` among the classes of ``scope`` for the caller."""
        classes = self.classes(scope)
        return LookupPlan(
            lookup_text=text,
            types=[self._iri(cls) for cls in classes],
            candidates=self.candidates(access.tenant, text, scope),
            rows=self._rows(caller, access, classes),
            hidden_graphs=self._policy.visible_graphs(caller, access).hidden or [],
            limit=limit,
        )

    async def find(  # noqa: PLR0913 -- the Catalogue, the caller and its access, the text, the types and the limit
        self,
        catalogue: Catalogue,
        caller: VerifiedCaller,
        access: CallerAccess,
        text: str,
        types: Sequence[str] | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        """The aggregates ``text`` finds among ``types`` (paths; all when none), best match first, at most ``limit``.

        An item is a summary's keys, ``iri``, ``type``, ``rp_path``, ``id`` and ``label`` (D-7), as
        the generated ``LookupItem`` holds them.

        Raises:
            BadQuery: The text is empty or over ``MAX_TEXT`` characters, ``limit`` is not between 1
                and the largest page, or a type is no path the service serves.
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        if not 1 <= len(text) <= MAX_TEXT or not 1 <= limit <= PAGE:
            raise BadQuery(f"text is 1 to {MAX_TEXT} characters and limit is between 1 and {PAGE}")
        scope = self.scope(types)
        plan = self.plan(caller, access, text, scope, limit)
        roots = await catalogue.lookup(plan)
        if not roots:
            return []
        return await self.labelled(
            catalogue, caller, access, plan.types, plan.hidden_graphs, scope, roots
        )

    async def labelled(  # noqa: PLR0913 -- the Catalogue, the caller and its access, the types, the hidden graphs, the scope and the hits
        self,
        catalogue: Catalogue,
        caller: VerifiedCaller,
        access: CallerAccess,
        types: list[str] | None,
        hidden: list[str] | None,
        scope: dict[str, ClassDefinition],
        roots: list[URIRef],
    ) -> list[dict[str, Any]]:
        """The items of ``roots``, in their order, each with the label a summary shows (D-17).

        One summary read of the label slots; a hit gone since the first read is left out, one
        relabelled shows its current label.
        """
        seam = _Seam(self._policy, caller, access)
        page = await catalogue.page(self._label_plan(types, hidden, scope, roots, seam))
        graphs = dict(page.items)
        found: dict[str, dict[str, Any]] = {}
        for served, items in self._by_class([(r, graphs[r]) for r in roots if r in graphs]):
            shown = await self._documents.summaries(items, served, fields=[], readable=seam(served))
            found.update({item["iri"]: item for item in shown})
        return [found[str(root)] for root in roots if str(root) in found]

    def _label_plan(
        self,
        types: list[str] | None,
        hidden: list[str] | None,
        scope: dict[str, ClassDefinition],
        roots: list[URIRef],
        seam: "_Seam",
    ) -> ListPlan:
        """The summary read of the hits: the classes in scope, the hits as ``iris``, the label slots of each class in scope as the summary predicates."""
        predicates = [
            p
            for cls in scope.values()
            for p in self._documents.summary_predicates(cls, [], seam(cls))
        ]
        targets = sorted(types or [])
        return ListPlan(
            target=targets[0],
            targets=targets,
            limit=len(roots),
            offset=0,
            hidden_graphs=hidden,
            iris=[str(root) for root in roots],
            projection=ListProjection.SUMMARY,
            summary_predicates=list(dict.fromkeys(predicates)),
        )

    def _by_class(
        self, items: list[tuple[URIRef, Graph]]
    ) -> list[tuple[ClassDefinition, list[tuple[URIRef, Graph]]]]:
        """``items`` grouped by the served class their types name (a summary is framed once for one class)."""
        groups: dict[str, tuple[ClassDefinition, list[tuple[URIRef, Graph]]]] = {}
        for root, graph in items:
            served = self._documents.served_class(
                str(kind) for kind in graph.objects(root, RDF.type)
            )
            groups.setdefault(served.name, (served, []))[1].append((root, graph))
        return list(groups.values())


class _Seam:
    """The slots the caller may read in a class, asked of ``AccessPolicy.readable_slots`` once for each class (D-18)."""

    def __init__(self, policy: AccessPolicy, caller: VerifiedCaller, access: CallerAccess) -> None:
        self._policy, self._caller, self._access = policy, caller, access
        self._answers: dict[str, frozenset[str] | None] = {}

    def __call__(self, cls: ClassDefinition) -> frozenset[str] | None:
        if cls.name not in self._answers:
            self._answers[cls.name] = self._policy.readable_slots(self._caller, self._access, cls)
        return self._answers[cls.name]
