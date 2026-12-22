"""One GraphQL request run for a caller (gated-sparql-graphql D-8): its bounds and its resolvers.

The client's document is untrusted. It is bounded (depth, root fields) before the schema's rules
walk it, and every aggregate in the answer, a root, a page item or a followed reference, is read
through the caller's checked session and counted. No HTTP here: the route maps the errors.
Imports ``graphql``, so it is imported only when GraphQL is on.
"""

import asyncio
from functools import partial
from inspect import isawaitable
from typing import Any, cast

from graphql import (
    DocumentNode,
    ExecutionResult,
    FieldNode,
    FragmentDefinitionNode,
    FragmentSpreadNode,
    GraphQLError,
    GraphQLResolveInfo,
    GraphQLSchema,
    InlineFragmentNode,
    OperationDefinitionNode,
    SelectionSetNode,
    ValidationContext,
    ValidationRule,
    get_named_type,
    parse,
    validate,
)
from graphql import execute as run_document
from linkml_runtime.linkml_model.meta import ClassDefinition

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import GraphqlSettings
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.surface_reads import AggregateReader, page_in, read_in
from rdf_persistence.core.domain.exceptions import (
    BadQuery,
    NotFound,
    PersistenceError,
    QueryRefused,
)
from rdf_persistence.persistence.services.generated.rp_persistence_services import ListRequest
from rdf_persistence.persistence.services.list_parameters import CURSOR, FIELDS
from rdf_persistence.persistence.services.list_request import PAGE
from rdf_persistence.schema.services.schema_families import LIMIT, OFFSET

# How deep ``__schema`` and ``__type`` may nest: the standard introspection query needs no more.
INTROSPECTION_DEPTH = 15
_DEFAULT_LIMIT: int = ListRequest.model_fields["limit"].default
# REST's parameters a filter may not smuggle in: the page's own, and those no GraphQL page serves.
_NOT_IN_FILTER = frozenset({FIELDS, CURSOR, LIMIT, OFFSET})


class _Shape:
    """What a selection set asks: its field depth, its introspection depth and its root fields."""

    __slots__ = ("data", "introspection", "roots")

    def __init__(self, data: int = 0, introspection: int = 0, roots: int = 0) -> None:
        self.data, self.introspection, self.roots = data, introspection, roots


def _field_shape(name: str, below: _Shape) -> _Shape:
    """A field over ``below``; a ``__`` field and what it selects count as introspection only."""
    if name.startswith("__"):
        return _Shape(0, 1 + max(below.data, below.introspection), 1)
    return _Shape(1 + below.data, below.introspection and 1 + below.introspection, 1)


class _Bounds(ValidationRule):
    """Refuses an operation nested too deep or asking too many root fields, aliases included.

    Each fragment is measured once, so a fan-out costs no more than its text; a fragment met while
    it is being measured adds nothing (the cycle is reported by graphql-core's own rule).
    """

    def __init__(self, context: ValidationContext, settings: GraphqlSettings) -> None:
        super().__init__(context)
        self._settings = settings
        self._fragments: dict[str, _Shape] = {}

    def enter_operation_definition(self, node: OperationDefinitionNode, *_: object) -> None:
        shape = self._measure(node.selection_set)
        for passed, said in (
            (shape.data > self._settings.max_depth, self._too_deep),
            (shape.introspection > INTROSPECTION_DEPTH, self._too_introspective),
            (shape.roots > self._settings.max_root_fields, self._too_wide),
        ):
            if passed:
                self.report_error(GraphQLError(said(), node))

    def _too_deep(self) -> str:
        return f"the query nests deeper than {self._settings.max_depth}"

    def _too_introspective(self) -> str:
        return f"the introspection nests deeper than {INTROSPECTION_DEPTH}"

    def _too_wide(self) -> str:
        return f"the query asks more than {self._settings.max_root_fields} root fields"

    def _measure(self, selections: SelectionSetNode | None) -> _Shape:
        data = introspection = roots = 0
        for node in selections.selections if selections else ():
            if isinstance(node, FieldNode):
                shape = _field_shape(node.name.value, self._measure(node.selection_set))
            elif isinstance(node, InlineFragmentNode):
                shape = self._measure(node.selection_set)
            else:
                assert isinstance(node, FragmentSpreadNode)
                shape = self._fragment(node.name.value)
            data = max(data, shape.data)
            introspection = max(introspection, shape.introspection)
            # capped: a fan-out's count doubles with each fragment
            roots = min(roots + shape.roots, self._settings.max_root_fields + 1)
        return _Shape(data, introspection, roots)

    def _fragment(self, name: str) -> _Shape:
        if name not in self._fragments:
            self._fragments[name] = _Shape()
            found: FragmentDefinitionNode | None = self.context.get_fragment(name)
            if found is not None:
                self._fragments[name] = self._measure(found.selection_set)
        return self._fragments[name]


# an aggregate read once in a request: its class's name and the document served
_Found = tuple[str, dict[str, Any]]


