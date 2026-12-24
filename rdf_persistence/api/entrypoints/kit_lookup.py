"""The kit's reads across aggregates: the lookup by text and the aggregates by slot value (split-the-api-kit D-2).

``ServiceKit`` keeps each public name as a delegate. The part reads the kit's public attributes at each call.
"""

from collections.abc import AsyncGenerator, Sequence
from typing import TYPE_CHECKING, cast

from pydantic import BaseModel
from rdflib import RDF

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    Authorised,
    LookupItem,
    LookupPage,
    SearchPage,
)
from rdf_persistence.api.services.lookup import DEFAULT_LIMIT, Lookups
from rdf_persistence.api.services.search import Searches
from rdf_persistence.iris.domain.layout import graph_iri

if TYPE_CHECKING:  # the kit builds this part, so it cannot be imported here at run time
    from rdf_persistence.api.entrypoints.kit import ServiceKit


class KitLookup:
    """The cross-aggregate reads a route makes through the kit; reads the kit at each call."""

    def __init__(self, kit: "ServiceKit") -> None:
        self._kit = kit

    @property
    def lookups(self) -> Lookups:
        """The lookup service over the kit's current rules (a test may swap them)."""
        kit = self._kit
        return Lookups(kit.view, kit.documents, kit.aggregates, kit.policy)

    async def lookup(
        self,
        tenant: str,
        caller: VerifiedCaller,
        text: str,
        types: Sequence[str] | None = None,
        limit: int = DEFAULT_LIMIT,
    ) -> LookupPage:
        """The aggregates of the tenant ``text`` finds across types, best match first, at most ``limit`` (D-14, D-17).

        ``tenant`` is the tenant's id in a path and ``caller`` the verified caller. ``types`` are the
        paths to look in (each with its family; none: every served path). The text matches an
        aggregate's IRI exactly, its labels and the slots marked for lookup by contained text, ignoring
        case; aggregates a ``read`` Prohibition hides from the caller are left out, and nothing is counted.

        Raises:
            NotFound: The tenant is not a tenant, or not visible to the caller.
            Forbidden: The caller may see the tenant but not read it.
            BadQuery: The text is empty or over 200 characters, ``limit`` is not between 1 and 200,
                or a type is no path the service serves.
        """
        kit = self._kit
        access = await kit.gate.tenant_access(caller, tenant, Action.READ)
        async with kit.checked_session(caller, access) as session:
            items = await kit.lookups.find(session.catalogue, caller, access, text, types, limit)
        return LookupPage(items=[LookupItem.model_validate(item) for item in items])

    @property
    def searches(self) -> Searches:
        """The search service over the kit's current rules (a test may swap them)."""
        kit = self._kit
        return Searches(kit.view, kit.lookups, kit.policy)

    async def search(  # noqa: PLR0913 -- the tenant, the caller, the text, the types and the three keyword options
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
        """The aggregates of the tenant holding every word of ``text``, best match first, a page of at most ``limit`` after ``offset`` (search D-6).

        ``tenant`` is the tenant's id in a path and ``caller`` the verified caller. ``types`` are the
        paths to look in (each with its family; none: every served path). The text is split on white
        space into at most 8 distinct words; each is contained, ignoring case, in some search slot of
        the aggregate, and with ``lang`` only values in that language (or a sub-tag) and untagged
        ones are read. Aggregates a ``read`` Prohibition hides from the caller are left out before
        paging, and nothing is counted: the page has ``next_offset`` when a further match follows.

        Raises:
            NotFound: The tenant is not a tenant, or not visible to the caller.
            Forbidden: The caller may see the tenant but not read it.
            BadQuery: The text is empty, white space only, over 200 characters or of more than 8
                distinct words; ``limit`` is not between 1 and 200; ``offset`` is below 0 or
                ``offset + limit`` is over 1,000; ``lang`` is no language tag; or a type is no path
                the service serves.
            DatabaseGone: The tenant database does not exist.
            StoreUnavailable: The store does not answer.
        """
        kit = self._kit
        access = await kit.gate.tenant_access(caller, tenant, Action.READ)
        async with kit.checked_session(caller, access) as session:
            items, next_offset = await self.searches.find(
                session.catalogue, caller, access, text, types, lang, limit, offset
            )
        return SearchPage(
            items=[LookupItem.model_validate(item) for item in items], next_offset=next_offset
        )

    async def aggregates_with[M: BaseModel](
        self, checked: Authorised, cls: type[M], **equals: object
    ) -> AsyncGenerator[M]:
        """The aggregates of ``cls`` (its family included) whose slots equal ``equals``, each as its
        most specific stored class (a ``cls`` or a subclass), in IRI order, for the caller of ``checked``: the public, stable read by slot value.

        ``equals`` takes the forms of ``Session.find``: a value, a list (all its items), a
        ``Contains``, ``None`` for absence, a dotted path through references. Each aggregate is
        decoded from its whole graph, so a subject another aggregate stores too stays in both.
        Aggregates a ``read`` Prohibition hides from the caller are left out. A protected slot the
        caller may not read is left out of each graph (``fine-grained-access``: the checked session's
        catalogue narrows the graphs).

        ``checked`` is the answer of ``require`` or ``require_principal``; ``read`` on the tenant is
        checked again here. Nothing is read until the iteration starts. A caller who stops early
        closes the generator with ``contextlib.aclosing``, which closes the read session before the
        ``async with`` exits.

        Raises:
            NotFound: The tenant is not active or the caller can see nothing of it.
            Forbidden: The caller may see the tenant but not read it.
            BadQuery: A name is not a slot of ``cls`` a listing may filter on, or a value is not a
                value of its slot (see ``Session.find``).
            ValueError: ``cls`` is not an aggregate root with a path.
        """
        kit = self._kit
        caller = kit.caller_of(checked)
        access = checked.caller_access
        kit.policy.decide(caller, access, access.tenant, Action.READ)
        hidden = kit.policy.visible_graphs(caller, access).hidden or []
        asked = kit.view.get_class(cls.__name__)
        async with kit.checked_session(caller, access) as session:
            async for root, graph in session.find_graphs(cls, hidden, **equals):
                stored = kit.documents.stored_class(asked, map(str, graph.objects(root, RDF.type)))
                found = cast(type[M], kit.models.named(stored.name))
                yield kit.mapper.from_graph(found, str(root), graph, graph_iri(str(root)))
