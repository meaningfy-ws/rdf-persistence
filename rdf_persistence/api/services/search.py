"""The search across types by the words of a text (search D-5).

``Searches`` checks a text and its page, builds the ``SearchPlan`` (the words, the slots to read in
the served classes in scope, the graphs the caller may not read), asks the Catalogue for the roots in
rank order, then has ``Lookups`` read their labels, so that a label is shown as a summary shows it.
"""

import re
from collections.abc import Sequence
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.api.services.lookup import DEFAULT_LIMIT, MAX_TEXT, Lookups
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.catalogue import Catalogue
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    LookupKind,
    LookupRow,
    SearchPlan,
)
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_slots import label_slots
from rdf_persistence.schema.services.served_structure import search_slots

__all__ = [
    "DEFAULT_LIMIT",
    "LANG_TAG",
    "MAX_TEXT",
    "MAX_WORDS",
    "SEARCH_WINDOW",
    "Searches",
    "words",
]

# The most distinct words a search takes, and how far into the answer a page may reach.
MAX_WORDS = 8
SEARCH_WINDOW = 1000
LANG_TAG = re.compile(r"[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*")


def words(text: str) -> list[str]:
    """The distinct words of ``text`` (split on white space, distinct ignoring case), first spelling kept, in text order."""
    distinct: dict[str, str] = {}
    for word in text.split():
        distinct.setdefault(word.lower(), word)
    return list(distinct.values())


class Searches:
    """The search of one service: its schema, its lookup (the labels of the hits) and its access rules."""

    def __init__(self, view: SchemaView, lookups: Lookups, policy: AccessPolicy) -> None:
        self._view = view
        self._lookups = lookups
        self._policy = policy

    async def find(  # noqa: PLR0913 -- the Catalogue, the caller and its access, the text, the types, the language and the page
        self,
        catalogue: Catalogue,
        caller: VerifiedCaller,
        access: CallerAccess,
        text: str,
        types: Sequence[str] | None,
        lang: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int | None]:
        """The aggregates holding every word of ``text`` among ``types`` (paths; all when none), best first.

        An item is a summary's keys, ``iri``, ``type``, ``rp_path``, ``id`` and ``label``, as a
        lookup's. The second value is the offset of the next page, ``None`` on the last.

        Raises:
            BadQuery: The text is empty, only white space or over ``MAX_TEXT`` characters, holds
                more than ``MAX_WORDS`` distinct words; ``limit`` is not between 1 and the largest
                page; ``offset`` is below 0 or ``offset + limit`` over ``SEARCH_WINDOW``; ``lang``
                is no language tag; or a type is no path the service serves.
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        found = words(text)
        self._check(text, found, lang, limit, offset)
        scope = self._lookups.scope(types)
        classes = self._lookups.classes(scope)
        plan = SearchPlan(
            search_words=found,
            types=[self._iri(cls) for cls in classes],
            rows=self._rows(caller, access, classes),
            search_language=lang,
            hidden_graphs=self._policy.visible_graphs(caller, access).hidden or [],
            limit=limit,
            offset=offset,
        )
        hits = await catalogue.search(plan)
        if not hits.hit_roots:
            return [], None
        items = await self._lookups.labelled(
            catalogue,
            caller,
            access,
            plan.types,
            plan.hidden_graphs,
            scope,
            [URIRef(root) for root in hits.hit_roots],
        )
        following = offset + limit
        return items, following if hits.has_more and following < SEARCH_WINDOW else None

    @staticmethod
    def _check(text: str, found: list[str], lang: str | None, limit: int, offset: int) -> None:
        if not 1 <= len(text) <= MAX_TEXT or not found:
            raise BadQuery(f"text is 1 to {MAX_TEXT} characters and not only white space")
        if len(found) > MAX_WORDS:
            raise BadQuery(f"text holds at most {MAX_WORDS} distinct words")
        if not 1 <= limit <= PAGE:
            raise BadQuery(f"limit is between 1 and {PAGE}")
        if offset < 0 or offset + limit > SEARCH_WINDOW:
            raise BadQuery(f"offset is 0 or more and offset + limit at most {SEARCH_WINDOW}")
        if lang is not None and not LANG_TAG.fullmatch(lang):
            raise BadQuery("lang is a language tag such as en or en-GB")

    def _iri(self, cls: ClassDefinition) -> str:
        return str(self._view.get_uri(cls, expand=True))

    def _rows(
        self, caller: VerifiedCaller, access: CallerAccess, classes: list[ClassDefinition]
    ) -> list[LookupRow]:
        """The slots to read in each class: its label slots, then its marked ones, as far as the caller may read them."""
        rows: list[LookupRow] = []
        for cls in classes:
            readable = self._policy.readable_slots(caller, access, cls)
            labels = {slot.name for slot in label_slots(self._view, cls)}
            for slot in search_slots(self._view, cls):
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
