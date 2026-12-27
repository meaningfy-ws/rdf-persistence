"""One GraphQL request run for a caller (gated-sparql-graphql D-8): its bounds and its resolvers.

The client's document is untrusted: ``graphql_bounds`` checks it first. Then every aggregate in the answer, a root, a page item or a followed reference, is read
through the caller's checked session and counted. No HTTP here: the route maps the errors.
Imports ``graphql``, so it is imported only when GraphQL is on.
"""

import asyncio
import json
from inspect import isawaitable
from itertools import batched
from types import TracebackType
from typing import Any, NamedTuple

from graphql import (
    DocumentNode,
    ExecutionResult,
    GraphQLResolveInfo,
    GraphQLSchema,
    OperationDefinitionNode,
    OperationType,
    get_operation_ast,
)
from graphql import execute as run_document
from graphql.execution.values import get_variable_values
from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AggregateRead,
    GraphqlRequest,
)
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import GraphqlSettings
from rdf_persistence.api.entrypoints.graphql_bounds import checked_document
from rdf_persistence.api.entrypoints.graphql_mutations import WRITE, Write
from rdf_persistence.api.entrypoints.graphql_names import (
    CLASS_KEY,
    FOLLOWS,
    ID,
    JSON_KEY,
    VERSION_KEY,
)
from rdf_persistence.api.entrypoints.graphql_schema import query_fields
from rdf_persistence.api.entrypoints.graphql_where import pairs_of
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.surface_reads import (
    GraphsReader,
    VersionedDocumentApi,
    held_page_in,
    read_many_in,
)
from rdf_persistence.api.entrypoints.surface_writes import Written
from rdf_persistence.core.domain.exceptions import NotFound, PayloadTooLarge, QueryRefused
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListRequest
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.schema.services.schema_families import LIMIT

_DEFAULT_LIMIT: int = ListRequest.model_fields["limit"].default


# an aggregate read once in a request: the document served, with its version and its class's name
_Found = dict[str, Any]


class _RequestScope:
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
        tenant: str = "",  # its id in a path, for the writes
    ) -> None:
        self._kit, self._caller, self._access, self._session = kit, caller, access, session
        self._tenant = tenant
        self._max = kit.toolkit.graphql.max_aggregates
        self._reads = 0
        self._wanted: dict[str, None] = {}  # the IRIs fields wait for, in the order asked
        self._cache: dict[str, _Found | Exception] = {}
        self._origins: dict[str, TracebackType | None] = {}  # where each error was raised first
        self._lock = asyncio.Lock()
        self._roots = query_fields(list(kit.documents.aggregates.values()))

    def root(self, field: str, args: dict[str, Any]) -> Any:
        cls, is_page = self._roots[field]
        return self._page(cls, **args) if is_page else self._aggregate(cls, args["id"])

    async def write(self, write: Write, args: dict[str, Any]) -> dict[str, Any]:
        """One mutation, counted as a read before it writes; what it left is rendered, not read again.

        Under the lock, so no read runs beside it; what was read before is forgotten, also when the
        write fails, since a failed commit may be stored.
        """
        async with self._lock:
            if self._reads >= self._max:
                raise self._refusal()
            self._reads += 1
            try:
                written = await write(self._kit, self._caller, self._tenant, args)
            finally:
                self._cache.clear()
                self._origins.clear()
            return {ID: written} if isinstance(written, str) else await self._rendered(written)

    async def _rendered(self, written: Written) -> _Found:
        """What a write left stored, as a read of it answers: by its stored class (D-3)."""
        stored, graph, version = written.stored
        types = map(str, stored.objects(URIRef(written.iri), RDF.type))
        cls = self._kit.documents.rendered_class(types, written.cls)
        body = await self._kit.documents.render(stored, graph, cls, JSON)
        return {**json.loads(body), VERSION_KEY: version, CLASS_KEY: str(cls.name)}

    def changed(self, change: dict[str, Any]) -> Any:
        """The aggregate of an ``RpChange``; ``None``, with nothing read, for a removal (no version)
        and for an entity no served class holds."""
        name = change["class_name"]
        if change["version"] is None or name is None:
            return None
        family = self._kit.view.class_ancestors(name)
        served = self._kit.documents.aggregates.values()
        cls = next((c for c in served if c.name in family), None)
        return None if cls is None else self._aggregate(cls, change["id"])

    def followed(self, cls: ClassDefinition, value: Any) -> Any:
        """A reference's value: the aggregate at an IRI; an embedded object stands as it is."""
        return self._aggregate(cls, value) if isinstance(value, str) else value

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


