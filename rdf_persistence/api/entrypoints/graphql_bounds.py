"""What a GraphQL request may ask, checked before anything runs, and how large its answer may be (gated-sparql-graphql D-8, D-24).

The client's document is untrusted: its depth, root fields and selected fields are bounded before
the schema's rules walk it, its variables and ``contains`` texts before anything is read. Imports
``graphql``, so it is imported only when GraphQL is on.
"""

import json
from collections.abc import Container
from functools import partial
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
    OperationType,
    SelectionSetNode,
    ValidationContext,
    ValidationRule,
    execute_sync,
    parse,
    validate,
)
from graphql.execution.values import get_variable_values

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import GraphqlSettings
from rdf_persistence.api.entrypoints.graphql_where import pairs_of
from rdf_persistence.core.domain.exceptions import PayloadTooLarge, QueryRefused
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.list_request import CONTAINS

# How deep ``__schema`` and ``__type`` may nest: the standard introspection query needs no more.
INTROSPECTION_DEPTH = 15
# The fields one operation may select, fragments expanded: aliases multiply work and answer.
MAX_SELECTED_FIELDS = 200
# The same for ``__`` fields and what they select: the standard introspection query needs 230.
INTROSPECTION_FIELDS = 250
_CONTAINS_FIELD = "contains"  # the field of a condition that holds its texts (graphql_where)


class _Shape:
    """What a selection set asks: its depths, its root fields and the fields it selects."""

    __slots__ = ("data", "fields", "introspected", "introspection", "roots")

    def __init__(
        self,
        data: int = 0,
        introspection: int = 0,
        roots: int = 0,
        fields: int = 0,
        introspected: int = 0,
    ) -> None:
        self.data, self.introspection, self.roots = data, introspection, roots
        self.fields, self.introspected = fields, introspected


def _field_shape(name: str, below: _Shape) -> _Shape:
    """A field over ``below``; a ``__`` field and what it selects count as introspection only."""
    if name.startswith("__"):
        depth = 1 + max(below.data, below.introspection)
        return _Shape(0, depth, 1, 0, 1 + below.fields + below.introspected)
    depth = below.introspection and 1 + below.introspection
    return _Shape(1 + below.data, depth, 1, 1 + below.fields, below.introspected)


class _Bounds(ValidationRule):
    """Refuses an operation nested too deep or selecting too many fields, aliases included.

    Each fragment is measured once, so a fan-out costs no more than its text; a fragment met while
    it is being measured adds nothing (the cycle is reported by graphql-core's own rule).
    """

    def __init__(self, context: ValidationContext, settings: GraphqlSettings) -> None:
        super().__init__(context)
        self._settings = settings
        self._fragments: dict[str, _Shape] = {}

    def enter_operation_definition(self, node: OperationDefinitionNode, *_: object) -> None:
        shape, settings = self._measure(node.selection_set), self._settings
        for passed, said in (
            (shape.data > settings.max_depth, f"the query nests deeper than {settings.max_depth}"),
            (
                shape.introspection > INTROSPECTION_DEPTH,
                f"the introspection nests deeper than {INTROSPECTION_DEPTH}",
            ),
            (
                shape.roots > settings.max_root_fields,
                f"the query asks more than {settings.max_root_fields} root fields",
            ),
            (
                shape.fields > MAX_SELECTED_FIELDS,
                f"the query selects more than {MAX_SELECTED_FIELDS} fields",
            ),
            (
                shape.introspected > INTROSPECTION_FIELDS,
                f"the introspection selects more than {INTROSPECTION_FIELDS} fields",
            ),
        ):
            if passed:
                self.report_error(GraphQLError(said, node))

    def _measure(self, selections: SelectionSetNode | None) -> _Shape:
        data = introspection = roots = fields = introspected = 0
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
            # the counts are capped: a fan-out's double with each fragment
            roots = min(roots + shape.roots, self._settings.max_root_fields + 1)
            # one cap: a ``__`` field above turns selected fields into introspected ones
            fields = min(fields + shape.fields, INTROSPECTION_FIELDS + 1)
            introspected = min(introspected + shape.introspected, INTROSPECTION_FIELDS + 1)
        return _Shape(data, introspection, roots, fields, introspected)

    def _fragment(self, name: str) -> _Shape:
        if name not in self._fragments:
            self._fragments[name] = _Shape()
            found: FragmentDefinitionNode | None = self.context.get_fragment(name)
            if found is not None:
                self._fragments[name] = self._measure(found.selection_set)
        return self._fragments[name]


