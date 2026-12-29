"""The scope of one GraphQL request (graphql-rest-coverage D-1): every read and write it makes.

Every aggregate in the answer is read through the caller's checked session and counted.
"""

import asyncio
from collections.abc import Awaitable, Callable
from functools import cached_property
from itertools import batched
from types import TracebackType
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.exceptions import AppliedUnread
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import AggregateRead
from rdf_persistence.api.entrypoints.graphql_answers import Applied
from rdf_persistence.api.entrypoints.graphql_collaboration import COMMENT_KEYS
from rdf_persistence.api.entrypoints.graphql_mutations import Write
from rdf_persistence.api.entrypoints.graphql_names import (
    ALLOWED_ACTIONS,
    CLASS_KEY,
    CONTENT_KEY,
    HELD_ROLES,
    ID,
    VERSION_KEY,
)
from rdf_persistence.api.entrypoints.graphql_schema import query_fields
from rdf_persistence.api.entrypoints.graphql_where import pairs_of
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.problem_kinds import kind_of
from rdf_persistence.api.entrypoints.route_checks import NOTHING_DECLINED, mounts_file_routes
from rdf_persistence.api.entrypoints.surface_reads import (
    GraphsReader,
    VersionedDocumentApi,
    held_page_in,
    read_many_in,
    read_of,
)
from rdf_persistence.api.entrypoints.surface_writes import Written
from rdf_persistence.collaboration.services.referrer_naming import classes_by_iri, located
from rdf_persistence.core.domain.exceptions import NotFound, QueryRefused
from rdf_persistence.core.services.artifacts import CONTEXT_FILE
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListRequest
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.schema.services.schema_families import LIMIT
from rdf_persistence.schema.services.schema_roots import stored_file_class
from rdf_persistence.schema.services.specificity import family_root

_DEFAULT_LIMIT: int = ListRequest.model_fields["limit"].default


# an aggregate read once in a request: the document served, with its version and its class's name
_Found = dict[str, Any]


