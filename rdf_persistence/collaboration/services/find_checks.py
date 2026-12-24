"""The checks a rule's ``find`` makes before any query, shared by the real reader, the testkit's fake and
``any_hidden_referrer`` (consumer-write-rules PD-10, D-21)."""

import functools
import reprlib
from collections.abc import Mapping, Sequence
from types import UnionType
from typing import Union, get_args, get_origin

from pydantic import BaseModel, TypeAdapter, ValidationError

from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.generated.rp_persistence_services import Contains

# a keyword with it names a path through references, which a rule's find refuses
SLOT_PATH_MARK = "."


def _item_type(cls: type[BaseModel], slot: str) -> object:
    """The type of one value of ``slot``: the annotation without ``None`` and without its list."""
    annotation: object = cls.model_fields[slot].annotation
    for _ in range(2):  # Optional[...] then list[...]
        args = [a for a in get_args(annotation) if a is not type(None)]
        origin = get_origin(annotation)
        if (origin in (Union, UnionType) and len(args) == 1) or origin is list:
            annotation = args[0]
    return annotation


@functools.cache
def _adapter(cls: type[BaseModel], slot: str) -> TypeAdapter[object]:
    # ponytail: one entry per (class, slot) a rule ever asks for; classes are module-level, so the
    # cache stays small. Ceiling: a service that builds classes at run time would grow it unbounded.
    return TypeAdapter(_item_type(cls, slot))  # type: ignore[arg-type]  # -- _item_type gives an annotation typed as object


def checked_find_values(cls: type[BaseModel], slot: str, items: Sequence[object]) -> list[object]:
    """Each of ``items`` validated, strictly (no coercion: ``"5"`` or ``True`` is no int, a string no enum
    member), against the item type of ``slot`` of ``cls``, as ``find`` takes it.

    The one check both readers (the real one and the testkit's fake) apply, so they refuse alike.
    A slot that ``cls`` does not have is left to the caller.

    Raises:
        BadQuery: A value is not of the slot's type; the message is bounded, it never repeats a value
            in full.
    """
    adapter = _adapter(cls, slot)
    try:
        return [adapter.validate_python(item, strict=True) for item in items]  # no coercion (D-21)
    except ValidationError as error:
        reasons = "; ".join(e["msg"] for e in error.errors(include_input=False))
        raise BadQuery(
            f"{slot} of {cls.__name__} does not take {reprlib.repr(list(items))}: {reasons}"
        ) from error


def find_items(cls: type[BaseModel], equals: Mapping[str, object]) -> dict[str, list[object]]:
    """The items asked per slot, after the checks a rule's ``find`` makes before any query, in order.

    The one first step of both readers (the real one and the testkit's fake).

    Raises:
        ValueError: There is no keyword, or a list or tuple is empty.
        BadQuery: A keyword is a slot path (it holds a dot).
        TypeError: A value is ``None``, alone or as an item of a list or tuple.
    """
    if not equals:
        raise ValueError(
            f"find({cls.__name__}) needs a slot to match; a rule never reads a whole class"
        )
    return {slot: _items_of(cls, slot, value) for slot, value in equals.items()}


def _items_of(cls: type[BaseModel], slot: str, value: object) -> list[object]:
    """The items of one keyword's value, after its checks."""
    if SLOT_PATH_MARK in slot:
        raise BadQuery(
            f"find({cls.__name__}): {slot} is a slot path; a rule finds by a slot of the class itself"
        )
    items = list(value) if isinstance(value, (list, tuple)) else [value]
    if any(item is None for item in items):
        raise TypeError(
            f"find({cls.__name__}): {slot} is None; a rule asks for a value, never for its absence"
        )
    if isinstance(value, (list, tuple)) and not items:
        raise ValueError(f"find({cls.__name__}): {slot} is an empty list")
    return items


def refuse_values_not_of_the_slot(cls: type[BaseModel], asked: Mapping[str, list[object]]) -> None:
    """``BadQuery`` for an item not of its slot's type, over the slots ``cls`` has; an unknown slot and a
    ``Contains`` item are left to the caller."""
    for slot, items in asked.items():
        if slot in cls.model_fields:
            checked_find_values(cls, slot, [i for i in items if not isinstance(i, Contains)])
