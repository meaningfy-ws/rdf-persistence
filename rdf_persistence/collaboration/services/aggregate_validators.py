"""Aggregate validators: a consumer's rules on the write of a root (aggregate-validators PD-1 to PD-3, PD-7).

A rule is registered for a class of the consumer's schema and runs on every guarded add and replace of a
root of that class or of a class derived from it. It refuses by raising ``InvalidBody``; it may be async and
may ask the reader for the classes of the aggregates the root names. ``AggregateValidators`` checks the keys
once, at start-up, and answers which rules apply to a root.

Delete rules (aggregate-guards D-5 to D-8) are keyed the same way and run, as ``(old, principal, reader)``,
on every removal of a root through a transaction; they refuse by raising ``Refused``, which the generic delete answers as the 409 ``refused`` problem
with the message as its ``detail``.
"""

from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import cast

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import BaseModel

from rdf_persistence.collaboration.services.aggregate_reader import Reader
from rdf_persistence.collaboration.services.file_reads import FileReads
from rdf_persistence.collaboration.services.rule_keys import (
    chain,
    checked_roots,
    gather,
    iri,
    model_class,
    select,
)
from rdf_persistence.collaboration.services.rule_types import (
    AggregateReader,
    AggregateValidator,
    Decode,
    DeleteSelection,
    DeleteValidator,
    Selection,
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session


class AggregateValidators:
    """The rules of a service, keyed by class, checked against the schema (PD-2) and selected per root (PD-3).

    Raises:
        ValueError: A key is not a class, is a mixin, is a toolkit class, or no root derives from it;
            the message names the key and the reason.
        TypeError: A rule is not callable; the message names the key.
    """

    def __init__(
        self,
        view: SchemaView,
        mapping: Mapping[str, Sequence[AggregateValidator]],
        folder: Path,
        files: FileReads | None = None,
    ) -> None:
        roots = checked_roots(view, mapping, folder)
        chains = {iri(view, name): chain(view, name) for name in roots}
        self._files = files
        self._view = view
        self._names = {iri(view, name): name for name in roots}
        self._class_names = {iri(view, name): name for name in view.all_classes()}
        gathered = {key: gather(line, mapping) for key, line in chains.items()}
        self._rules = {key: found for key, found in gathered.items() if found}

    @property
    def has_rules(self) -> bool:
        """Whether any rule is registered; with none, a guarded write costs nothing (G-4)."""
        return bool(self._rules)

    def select(self, root_iri: str, type_iris: Iterable[str]) -> Selection | None:
        """The rules for the root at ``root_iri`` typed ``type_iris``; None when no rule applies.

        Takes every type of the root that is a root class. They must lie on one ``is_a`` chain; the most
        specific one is the model class and its chain gives the rules.

        Raises:
            InvalidBody: The types are on two lines and a rule applies to one of them, so a client cannot
                pick a type that escapes a rule.
        """
        return select(root_iri, type_iris, self._names, self._view, self._rules)

    def reader(
        self, session: Session, context: GuardContext, decode: Decode, root: str | None = None
    ) -> AggregateReader:
        """The reader for one write: it answers for ``session``'s caller and sees what ``context`` collected.

        ``decode`` turns a root's graph into its model; ``root`` is the IRI the write guards, which
        ``any_hidden_referrer`` asks about (None: that call is refused).
        """
        return Reader(
            session, context, self._class_names, decode, self.model_class, root, self._files
        )

    def model_class(self, type_iris: Iterable[str]) -> str | None:
        """The class name to decode a root typed ``type_iris`` as; None when its root types name none.

        None also when they lie on two lines: no single class decodes such a root.
        """
        return model_class(type_iris, self._names, self._view)


def aggregate_rules[M: BaseModel](
    cls: type[M],
    *rules: Callable[[BaseModel | None, M, Principal, AggregateReader], Awaitable[None] | None],
) -> tuple[str, tuple[AggregateValidator, ...]]:
    """The entry for ``cls`` in the rules mapping, with the rules typed for ``cls`` (consumer-write-rules PD-11).

    ``new`` is typed ``M``: the guard decodes the new root as its most specific root class, which is
    ``cls`` or derives from it. ``old`` is typed ``BaseModel | None``: a stored root is decoded by its
    stored types, so a replace that moves it to a derived class hands that class's rule an ``old`` of the
    class it was stored as; a rule narrows it with ``isinstance``.
    """
    # the one cast of the toolkit: the guard hands each rule a root of ``cls`` or a derived class
    return cls.__name__, cast(tuple[AggregateValidator, ...], rules)


def delete_rules[M: BaseModel](
    cls: type[M],
    *rules: Callable[[M, Principal, AggregateReader], Awaitable[None] | None],
) -> tuple[str, tuple[DeleteValidator, ...]]:
    """The entry for ``cls`` in the delete rules mapping, with the rules typed for ``cls`` (PD-11).

    ``old`` is typed ``M``: a removal selects the rules by the stored root's own types.
    """
    # the same cast: the selection by the stored root's types makes ``old`` an ``M``
    return cls.__name__, cast(tuple[DeleteValidator, ...], rules)


class DeleteValidators:
    """The delete rules of a service, keyed by class, checked against the schema and selected per root
    (aggregate-guards D-6). They share the key checks and the chains with ``AggregateValidators``.

    Raises:
        ValueError: A key is not a class, is a mixin, is a toolkit class, or no root derives from it;
            the message names the key and the reason.
        TypeError: A rule is not callable; the message names the key.
    """

    def __init__(
        self,
        view: SchemaView,
        mapping: Mapping[str, Sequence[DeleteValidator]],
        folder: Path,
        files: FileReads | None = None,
    ) -> None:
        roots = checked_roots(view, mapping, folder, "delete validator")
        chains = {iri(view, name): chain(view, name) for name in roots}
        self._files = files
        self._view = view
        self._names = {iri(view, name): name for name in roots}
        self._class_names = {iri(view, name): name for name in view.all_classes()}
        gathered = {key: gather(line, mapping) for key, line in chains.items()}
        self._rules = {key: found for key, found in gathered.items() if found}

    @property
    def has_rules(self) -> bool:
        """Whether any rule is registered; with none, a removal costs nothing (G-4)."""
        return bool(self._rules)

    def select(self, root_iri: str, type_iris: Iterable[str]) -> DeleteSelection | None:
        """The delete rules for the root at ``root_iri`` typed ``type_iris``; None when none applies.

        Raises:
            InvalidBody: The types are on two lines and a rule applies to one of them, so a client cannot
                pick a type that escapes a rule.
        """
        return select(root_iri, type_iris, self._names, self._view, self._rules)

    def reader(
        self, session: Session, context: GuardContext, decode: Decode, root: str | None = None
    ) -> AggregateReader:
        """The reader for one removal: it answers for ``session``'s caller and sees what ``context`` holds.

        ``root`` is the IRI the removal guards (None: ``any_hidden_referrer`` is refused).
        """
        return Reader(
            session, context, self._class_names, decode, self.model_class, root, self._files
        )

    def model_class(self, type_iris: Iterable[str]) -> str | None:
        """The class name to decode a root typed ``type_iris`` as; None when its root types name none."""
        return model_class(type_iris, self._names, self._view)
