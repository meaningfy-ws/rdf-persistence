"""What the keywords of ``Session.find`` become: the filters of a listing plan (split-the-session D-1)."""

from enum import Enum

from rdflib import Literal

from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    Contains,
    Filter,
)


def _items(name: str, value: object) -> list[object]:
    """The values a filter asks for: a list or tuple gives its items; a ``None`` asks for absence and stands alone."""
    items = list(value) if isinstance(value, list | tuple) else [value]
    if not items:
        raise ValueError(f"{name} is an empty list; give at least one value or leave it out")
    if isinstance(value, list | tuple) and None in items:
        raise ValueError(f"None cannot be combined with values for {name}")
    return items


def filters(equals: dict[str, object]) -> list[Filter]:
    """One filter per value; a list or tuple gives one per item.

    A ``Contains`` item gives a filter that matches a substring, ignoring case; any other item
    gives one that matches the value.
    """
    return [
        _filter_of(name, item) for name, value in equals.items() for item in _items(name, value)
    ]


def _filter_of(name: str, item: object) -> Filter:
    """The filter of one value of the slot ``name``: absence for ``None``, a substring for a
    ``Contains``, else the value's lexical form."""
    if item is None:
        return Filter(slot=name, value="", absent=True)
    if isinstance(item, Contains):
        return Filter(slot=name, value=item.text, contains=True)
    return Filter(slot=name, value=_text_of(item))


def _text_of(value: object) -> str:
    """The RDF lexical form of a value (the mapper's); an enum gives its value."""
    return value.value if isinstance(value, Enum) else str(Literal(value))
