"""What a GraphQL document may ask, checked before anything runs (gated-sparql-graphql D-8, D-24).

The client's document is untrusted: its depth, root fields and selected fields are bounded before
the schema's rules walk it. Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from functools import partial
from typing import cast

from graphql import (
    DocumentNode,
    FieldNode,
    FragmentDefinitionNode,
    FragmentSpreadNode,
    GraphQLError,
    GraphQLSchema,
    InlineFragmentNode,
    OperationDefinitionNode,
    SelectionSetNode,
    ValidationContext,
    ValidationRule,
    parse,
    validate,
)

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import GraphqlRequest
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import GraphqlSettings

# How deep ``__schema`` and ``__type`` may nest: the standard introspection query needs no more.
INTROSPECTION_DEPTH = 15
# The fields one operation may select, fragments expanded: aliases multiply work and answer.
MAX_SELECTED_FIELDS = 200
# The same for ``__`` fields and what they select: the standard introspection query needs 230.
INTROSPECTION_FIELDS = 250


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