class _RequestScope:
    """The state of one request: what it has read, and how many aggregates.

    graphql-core resolves sibling fields concurrently: one lock makes the reads one after another,
    so an aggregate is read once and the count holds before the store is asked.
    """

    def __init__(
        self,
        kit: ServiceKit,
        caller: VerifiedCaller,
        access: CallerAccess,
        session: AggregateReader,
    ) -> None:
        self._kit, self._caller, self._access, self._session = kit, caller, access, session
        self._max = kit.toolkit.graphql.max_aggregates
        self._reads = 0
        self._cache: dict[str, _Found | PersistenceError] = {}
        self._lock = asyncio.Lock()
        self.served = {str(cls.name): cls for cls in kit.documents.aggregates.values()}
        self._roots = {
            field: (cls, field.endswith("Page"))
            for name, cls in self.served.items()
            for field in (name[0].lower() + name[1:], f"{name[0].lower()}{name[1:]}Page")
        }

    def root(self, field: str, args: dict[str, Any]) -> Any:
        cls, is_page = self._roots[field]
        return self._page(cls, **args) if is_page else self._aggregate(cls, args["id"])

    def followed(self, cls: ClassDefinition, value: Any) -> Any:
        """A reference's value: the aggregate at an IRI; an embedded object stands as it is."""
        return self._aggregate(cls, value) if isinstance(value, str) else value

    def _refusal(self) -> QueryRefused:
        return QueryRefused(f"the request reads more than {self._max} aggregates")

    async def _read(self, iri: str) -> _Found | PersistenceError:
        try:
            read = await read_in(self._kit, self._session, self._caller, self._access, iri)
        except PersistenceError as error:
            return error
        return read.class_name, {**read.document, "version": read.version}

    async def _aggregate(self, cls: ClassDefinition, text: str) -> dict[str, Any]:
        iri = self._kit.documents.expand_iri(text)
        async with self._lock:
            if iri not in self._cache:
                if self._reads >= self._max:
                    raise self._refusal()
                self._reads += 1  # a refused read asked the store too
                self._cache[iri] = await self._read(iri)
            found = self._cache[iri]
        if isinstance(found, PersistenceError):
            raise found
        class_name, document = found
        if cls.name not in self._kit.view.class_ancestors(class_name):
            raise NotFound(f"no {cls.name} {text}")
        return document

    async def _page(
        self,
        cls: ClassDefinition,
        filter: list[dict[str, str]] | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any]:
        pairs = [(f["name"], f["value"]) for f in filter or []]
        if smuggled := sorted({name for name, _ in pairs} & _NOT_IN_FILTER):
            raise BadQuery(f"filter does not take {', '.join(smuggled)}")
        limit = _DEFAULT_LIMIT if limit is None else limit
        if limit > PAGE:
            raise BadQuery(f"limit is at most {PAGE}")
        async with self._lock:
            if (left := self._max - self._reads) <= 0:
                raise self._refusal()
            pairs += [(LIMIT, str(min(limit, left))), (OFFSET, str(offset or 0))]
            page = await page_in(self._kit, self._caller, self._access, cls, pairs)
            items = await self._kept(page.items or [])
        return {"items": items, "total": page.total, "limit": page.limit, "offset": page.offset}

    async def _kept(self, items: list[Any]) -> list[dict[str, Any]]:
        """The page's documents with their versions, counted and kept for references to them."""
        self._reads += len(items)
        iris = [self._kit.documents.expand_iri(item["id"]) for item in items]
        heads = {head.head_iri: head for head in await self._session.heads(iris)}
        kept = []
        for iri, item in zip(iris, items, strict=True):
            head = heads[iri]
            served = self._kit.documents.served_class(head.head_types)
            document = {**item, "version": head.head_version}
            self._cache[iri] = str(served.name), document
            kept.append(document)
        return kept


def _resolve(source: Any, info: GraphQLResolveInfo, **args: Any) -> Any:
    """Every field's resolver: a root field reads, a served class's IRI is followed, the rest is the JSON's."""
    scope: _RequestScope = info.context
    if info.path.prev is None:
        return scope.root(info.field_name, args)
    value = source.get(info.field_name)
    target = scope.served.get(get_named_type(info.return_type).name)
    if target is None or value is None:
        return value
    if isinstance(value, list):
        return [scope.followed(target, item) for item in value]
    return scope.followed(target, value)


def _checked_document(
    schema: GraphQLSchema, request: GraphqlRequest, settings: GraphqlSettings
) -> tuple[DocumentNode | None, list[GraphQLError]]:
    """The parsed document and why it is refused, if it is.

    The bounds run first and alone: graphql-core's rules never walk a document that passes them.
    """
    if request.variables is not None and not isinstance(request.variables, dict):
        return None, [GraphQLError("variables is a JSON object")]
    try:
        document = parse(request.query)
        # graphql-core types a rule as a class; it only ever calls it with the context
        bounds = cast("type[ValidationRule]", partial(_Bounds, settings=settings))
        errors = validate(schema, document, [bounds])
        return document, errors or validate(schema, document)
    except GraphQLError as error:
        return None, [error]
    except RecursionError:
        return None, [GraphQLError("the query nests too deeply")]


async def execute(
    kit: ServiceKit,
    schema: GraphQLSchema,
    caller: VerifiedCaller,
    tenant: str,
    request: GraphqlRequest,
) -> ExecutionResult:
    """The answer to ``request`` for ``caller`` on the tenant whose id in a path is ``tenant``.

    A refused document answers ``errors`` and no data. A resolver's error is in ``errors`` with the
    toolkit's (or an unexpected) exception as its ``original_error``; its field is null.

    Raises:
        NotFound: The tenant is not visible to the caller.
        Forbidden: The caller, or its agent, may not read the tenant.
    """
    access = await kit.gate.tenant_access(caller, tenant, Action.READ)
    async with kit.checked_session(caller, access) as session:
        document, errors = _checked_document(schema, request, kit.toolkit.graphql)
        if document is None or errors:
            return ExecutionResult(None, errors)
        result = run_document(
            schema,
            document,
            context_value=_RequestScope(kit, caller, access, session),
            variable_values=request.variables,
            operation_name=request.operationName,
            field_resolver=_resolve,
        )
        return await result if isawaitable(result) else result
