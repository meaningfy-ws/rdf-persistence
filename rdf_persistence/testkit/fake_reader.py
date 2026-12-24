"""An ``AggregateReader`` over models seeded by hand, for a rule's unit test."""

from collections.abc import Iterable, Iterator, Mapping

from pydantic import BaseModel

from rdf_persistence.collaboration.services.find_checks import (
    find_items,
    refuse_values_not_of_the_slot,
)
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.persistence.services.generated.rp_persistence_services import Contains


class FakeAggregateReader:
    """An ``AggregateReader`` over models seeded by hand, for a rule's unit test.

    ``roots`` are the classes ``find`` accepts, as the real reader accepts only aggregate roots with
    a path; ``unreadable`` are seeded ids the writer may not read, which no method then shows.
    ``calls`` records ``(method, args, kwargs)`` of every call in order, refused calls included.

    ``files`` maps an id to the bytes of the file it keeps, for ``file_content``; without it that call is
    refused, as the real reader refuses it when built without a file store.

    ``root`` is the IRI of the aggregate a write rule guards: ``any_hidden_referrer(cls, slot)`` answers
    whether a seeded unreadable model of ``cls`` or a derived class holds it in ``slot``; without
    ``root`` it raises ``RuntimeError("this reader guards no root")``, as the real reader does.

    ``find`` answers the sorted ids of the readable models of ``cls`` or a class derived from it
    (as the real reader does) whose slots equal the values: on a multivalued slot a single value means "one of the values is it", a list "all its
    items are among them". It refuses what the real reader refuses, in its order: no keyword,
    a dotted keyword, a ``None`` or an empty list, a value not of its slot's type, a class that is no
    root, an unknown slot (``ValueError``, ``TypeError``, ``BadQuery``). A ``Contains`` is the fake's
    one limit: ``NotImplementedError``.
    ``rdf_persistence.testkit.reader_conformance`` holds it to the real reader.
    """

    def __init__(
        self,
        aggregates: Iterable[BaseModel] = (),
        *,
        roots: Iterable[type[BaseModel]],
        unreadable: Iterable[str] = (),
        root: str | None = None,
        files: Mapping[str, bytes] | None = None,
    ) -> None:
        # a root has an ``id``; ``BaseModel`` does not say so
        self._models = {str(getattr(model, "id")): model for model in aggregates}  # noqa: B009 -- BaseModel declares no id; a root has one
        self._files = files
        self._root = root
        self._roots = tuple(roots)
        self._unreadable = frozenset(unreadable)
        self.calls: list[tuple[str, tuple[object, ...], dict[str, object]]] = []

    def _readable(self, iri: str) -> BaseModel | None:
        return None if iri in self._unreadable else self._models.get(iri)

    async def classes_of(self, iri: str) -> frozenset[str]:
        self.calls.append(("classes_of", (iri,), {}))
        model = self._readable(iri)
        return frozenset() if model is None else frozenset({type(model).__name__})

    async def aggregate(self, iri: str) -> BaseModel | None:
        self.calls.append(("aggregate", (iri,), {}))
        model = self._readable(iri)
        return None if model is None else model.model_copy(deep=True)

    async def file_content(self, iri: str) -> bytes | None:
        """The seeded bytes of ``iri`` (``files`` maps an id to them); None when it is unreadable, absent or has none.

        Without ``files`` it raises ``RuntimeError("this reader has no file store")``, as the real reader does.
        """
        self.calls.append(("file_content", (iri,), {}))
        if self._files is None:
            raise RuntimeError("this reader has no file store")
        return None if self._readable(iri) is None else self._files.get(iri)

    async def find(self, cls: type[BaseModel], **equals: object) -> list[str]:
        self.calls.append(("find", (cls,), dict(equals)))
        return sorted(self._matching(cls, equals, readable=True))

    async def any_hidden_referrer(self, cls: type[BaseModel], slot: str) -> bool:
        """Whether a seeded unreadable model of ``cls`` or a class derived from it holds the bound root
        in ``slot``; refuses what ``find`` refuses, and ``RuntimeError`` when no root is bound."""
        self.calls.append(("any_hidden_referrer", (cls, slot), {}))
        if self._root is None:
            raise RuntimeError("this reader guards no root")
        return any(True for _ in self._matching(cls, {slot: self._root}, readable=False))

    def _matching(
        self, cls: type[BaseModel], equals: dict[str, object], *, readable: bool
    ) -> Iterator[str]:
        """The ids of the readable (or the unreadable) models of ``cls`` or a derived class holding ``equals``."""
        wanted = find_items(cls, equals)  # the real reader's order: items, values, root, slots
        refuse_values_not_of_the_slot(cls, wanted)
        self._refuse_after_the_values(cls, wanted)
        return (
            iri
            for iri, model in self._models.items()
            if isinstance(model, cls)
            and (iri not in self._unreadable) is readable
            and all(self._holds(model, slot, wants) for slot, wants in wanted.items())
        )

    def _refuse_after_the_values(
        self, cls: type[BaseModel], wanted: dict[str, list[object]]
    ) -> None:
        """The real reader's last refusals, in its order: a class that is no root, an unknown slot;
        then the fake's one limit, a ``Contains``."""
        if cls not in self._roots:
            raise ValueError(f"{cls.__name__} is not an aggregate root with a path")
        unknown = [slot for slot in wanted if slot not in cls.model_fields]
        if unknown:
            raise BadQuery(f"{unknown[0]} is not a slot of {cls.__name__}")
        contains = [s for s, items in wanted.items() if any(isinstance(i, Contains) for i in items)]
        if contains:
            raise NotImplementedError(
                f"the fake reader does not answer {contains[0]!r} (a Contains)"
            )

    @staticmethod
    def _holds(model: BaseModel, slot: str, wants: list[object]) -> bool:
        stored = getattr(model, slot)
        have = stored if isinstance(stored, list) else [] if stored is None else [stored]
        return all(want in have for want in wants)
