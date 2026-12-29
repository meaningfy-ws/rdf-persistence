"""How a GraphQL result is written: within its bound, and an applied mutation always as applied.

Imports ``graphql``, so it is imported only when GraphQL is on.
"""

import json
from collections.abc import Callable, Collection
from typing import Any

from graphql import ExecutionResult, GraphQLResolveInfo

from rdf_persistence.api.entrypoints.graphql_names import ID, JSON_KEY, VERSION, VERSION_KEY
from rdf_persistence.core.domain.exceptions import QueryRefused

# What each applied mutation left, by its response key: its id, version and class, as a source has them.
Applied = dict[str, dict[str, str]]
# In what a mutation left: its field is null in a cut answer, not an object (D-84).
CUT_TO_NULL = "@cut_to_null"
# The members of a problem that repeat nothing of what the client sent (D-88).
_FIXED = ("type", "title", "status", "code")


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
    """A mutation's result, what each applied field left, and ``run``: its document run with another resolver."""

    __slots__ = ("applied", "run")

    def __init__(
        self, result: ExecutionResult, applied: Applied, run: Callable[..., ExecutionResult]
    ) -> None:
        super().__init__(result.data, result.errors)
        self.applied, self.run = applied, run

    def cut(self, body: dict[str, Any], keys: Collection[str], why: str) -> dict[str, Any]:
        """``body`` with the applied fields ``keys`` cut to their id, version and type name, each with an error that says so.

        A comment is cut to ``null``: its text may not be null, and is not repeated.
        graphql-core picks what was selected: the document runs again, reading and writing nothing.
        """
        short = self.run(self._left).data or {}
        kept = [e for e in body.get("errors", ()) if (e.get("path") or [None])[0] not in keys]
        return {
            "data": body["data"] | {key: short.get(key) for key in keys},
            "errors": kept + [self._error(key, why) for key in keys],
        }

    def _left(self, source: Any, info: GraphQLResolveInfo[Any], **_: Any) -> Any:
        """The resolver that knows only what the mutations left."""
        if source is None:
            left = self.applied.get(str(info.path.key))
            return None if left and CUT_TO_NULL in left else left
        extensions = info.parent_type.fields[info.field_name].extensions
        return source.get(extensions.get(JSON_KEY, info.field_name))

    def _error(self, key: str, why: str) -> dict[str, Any]:
        source = self.applied[key]
        stored = {ID: source[ID]}
        if VERSION_KEY in source:  # a delete leaves none
            stored[VERSION] = source[VERSION_KEY]
        said = f"the mutation is applied, but {why}: read the rest"
        return {"message": said, "path": [key], "extensions": {"applied": stored}}


def _brief(error: dict[str, Any], why: str) -> dict[str, Any]:
    """A refused field's ``error`` with the fixed parts of its problem only; one that says applied as it is."""
    problem = error.get("extensions", {}).get("problem")
    if problem is None:
        return error
    fixed = {key: problem[key] for key in _FIXED if key in problem}
    said = f"{problem['title']}: its detail is left out, as {why}"
    return {"message": said, "path": error["path"], "extensions": {"problem": fixed}}


def written(result: ExecutionResult, body: dict[str, Any], most: int) -> str:
    """``result``, whose response is ``body``, as JSON text of at most ``most`` bytes.

    What a mutation applied is answered as applied, cut short (``Mutated.cut``), when its answer
    failed or is too large. In one too large, what it refused keeps its status and no detail: a
    detail repeats what the client sent, once for each field. What is left is not held to ``most``.

    Raises:
        QueryRefused: The answer is over ``most`` bytes, and no mutation was run.
    """
    if not isinstance(result, Mutated) or result.data is None:
        return encoded(body, most)
    # ``null`` with no error that says applied would mean refused
    if failed := [key for key in result.applied if result.data.get(key) is None]:
        body = result.cut(body, failed, "its answer failed")
    try:
        return encoded(body, most)
    except QueryRefused:
        whole = [key for key in result.applied if key not in failed]
        why = f"the answer passed {most} bytes"
        short = result.cut(body, whole, why)
        return encoded(short | {"errors": [_brief(error, why) for error in short["errors"]]})