def _resolve(source: Any, info: GraphQLResolveInfo[Any], **args: Any) -> Any:
    """Every field's resolver: a root field reads or writes, a served class's IRI is followed, the rest is the JSON's."""
    scope: _RequestScope = info.context
    if info.path.prev is None and source is None:  # a subscription's root has its event as source
        if info.parent_type is info.schema.mutation_type:
            return scope.write(info.parent_type.fields[info.field_name].extensions[WRITE], args)
        return scope.root(info.field_name, args)
    extensions = info.parent_type.fields[info.field_name].extensions
    value = source.get(extensions.get(JSON_KEY, info.field_name))
    target = extensions.get(FOLLOWS)
    if target is None or value is None:
        return value
    if isinstance(value, list):
        return [scope.followed(target, item) for item in value]
    return scope.followed(target, value)


class Operation(NamedTuple):
    """A subscription to run: its document, already checked against ``schema``, and its request."""

    schema: GraphQLSchema
    document: DocumentNode
    request: GraphqlRequest


def _bound_variables(
    asked: OperationDefinitionNode | None, request: GraphqlRequest, settings: GraphqlSettings
) -> None:
    """A write setting lets the body be large for a mutation's document only (D-69)."""
    if asked is None or asked.operation is OperationType.MUTATION:
        return  # no operation found: graphql-core refuses it and reads nothing
    if not (settings.allow_writes or settings.allow_deletes):
        return  # the body is already bounded by ``max_query_bytes``
    sent = json.dumps(request.variables, ensure_ascii=False, separators=(",", ":"))
    if request.variables and len(sent.encode()) > settings.max_query_bytes:
        raise PayloadTooLarge(
            f"the variables of a query or subscription hold at most {settings.max_query_bytes} bytes"
        )


async def execute(
    kit: ServiceKit,
    schema: GraphQLSchema,
    caller: VerifiedCaller,
    tenant: str,
    request: GraphqlRequest,
) -> ExecutionResult | Operation:
    """The answer to ``request`` for ``caller`` on the tenant whose id in a path is ``tenant``.

    A subscription is not run: once checked it is returned as an ``Operation``, for its messages.
    A refused document answers ``errors`` and no data. A resolver's error is in ``errors`` with the
    toolkit's (or an unexpected) exception as its ``original_error``; its field is null.

    Raises:
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller, or its agent, may read nothing in the tenant.
        PayloadTooLarge: With a write setting on, a query or a subscription has more than
            ``max_query_bytes`` of ``variables``.
    """
    access = await kit.gate.entry(caller, tenant)
    settings = kit.toolkit.graphql
    document, errors = checked_document(schema, request, settings)
    if document is None or errors:
        return ExecutionResult(None, errors)
    asked = get_operation_ast(document, request.operationName)
    _bound_variables(asked, request, settings)
    if asked is not None and asked.operation is OperationType.SUBSCRIPTION:
        # graphql-core would refuse them for each message; a query gets its refusal from its one run
        values = get_variable_values(
            schema, asked.variable_definitions or (), request.variables or {}, max_errors=50
        )
        if isinstance(values, list):
            return ExecutionResult(None, values)
        return Operation(schema, document, request)
    async with kit.checked_session(caller, access) as session:
        result = run_document(
            schema,
            document,
            context_value=_RequestScope(kit, caller, access, session, tenant),
            variable_values=request.variables,
            operation_name=request.operationName,
            field_resolver=_resolve,
        )
        return await result if isawaitable(result) else result
