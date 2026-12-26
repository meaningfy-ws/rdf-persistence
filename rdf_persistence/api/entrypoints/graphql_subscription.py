"""The ``Subscription`` type, and the value of an activity its types read (graphql-read-write D-12).

Imports ``graphql``, so it is imported only when GraphQL is on.
"""

from collections.abc import Mapping
from typing import Any

from graphql import (
    GraphQLField,
    GraphQLID,
    GraphQLList,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLResolveInfo,
    GraphQLString,
)

from rdf_persistence.api.entrypoints.graphql_types import Types
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Generation,
    Invalidation,
)


def subscription_type(types: Types) -> GraphQLObjectType:
    """``Subscription``: one field, ``activities``, a message per activity of the tenant."""
    claim, owner = types.names.claim, "a type of the toolkit"
    text = GraphQLField(GraphQLString)
    iri = GraphQLField(GraphQLNonNull(GraphQLID))
    change = GraphQLObjectType(
        claim("RpChange", owner),
        {
            "id": iri,
            "class_name": text,
            "version": text,
            "aggregate": GraphQLField(types.aggregate, resolve=_aggregate),
        },
    )
    activity = GraphQLObjectType(
        claim("RpActivity", owner),
        {
            "id": iri,
            "kind": GraphQLField(GraphQLNonNull(GraphQLString)),
            "at": text,
            "who": GraphQLField(GraphQLNonNull(GraphQLList(GraphQLNonNull(GraphQLID)))),
            "changed": GraphQLField(GraphQLNonNull(GraphQLList(GraphQLNonNull(change)))),
        },
    )
    return GraphQLObjectType("Subscription", {"activities": GraphQLField(activity)})


def _aggregate(change: dict[str, Any], info: GraphQLResolveInfo[Any]) -> Any:
    """``RpChange.aggregate``, read by the request's scope (``graphql_calls``)."""
    return info.context.changed(change)


def activity_value(classes: Mapping[str, str], activity: Activity) -> dict[str, Any]:
    """The ``RpActivity`` of ``activity``: one change per entity, the removals last.

    ``classes`` is the name of each class by its IRI (``classes_by_iri``).
    """
    changed: dict[str, dict[str, str | None]] = {}
    # generations first: an entity both generated and invalidated was replaced, not removed
    parts: list[Generation | Invalidation] = [
        *(activity.generations or []),
        *(activity.invalidations or []),
    ]
    for part in parts:
        changed.setdefault(
            part.entity,
            {
                "id": part.entity,
                "class_name": classes.get(part.entity_class or ""),
                "version": part.entity_version if isinstance(part, Generation) else None,
            },
        )
    return {
        "id": activity.id,
        "kind": type(activity).__name__,
        "at": activity.model_dump(mode="json")["ended_at_time"],  # as ``rp-events`` sends it
        "who": activity.was_associated_with or [],
        "changed": list(changed.values()),
    }
