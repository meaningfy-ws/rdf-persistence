"""The writes of ``graphql_parity.feature``, each as the phrase of its row (graphql-read-write D-18, D-20).

``tests.parity_writes`` sends each to both surfaces and reads what it left.
"""

import re
from dataclasses import dataclass, replace
from typing import Any


@dataclass(frozen=True)
class Write:
    """One write; ``<name>`` stands for the tenant's own IRI of that name.

    ``problem`` is the slug both surfaces refuse with, or empty for a write that goes through.
    ``setup`` happens first in both tenants: ``in_review`` moves the book there, ``outdated`` changes
    the target after its version was read. ``closed`` are the slots the caller may not read, which an
    update therefore does not name.
    """

    field: str  # the mutation, as ``createBook``
    target: str = ""
    body: dict[str, Any] | None = None
    to: str = ""
    problem: str = ""
    setup: str = ""
    closed: tuple[str, ...] = ()
    comment: str = ""  # of a move
    served: str = ""  # the parent class through whose path REST takes a class without one

    @property
    def verb(self) -> str:
        return re.match("[a-z]+", self.field)[0]  # type: ignore[index]

    @property
    def kind(self) -> str:
        return self.field.removeprefix(self.verb)

    @property
    def collection(self) -> str:
        return f"{(self.served or self.kind).lower()}s"


def text_of(label: str, **more: Any) -> dict[str, Any]:
    """A book's body with what it must have."""
    return {"label": label, "description": "Written.", **more}


# Every slot of a book that a client writes, with parts of each class.
_FULL = text_of(
    "Dune Rewritten",
    isbn="9",
    titles=[{"@value": "Dune, encore", "@language": "fr"}],
    authors=["Herbert", "Anderson"],
    published="1976-04-01",
    genre="nonfiction",
    written_by="<jane>",
    sequel_of="<ulysses>",
    formats=[
        {"type": "PrintFormat", "pages": 300, "printed_by": "<jane>"},
        {"type": "DigitalFormat", "file_size": 8, "checksums": [{"value": "cd"}]},
    ],
    chapters=[
        {"number": 2, "notes": [{"type": "MarginNote", "label": "n", "margin_side": "right"}]}
    ],
    workflow_status="review:draft",
)  # shelf and assigned_to are left null: a value for assigned_to is 403, one for shelf is untried
_BROKEN = text_of("Broken", published="soon")
_SMALL = text_of("Ulysses again")
_CLOSED = ("published",)  # to the caller with a right on one book, who has no role

_CREATE = Write("createBook", body={**_FULL, "sequel_of": "<dune>"})
_REPLACE = Write("updateBook", "messiah", _FULL)
_MOVE = Write("moveBook", "messiah", to="in_review")
_DELETE = Write("deleteBook", "ulysses")


def _stale(write: Write, **change: Any) -> Write:
    """``write`` on ulysses, on a version that is no longer the stored one."""
    return replace(write, problem="conflict", setup="outdated", target="ulysses", **change)


WRITTEN = {
    "a create of a book": _CREATE,
    "a replace, as an update that names every slot": _REPLACE,
    "a move of a book to its next state": _MOVE,
    "a delete of a book": _DELETE,
    "a replace of that book": Write("updateBook", "ulysses", _SMALL, closed=_CLOSED),
    "a create of a special issue, through its parent class": Write(
        "createSpecialIssue", body=text_of("Second issue", theme="Moss"), served="Magazine"
    ),
    "a move of a book back, with its comment": replace(
        _MOVE, to="draft", setup="in_review", comment="Not yet."
    ),
}
REFUSED_WRITES = {
    "a create that breaks a shape": replace(_CREATE, problem="invalid-body", body=_BROKEN),
    "an update that breaks a shape": replace(_REPLACE, problem="invalid-body", body=_BROKEN),
    "a move without the comment it needs": replace(
        _MOVE, problem="invalid-body", to="draft", setup="in_review"
    ),
    "an update on an outdated version": _stale(_REPLACE, body=_SMALL),
    "a move on an outdated version": _stale(_MOVE),
    "a delete on an outdated version": _stale(_DELETE),
    "a delete of an author a book refers to": Write("deleteAuthor", "frank", problem="in-use"),
    "a create of a book": replace(_CREATE, problem="forbidden", body=_SMALL),
    "an update of a book": replace(_REPLACE, problem="forbidden", body=_SMALL),
    "a move of a book": replace(_MOVE, problem="forbidden"),
    "a delete of a book": replace(_DELETE, problem="forbidden"),
    "a replace of another book": Write(
        "updateBook", "emma", _SMALL, problem="not-found", closed=_CLOSED
    ),
    "a create of a book, by one who may not read the tenant": replace(
        _CREATE, problem="not-found", body=_SMALL
    ),
    "a create of a book with the ISBN of another": replace(
        _CREATE, problem="key-conflict", body=text_of("Twin", isbn="2")
    ),
    "a move to a state no edge leads to": replace(_MOVE, problem="conflict", to="accepted"),
    "a replace that changes the workflow state": replace(
        _REPLACE, problem="forbidden", body=text_of("Moved", workflow_status="review:accepted")
    ),
    "a replace that names an assignee": replace(
        _REPLACE, problem="forbidden", body=text_of("Given", assigned_to="urn:x:someone")
    ),
    "a replace that names a part that is not stored": replace(
        _REPLACE,
        problem="invalid-body",
        body=text_of("Parted", chapters=[{"id": "urn:x:no-part", "number": 3}]),
    ),
    "a delete of another book": replace(
        _DELETE, target="emma", problem="not-found", closed=_CLOSED
    ),
    "a move of another book": replace(_MOVE, target="emma", problem="not-found"),
    "a replace that names a closed slot": Write(
        "updateBook", "ulysses", {**_SMALL, "published": "2000-01-01"}, problem="forbidden"
    ),
}
