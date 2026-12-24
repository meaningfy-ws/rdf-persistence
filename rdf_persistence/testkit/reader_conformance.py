"""The ``AggregateReader`` conformance suite: one set of cases, run against the fake and the real reader.

Each case takes a reader and a ``Seeded`` describing what both were seeded with. A divergence
between the fake and the real reader is a bug in the fake. The caller seeds each reader the same
way, with ``unreadable`` refused to the writer, then runs every case of ``CASES``.
"""

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager

import pytest
from pydantic import BaseModel

from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.core.domain.exceptions import BadQuery


class Seeded:
    """What the reader under test was seeded with, as the cases read it; read-only after building.

    A plain class, not a dataclass: it holds classes and values, no model, and the model guard
    forbids a hand-written dataclass in the testkit. All arguments are keywords.

    - ``root``: a concrete root class; ``readable`` and ``unreadable`` are two seeded IRIs of it,
      the writer may not read the second; ``absent`` is an IRI seeded nowhere.
    - ``other`` and ``other_iri``: a seeded aggregate of another root class.
    - ``abstract_parent``: an abstract root class with no path, which ``other`` derives from.
    - ``not_root``: a class that is no aggregate root; ``not_root_slot`` is a slot of it and
      ``not_root_wrong_value`` a value not of that slot's type.
    - ``slot`` and ``value``: a single-valued slot of ``root`` that ``readable`` and ``unreadable``
      both hold at ``value``; ``wrong_value`` is not of the slot's type.
    - ``text_slot`` and ``not_text``: a text slot of ``root`` and a value that is not text (a number).
    - ``iri_slot`` and ``iri_value``: an IRI-ranged slot ``readable`` holds.
    - ``multi_slot`` and ``multi_values``: a multivalued slot ``readable`` holds at least two
      values on.

    The optional keywords (``None`` by default; a case that needs one is skipped without it):

    - ``referred``: an IRI ``unreadable`` holds on ``iri_slot`` and ``readable`` does not.
    - ``derived_iri``: a readable aggregate of a class derived from ``other``, holding
      ``other_slot`` at ``other_value`` as ``other_iri`` does.
    - ``hidden_derived_iri``: an unreadable aggregate of that derived class whose
      ``other_ref_slot`` holds ``referred``.
    """

    def __init__(  # noqa: PLR0913 -- one keyword per seeded value the cases read
        self,
        *,
        root: type[BaseModel],
        readable: str,
        unreadable: str,
        absent: str,
        other: type[BaseModel],
        other_iri: str,
        abstract_parent: type[BaseModel],
        not_root: type[BaseModel],
        not_root_slot: str,
        not_root_wrong_value: object,
        slot: str,
        value: object,
        wrong_value: object,
        text_slot: str,
        not_text: object,
        iri_slot: str,
        iri_value: str,
        multi_slot: str,
        multi_values: tuple[object, ...],
        referred: str | None = None,
        derived_iri: str | None = None,
        hidden_derived_iri: str | None = None,
        other_slot: str | None = None,
        other_value: object = None,
        other_ref_slot: str | None = None,
    ) -> None:
        self.root = root
        self.readable = readable
        self.unreadable = unreadable
        self.absent = absent
        self.other = other
        self.other_iri = other_iri
        self.abstract_parent = abstract_parent
        self.not_root = not_root
        self.not_root_slot = not_root_slot
        self.not_root_wrong_value = not_root_wrong_value
        self.slot = slot
        self.value = value
        self.wrong_value = wrong_value
        self.text_slot = text_slot
        self.not_text = not_text
        self.iri_slot = iri_slot
        self.iri_value = iri_value
        self.multi_slot = multi_slot
        self.multi_values = multi_values
        self.referred = referred
        self.derived_iri = derived_iri
        self.hidden_derived_iri = hidden_derived_iri
        self.other_slot = other_slot
        self.other_value = other_value
        self.other_ref_slot = other_ref_slot


Case = Callable[[AggregateReader, Seeded], Awaitable[None]]
Bind = Callable[[str], AbstractAsyncContextManager[AggregateReader]]
"""A reader bound to the root it is given, as ``AggregateValidators.reader(..., root=)`` builds it."""
RootCase = Callable[[Bind, Seeded], Awaitable[None]]