def checked_document(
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


def bound_variables(
    asked: OperationDefinitionNode | None, request: GraphqlRequest, settings: GraphqlSettings
) -> None:
    """A write setting lets the body be large for a mutation's document only (D-69).

    Raises:
        PayloadTooLarge: The variables of a query or a subscription are over ``max_query_bytes``.
    """
    if asked is None or asked.operation is OperationType.MUTATION:
        return  # no operation found: graphql-core refuses it and reads nothing
    if not (settings.allow_writes or settings.allow_deletes):
        return  # the body is already bounded by ``max_query_bytes``
    sent = json.dumps(request.variables, ensure_ascii=False, separators=(",", ":"))
    if request.variables and len(sent.encode()) > settings.max_query_bytes:
        raise PayloadTooLarge(
            f"the variables of a query or subscription hold at most {settings.max_query_bytes} bytes"
        )


def refusals(
    schema: GraphQLSchema,
    document: DocumentNode,
    asked: OperationDefinitionNode,
    request: GraphqlRequest,
    limits: LimitSettings,
) -> list[GraphQLError]:
    """Why the checked operation ``asked`` is refused before it runs: a query's ``contains`` texts, a subscription's variables."""
    if asked.operation is OperationType.QUERY:  # the only operation with pages
        return _contains_refusal(schema, document, request, limits.max_contains)
    if asked.operation is OperationType.SUBSCRIPTION:
        # graphql-core would refuse them for each message; the others get this from their one run
        values = get_variable_values(
            schema, asked.variable_definitions or (), request.variables or {}, max_errors=50
        )
        return values if isinstance(values, list) else []
    return []


def _contains_refusal(
    schema: GraphQLSchema, document: DocumentNode, request: GraphqlRequest, most: int
) -> list[GraphQLError]:
    """The refusal of a query that carries more than ``most`` ``contains`` texts over all its pages.

    The document is run with a resolver that reads nothing and counts what each page would ask, so
    graphql-core itself resolves the aliases, fragments, variables and defaults.
    """
    if not request.variables and _CONTAINS_FIELD not in request.query:
        return []  # a field name cannot be escaped: there is none to count
    found = 0

    def count(_source: Any, _info: GraphQLResolveInfo[Any], **arguments: Any) -> None:
        nonlocal found
        found += sum(name.endswith(CONTAINS) for name, _ in pairs_of(arguments))

    # what is wrong with a page or a variable is answered by the real run
    execute_sync(
        schema,
        document,
        variable_values=request.variables,
        operation_name=request.operationName,
        field_resolver=count,
    )
    passed = found > most
    return [GraphQLError(f"the query carries more than {most} contains texts")] if passed else []


def encoded(body: dict[str, Any], most: int | None = None) -> str:
    """``body`` as JSON text, given up at the first piece past ``most`` bytes: it is never built in full.

    Raises:
        QueryRefused: The text is over ``most`` bytes.
    """
    pieces, size = [], 0
    encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    for piece in encoder.iterencode(body):
        size += len(piece.encode())
        if most is not None and size > most:
            raise QueryRefused(f"the answer passed {most} bytes")
        pieces.append(piece)
    return "".join(pieces)


class Mutated(ExecutionResult):
    """A mutation's result, and the ``id`` and ``version`` each applied field left, by its response key."""

    __slots__ = ("applied",)

    def __init__(self, result: ExecutionResult, applied: dict[str | int, dict[str, str]]) -> None:
        super().__init__(result.data, result.errors)
        self.applied = applied

    def cut(self, body: dict[str, Any], types: Container[str], most: int) -> dict[str, Any]:
        """``body`` with each applied field cut to its id, version and type name, and an error that says it is applied.

        A field that is ``null`` was refused, so an applied one keeps its object; and its error
        carries no problem. ``types`` are the schema's type names.
        """
        data = dict(body["data"])
        # an error below a field goes with what is cut
        errors = [error for error in body.get("errors", ()) if not error.get("path", ())[1:]]
        for key, left in self.applied.items():
            kept = left.values()
            data[key] = {
                name: value
                if isinstance(value, str) and (value in kept or value in types)
                else None
                for name, value in (data[key] or {}).items()
            }
            said = f"the mutation is applied, but the answer passed {most} bytes: read the rest"
            errors.append({"message": said, "path": [key], "extensions": {"applied": left}})
        return {"data": data, "errors": errors}


def written(result: ExecutionResult, body: dict[str, Any], types: Container[str], most: int) -> str:
    """``result``, whose response is ``body``, as JSON text of at most ``most`` bytes.

    What a mutation applied is answered whatever its size, cut short (``Mutated.cut``).

    Raises:
        QueryRefused: The answer is over ``most`` bytes, and no mutation was run.
    """
    try:
        return encoded(body, most)
    except QueryRefused:
        if not isinstance(result, Mutated) or result.data is None:
            raise
        return encoded(result.cut(body, types, most))