class RequestScope:
    """The state of one request: what it has read, and how many aggregates.

    graphql-core resolves sibling fields concurrently: the references they follow are read together
    (#1251), and one lock makes the reads one after another, so an aggregate is read once and the
    count holds before the store is asked. A read by IRI joins the ones before it, so it may count
    before a page asked earlier.
    """

    def __init__(
        self,
        kit: ServiceKit,
        caller: VerifiedCaller,
        access: CallerAccess,
        session: GraphsReader,
        tenant: str = "",  # its id in a path, for the writes and a file's address
    ) -> None:
        self._kit, self._caller, self._access, self._session = kit, caller, access, session
        self._tenant = tenant
        self._max = kit.toolkit.graphql.max_aggregates
        self._reads = 0
        self._wanted: dict[str, None] = {}  # the IRIs fields wait for, in the order asked
        self._cache: dict[str, _Found | Exception] = {}
        self._origins: dict[str, TracebackType | None] = {}  # where each error was raised first
        self._held: dict[str, dict[str, list[str]]] = {}  # the caller's rights, by IRI
        self._lock = asyncio.Lock()
        self.applied: Applied = {}  # what each mutation left, by its key
        self._roots = query_fields(list(kit.documents.aggregates.values()))

    def root(self, field: str, args: dict[str, Any]) -> Any:
        cls, is_page = self._roots[field]
        return self._page(cls, **args) if is_page else self._aggregate(cls, args["id"])

    async def write(self, write: Write, args: dict[str, Any], key: str) -> dict[str, Any]:
        """The mutation at ``key``, counted as a read before it writes; what it left is rendered, not read again.

        Under the lock, so no read runs beside it; what was read before is forgotten, also when the
        write fails, since a failed commit may be stored. It is applied from then on, rendered or not.
        """
        async with self._lock:
            self._count_one()
            try:
                written = await write(self._kit, self._caller, self._tenant, args)
            except AppliedUnread as unread:  # of no kind, so logged as internal with its cause
                left = self.applied[key] = {ID: unread.iri, VERSION_KEY: unread.version}
                self._note_class(left, unread.cls)
                raise
            finally:
                self._cache.clear()
                self._origins.clear()
                self._held.clear()
            if isinstance(written, str):
                return self.applied.setdefault(key, {ID: written})
            if isinstance(written, dict):  # a comment, already as REST answers it (D-75)
                self.applied[key] = {name: written[name] for name in COMMENT_KEYS}
                return written
            left = self.applied[key] = {ID: written.iri, VERSION_KEY: written.stored[2]}
            try:
                return await self._rendered(written, left)
            except Exception as error:
                if kind_of(error) is None:
                    raise  # answered and logged as internal already; a refusal's kind is not
                raise RuntimeError("the answer of an applied mutation failed") from error

    async def _rendered(self, written: Written, left: dict[str, str]) -> _Found:
        """What a write left stored, as a read of it answers: by its stored class (D-3), noted in ``left``."""
        types = map(str, written.stored[0].objects(URIRef(written.iri), RDF.type))
        cls = self._kit.documents.rendered_class(types, written.cls)
        self._note_class(left, cls)
        # no actions: a query asks them by field, through ``held``
        found = (await read_of(self._kit, written.iri, written.stored, cls, [])).document
        left[ID] = found[ID]  # as the answer writes it
        return {**found, **left}

    def _note_class(self, left: dict[str, str], cls: ClassDefinition) -> None:
        """Note in ``left`` the class, and the address of a file's content: a cut answer cannot build it."""
        left[CLASS_KEY] = str(cls.name)
        view = self._kit.view
        root = family_root(view, cls.name)  # the class whose routes serve it
        # the scope is not told what is declined: a declined class has no field that reads the address
        if root and mounts_file_routes(view, root, NOTHING_DECLINED, stored_file_class(view)):
            left[CONTENT_KEY] = self.content_url(left)

    def content_url(self, found: _Found) -> str:
        """Where REST serves the content of the file ``found`` (D-6); the address gives no access by itself."""
        kit, iri = self._kit, self._kit.documents.expand_iri(found[ID])
        address = located(kit.view, kit.iris, found[CLASS_KEY], iri)
        assert address is not None, "a session holds only aggregates, and each is of a served class"
        root = kit.context_url.removesuffix(CONTEXT_FILE)
        return f"{root}{'/'.join((kit.settings.tenant_segment, self._tenant, *address))}/content"

    def changed(self, change: dict[str, Any]) -> Any:
        """The aggregate of an ``RpChange``; ``None``, with nothing read, for a removal (no version)
        and for an entity no served class holds."""
        name = change["class_name"]
        if change["version"] is None or name is None:
            return None
        return self.aggregate_at(change["id"], name)

    async def run[T](
        self,
        read: Callable[[ServiceKit, VerifiedCaller, str, dict[str, Any]], Awaitable[T]],
        args: dict[str, Any],
    ) -> T:
        """What ``read``, one toolkit read, answers: counted as a read, and not called past the budget.

        ``read`` awaits no method of this scope: each takes the lock ``run`` holds, and would wait forever.
        """
        async with self._lock:
            self._count_one()
            return await read(self._kit, self._caller, self._tenant, args)

    async def aggregate_at(self, iri: str, class_name: str) -> _Found | None:
        """The aggregate ``iri`` of the class an item names, by name or class IRI; counted as a read.

        ``None``, with nothing read, for a class the model does not have or no served class holds.
        Never awaited inside a ``run`` call: both take the one lock.
        """
        view = self._kit.view
        name = class_name if class_name in view.all_classes() else self._names.get(class_name)
        if name is None:
            return None
        family = view.class_ancestors(name)
        served = self._kit.documents.aggregates.values()
        cls = next((c for c in served if c.name in family), None)
        return None if cls is None else await self._aggregate(cls, iri)

    @cached_property
    def _names(self) -> dict[str, str]:
        """The name of each class by its IRI, built once: a page's items each ask."""
        return classes_by_iri(self._kit.view)

    def followed(self, cls: ClassDefinition, value: Any) -> Any:
        """A reference's value: the aggregate at an IRI; an embedded object stands as it is."""
        return self._aggregate(cls, value) if isinstance(value, str) else value

    async def held(self, found: _Found) -> dict[str, list[str]]:
        """What the caller may do on the aggregate ``found``, by field, as REST's two headers say it (D-5).

        Asked once per aggregate and counted as a read: a role held as an assignee reads the store.
        """
        iri = self._kit.documents.expand_iri(found[ID])
        async with self._lock:
            if iri not in self._held:
                self._count_one()
                actions, roles = await self._kit.guard(self._caller, self._access).held(iri)
                names = [action.value for action in actions]
                self._held[iri] = {ALLOWED_ACTIONS: names, HELD_ROLES: sorted(roles)}
            return self._held[iri]

    def _count_one(self) -> None:
        if self._reads >= self._max:
            raise self._refusal()
        self._reads += 1

    def _refusal(self) -> QueryRefused:
        return QueryRefused(f"the request reads more than {self._max} aggregates")

    async def _read_wanted(self) -> None:
        """Read what the fields wait for, up to ``max_aggregates``; the rest gets the refusal."""
        wanted = [iri for iri in self._wanted if iri not in self._cache]
        self._wanted.clear()
        left = self._max - self._reads
        self._cache.update((iri, self._refusal()) for iri in wanted[left:])
        for iris in batched(wanted[:left], PAGE):
            self._reads += len(iris)  # a refused read counts too
            found: dict[str, AggregateRead | Exception]
            try:
                found = await read_many_in(
                    self._kit, self._session, self._caller, self._access, iris
                )
            except Exception as error:  # noqa: BLE001 -- the error of every field that waits for it
                found = dict.fromkeys(iris, error)
            for iri, read in found.items():
                if isinstance(read, Exception):
                    self._cache[iri], self._origins[iri] = read, read.__traceback__
                else:
                    added = {VERSION_KEY: read.version, CLASS_KEY: read.class_name}
                    self._cache[iri] = {**read.document, **added}

    async def _aggregate(self, cls: ClassDefinition, text: str) -> dict[str, Any]:
        iri = self._kit.documents.expand_iri(text)
        self._wanted[iri] = None
        await asyncio.sleep(0)  # the sibling fields add theirs, and all are read together
        async with self._lock:
            if iri not in self._cache:
                await self._read_wanted()
            found = self._cache[iri]
        if isinstance(found, Exception):
            # many fields raise one error: from its origin, or its traceback grows with each of them
            raise found.with_traceback(self._origins.get(iri))
        if cls.name not in self._kit.view.class_ancestors(found[CLASS_KEY]):
            raise NotFound(f"no {cls.name} {text}")
        return found

    async def _page(
        self, cls: ClassDefinition, limit: int | None = None, **arguments: Any
    ) -> dict[str, Any]:
        pairs = pairs_of(arguments)
        limit = _DEFAULT_LIMIT if limit is None else limit
        await asyncio.sleep(0)  # as ``_aggregate``: a page counts after the reads asked before it
        async with self._lock:
            if (left := self._max - self._reads) <= 0:
                raise self._refusal()
            # a limit over a page goes on as sent: the listing refuses it
            pairs.append((LIMIT, str(limit if limit > PAGE else min(limit, left))))
            page = await held_page_in(
                self._kit, self._caller, self._access, cls, pairs, VersionedDocumentApi
            )
            items = await self._kept(page.items)
        return {**page.model_dump(exclude={"items"}), "items": items}

    async def _kept(self, items: list[Any]) -> list[dict[str, Any]]:
        """The page's documents, each with its class, counted and kept for references to them."""
        self._reads += len(items)
        iris = [self._kit.documents.expand_iri(item["id"]) for item in items]
        heads = {head.head_iri: head for head in await self._session.heads(iris)}
        kept = []
        for iri, item in zip(iris, items, strict=True):
            if (head := heads.get(iri)) is None:
                continue  # deleted since the listing read it (INV-3)
            cls = self._kit.documents.rendered_class(head.head_types)
            document = {**item, CLASS_KEY: str(cls.name)}
            self._cache[iri] = document
            kept.append(document)
        return kept