async def classes_of_readable_is_its_class(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.classes_of(seeded.readable) == {seeded.root.__name__}


async def classes_of_unreadable_is_empty(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.classes_of(seeded.unreadable) == frozenset()


async def classes_of_absent_is_empty(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.classes_of(seeded.absent) == frozenset()


async def classes_of_another_root_is_its_class(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.classes_of(seeded.other_iri) == {seeded.other.__name__}


async def aggregate_of_readable_is_its_model(reader: AggregateReader, seeded: Seeded) -> None:
    model = await reader.aggregate(seeded.readable)
    assert type(model) is seeded.root, "the model of its class"
    assert getattr(model, "id") == seeded.readable, "the model at the IRI"  # noqa: B009 -- BaseModel declares no id; a root has one


async def aggregate_of_unreadable_is_none(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.aggregate(seeded.unreadable) is None


async def aggregate_of_absent_is_none(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.aggregate(seeded.absent) is None


async def aggregate_of_another_root_is_its_model(reader: AggregateReader, seeded: Seeded) -> None:
    assert type(await reader.aggregate(seeded.other_iri)) is seeded.other


async def file_content_of_unreadable_is_none(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.file_content(seeded.unreadable) is None


async def file_content_of_absent_is_none(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.file_content(seeded.absent) is None


async def file_content_of_a_non_file_is_none(reader: AggregateReader, seeded: Seeded) -> None:
    assert await reader.file_content(seeded.readable) is None


async def find_by_a_slot_returns_only_the_readable(reader: AggregateReader, seeded: Seeded) -> None:
    found = await reader.find(seeded.root, **{seeded.slot: seeded.value})
    assert found == [seeded.readable], "the unreadable holder is left out"


async def find_on_a_root_omits_another_root(reader: AggregateReader, seeded: Seeded) -> None:
    found = await reader.find(seeded.root, **{seeded.slot: seeded.value})
    assert seeded.other_iri not in found, "another class is not found"


async def find_on_an_abstract_parent_is_refused(reader: AggregateReader, seeded: Seeded) -> None:
    with pytest.raises(ValueError, match="not an aggregate root"):
        await reader.find(seeded.abstract_parent, **{f"no_{seeded.slot}": seeded.value})


async def find_on_a_class_that_is_no_root_is_refused(
    reader: AggregateReader, seeded: Seeded
) -> None:
    with pytest.raises(ValueError, match="not an aggregate root"):
        await reader.find(seeded.not_root, **{f"no_{seeded.slot}": seeded.value})


async def find_checks_the_value_before_the_root(reader: AggregateReader, seeded: Seeded) -> None:
    with pytest.raises(BadQuery):
        await reader.find(seeded.not_root, **{seeded.not_root_slot: seeded.not_root_wrong_value})


async def find_without_a_slot_is_refused(reader: AggregateReader, seeded: Seeded) -> None:
    with pytest.raises(ValueError, match="needs a slot"):
        await reader.find(seeded.root)


async def find_by_a_dotted_keyword_is_bad_query(reader: AggregateReader, seeded: Seeded) -> None:
    with pytest.raises(BadQuery):
        await reader.find(seeded.root, **{f"{seeded.slot}.x": seeded.value})


async def find_by_a_value_of_the_wrong_type_is_bad_query(
    reader: AggregateReader, seeded: Seeded
) -> None:
    with pytest.raises(BadQuery):
        await reader.find(seeded.root, **{seeded.slot: seeded.wrong_value})


async def find_a_text_slot_by_a_number_is_bad_query(
    reader: AggregateReader, seeded: Seeded
) -> None:
    """Found T2-F1: the real reader answered, where the fake refused (a number is no text)."""
    with pytest.raises(BadQuery):
        await reader.find(seeded.root, **{seeded.text_slot: seeded.not_text})


async def find_by_none_is_refused(reader: AggregateReader, seeded: Seeded) -> None:
    with pytest.raises(TypeError, match=seeded.slot):
        await reader.find(seeded.root, **{seeded.slot: None})


async def find_by_an_iri_slot_compares_the_iri(reader: AggregateReader, seeded: Seeded) -> None:
    found = await reader.find(seeded.root, **{seeded.iri_slot: seeded.iri_value})
    assert found == [seeded.readable]


async def find_by_one_of_many_values_matches(reader: AggregateReader, seeded: Seeded) -> None:
    found = await reader.find(seeded.root, **{seeded.multi_slot: seeded.multi_values[-1]})
    assert found == [seeded.readable]


async def find_by_all_of_many_values_matches(reader: AggregateReader, seeded: Seeded) -> None:
    found = await reader.find(seeded.root, **{seeded.multi_slot: list(seeded.multi_values)})
    assert found == [seeded.readable]


async def find_on_a_root_includes_a_derived_class(reader: AggregateReader, seeded: Seeded) -> None:
    """DEC-9: a class derived from ``other`` is found by ``find(other, ...)``."""
    if seeded.other_slot is None or seeded.derived_iri is None:
        pytest.skip("the seed has no derived aggregate")
    found = await reader.find(seeded.other, **{seeded.other_slot: seeded.other_value})
    assert found == sorted([seeded.other_iri, seeded.derived_iri])


async def a_hidden_holder_of_the_root_is_a_hidden_referrer(bind: Bind, seeded: Seeded) -> None:
    if seeded.referred is None:
        pytest.skip("the seed has no referred IRI")
    async with bind(seeded.referred) as reader:
        assert await reader.any_hidden_referrer(seeded.root, seeded.iri_slot) is True


async def a_root_only_a_readable_holds_has_no_hidden_referrer(bind: Bind, seeded: Seeded) -> None:
    if seeded.referred is None:
        pytest.skip("the seed has no referred IRI")
    async with bind(seeded.iri_value) as reader:
        assert await reader.any_hidden_referrer(seeded.root, seeded.iri_slot) is False


async def a_hidden_referrer_is_asked_on_one_slot(bind: Bind, seeded: Seeded) -> None:
    if seeded.referred is None:
        pytest.skip("the seed has no referred IRI")
    async with bind(seeded.referred) as reader:
        assert await reader.any_hidden_referrer(seeded.root, seeded.text_slot) is False


async def a_hidden_derived_class_is_a_hidden_referrer(bind: Bind, seeded: Seeded) -> None:
    if (
        seeded.referred is None
        or seeded.other_ref_slot is None
        or seeded.hidden_derived_iri is None
    ):
        pytest.skip("the seed has no hidden derived aggregate")
    async with bind(seeded.referred) as reader:
        assert await reader.any_hidden_referrer(seeded.other, seeded.other_ref_slot) is True


CASES: tuple[Case, ...] = (
    classes_of_readable_is_its_class,
    classes_of_unreadable_is_empty,
    classes_of_absent_is_empty,
    classes_of_another_root_is_its_class,
    aggregate_of_readable_is_its_model,
    aggregate_of_unreadable_is_none,
    aggregate_of_absent_is_none,
    aggregate_of_another_root_is_its_model,
    file_content_of_unreadable_is_none,
    file_content_of_absent_is_none,
    file_content_of_a_non_file_is_none,
    find_by_a_slot_returns_only_the_readable,
    find_on_a_root_omits_another_root,
    find_on_an_abstract_parent_is_refused,
    find_on_a_class_that_is_no_root_is_refused,
    find_checks_the_value_before_the_root,
    find_without_a_slot_is_refused,
    find_by_a_dotted_keyword_is_bad_query,
    find_by_a_value_of_the_wrong_type_is_bad_query,
    find_a_text_slot_by_a_number_is_bad_query,
    find_by_none_is_refused,
    find_by_an_iri_slot_compares_the_iri,
    find_by_one_of_many_values_matches,
    find_by_all_of_many_values_matches,
    find_on_a_root_includes_a_derived_class,
)

ROOT_CASES: tuple[RootCase, ...] = (
    a_hidden_holder_of_the_root_is_a_hidden_referrer,
    a_root_only_a_readable_holds_has_no_hidden_referrer,
    a_hidden_referrer_is_asked_on_one_slot,
    a_hidden_derived_class_is_a_hidden_referrer,
)
