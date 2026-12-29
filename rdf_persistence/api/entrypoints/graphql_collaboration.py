"""The toolkit's own fields of ``Mutation``, named ``rp…``: what callers say about an aggregate (graphql-rest-coverage D-13).

The mutations module makes the fields of them, and imports this module, never the reverse. Imports
``graphql``, so it is imported only when GraphQL is on.
"""

import json
from collections.abc import Awaitable, Callable, Iterator
from typing import Any

from graphql import GraphQLID, GraphQLOutputType
from pydantic import ValidationError

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.api.entrypoints.exceptions import CommentUnread
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import CommentRequest
from rdf_persistence.api.entrypoints.graphql_names import ID
from rdf_persistence.api.entrypoints.graphql_rest_types import RestTypes
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.problems import validation_detail
from rdf_persistence.api.entrypoints.route_checks import Declined, mounts_comments
from rdf_persistence.api.entrypoints.surface_collaboration import comment_on
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment

# What a write that answers an item, and no aggregate, leaves: the item as REST dumps it.
Item = dict[str, Any]
_INPUT = "input"
_Write = Callable[[ServiceKit, VerifiedCaller, str, dict[str, Any]], Awaitable[Item]]


def collaboration_writes(
    kit: ServiceKit, declined: Declined, rest: RestTypes
) -> Iterator[tuple[str, GraphQLOutputType, _Write, dict[str, Any]]]:
    """The name, type, write and required arguments of each field whose route REST mounts."""
    if mounts_comments(kit, declined):
        sent = rest.input_of(CommentRequest)
        yield "rpComment", rest.object_of(Comment), _comment, {ID: GraphQLID, _INPUT: sent}


async def _comment(
    kit: ServiceKit, caller: VerifiedCaller, tenant: str, args: dict[str, Any]
) -> Item:
    """Store the comment; a stored one whose thread cannot be read is answered as it was sent (D-74).

    Raises:
        InvalidBody: The input does not fit ``CommentRequest`` where its type leaves the shape open.
    """
    # as JSON text, which REST validates: pydantic words a dict's errors otherwise (D-84). The one
    # value that is no JSON is graphql-core's ``Undefined``, a variable left out of an open value.
    text = json.dumps(args[_INPUT], default=lambda _undefined: None)
    try:
        sent = CommentRequest.model_validate_json(text)
    except ValidationError as error:
        raise InvalidBody(validation_detail(error)) from error
    try:
        posted = await comment_on(kit, caller, tenant, kit.documents.expand_iri(args[ID]), sent)
    except CommentUnread as unread:
        posted = unread.comment  # a refusal would make a client send it twice
    # by its own class, so an extension's slots stay
    return posted.model_dump(mode="json", serialize_as_any=True, exclude_none=True)
