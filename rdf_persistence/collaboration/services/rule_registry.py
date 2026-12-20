"""The keyed rule registry the three rule registries extend (aggregate-validators PD-2, PD-3; split-the-themes D-7).

A rule is keyed by a class name; the registry checks the keys against the schema once, at start-up,
and selects the rules of a root by the types it carries. ``RuleRegistry`` holds what the three share;
``RootRuleRegistry`` adds what the two validator registries share.
"""

from collections.abc import Iterable, Mapping, Sequence
from enum import StrEnum
from pathlib import Path
from typing import Any

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.collaboration.services.aggregate_reader import Reader
from rdf_persistence.collaboration.services.file_reads import FileReads
from rdf_persistence.collaboration.services.rule_types import AggregateReader, Decode
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema_roots import root_classes
from rdf_persistence.schema.services.schema_slots import own_classes, own_schemas
from rdf_persistence.schema.services.specificity import most_specific


class RuleKind(StrEnum):
    """The kind of a rule, as the messages about it print it."""

    AGGREGATE_VALIDATOR = "aggregate validator"
    DELETE_VALIDATOR = "delete validator"
    WRITE_TRANSFORMER = "write transformer"


def named_types(type_iris: Iterable[str], names: Mapping[str, str]) -> list[str]:
    return sorted({iri for iri in type_iris if iri in names})


def model_class(type_iris: Iterable[str], names: Mapping[str, str], view: SchemaView) -> str | None:
    """The one root type every other lies below on an ``is_a`` chain; None when none (D-8)."""
    return most_specific(
        view,
        [names[iri] for iri in named_types(type_iris, names)],
        family_iris=lambda n: {
            URIRef(iri(view, d)) for d in view.class_descendants(n, mixins=False)
        },
        unrelated="none",
    )


def select[Rule](
    root_iri: str,
    type_iris: Iterable[str],
    names: Mapping[str, str],
    view: SchemaView,
    rules: Mapping[str, tuple[Rule, ...]],
) -> tuple[str, tuple[Rule, ...]] | None:
    """The model class and rules of the root ``root_iri``; None when no rule applies (PD-3)."""
    types = named_types(type_iris, names)
    chosen = model_class(types, names, view)
    if chosen is None:
        if any(type_iri in rules for type_iri in types):
            raise InvalidBody(
                f"{root_iri} has root types on two lines: {', '.join(sorted(names[i] for i in types))}"
            )
        return None
    found = rules.get(iri(view, chosen))
    return None if found is None else (chosen, found)


def checked_roots(
    view: SchemaView,
    mapping: Mapping[str, Sequence[Any]],
    folder: Path,
    kind: RuleKind,
) -> set[str]:
    """The names of the roots of ``folder``, after checking every key and rule of ``mapping``."""
    own = {cls.name for cls in own_classes(own_schemas(view, folder))}
    roots = {cls.name for cls in root_classes(view, folder)}
    for key, rules in mapping.items():
        check_key(view, key, own, roots)
        check_callable(key, rules, kind)
    return roots


def iri(view: SchemaView, name: str) -> str:
    return str(view.get_uri(name, expand=True))


def chain(view: SchemaView, name: str) -> list[str]:
    """The ``is_a`` ancestors of ``name`` and itself, most general first, mixins left out."""
    return list(reversed(view.class_ancestors(name, mixins=False)))


def gather[Rule](chain: list[str], mapping: Mapping[str, Sequence[Rule]]) -> tuple[Rule, ...]:
    return tuple(rule for ancestor in chain for rule in mapping.get(ancestor, ()))


def check_callable(key: str, rules: Sequence[object], kind: RuleKind) -> None:
    for rule in rules:
        if not callable(rule):
            raise TypeError(f"the {kind} for {key} is not callable: {rule!r}")


def check_key(view: SchemaView, key: str, own: set[str], roots: set[str]) -> None:
    """Refuse a key that is not an application class a root derives from, naming the key and why."""
    cls = view.get_class(key)
    if cls is None:
        raise ValueError(f"{key}: not a class of the schema")
    if cls.mixin:
        raise ValueError(f"{key}: a mixin")
    if key not in own:
        raise ValueError(f"{key}: a toolkit class")
    if not roots.intersection(view.class_descendants(key, mixins=False)):
        raise ValueError(f"{key}: no root derives from it")


class RuleRegistry[Rule]:
    """The rules of a service keyed by class, checked against the schema (PD-2).

    Raises:
        ValueError: A key is not a class, is a mixin, is a toolkit class, or no root derives from it;
            the message names the key and the reason.
        TypeError: A rule is not callable; the message names the key.
    """

    def __init__(
        self,
        view: SchemaView,
        mapping: Mapping[str, Sequence[Rule]],
        folder: Path,
        *,
        kind: RuleKind,
    ) -> None:
        roots = checked_roots(view, mapping, folder, kind)
        chains = {iri(view, name): chain(view, name) for name in roots}
        self._view = view
        self._mapping = mapping
        self._names = {iri(view, name): name for name in roots}
        self._class_names = {iri(view, name): name for name in view.all_classes()}
        gathered = {key: gather(line, mapping) for key, line in chains.items()}
        self._rules = {key: found for key, found in gathered.items() if found}

    def applies_to(self, cls_name: str) -> bool:
        """Whether a key is the class, one of its ancestors or one of its descendants."""
        view = self._view
        kin = {*view.class_ancestors(cls_name, mixins=False)}
        kin.update(view.class_descendants(cls_name, mixins=False))
        return any(key in kin for key in self._mapping)

    def model_class(self, type_iris: Iterable[str]) -> str | None:
        """The class name to decode a root typed ``type_iris`` as; None when its root types name none.

        None also when they lie on two lines: no single class decodes such a root.
        """
        return model_class(type_iris, self._names, self._view)


class RootRuleRegistry[Rule](RuleRegistry[Rule]):
    """The registry of rules that run on a root: selected per root, read through a ``Reader``."""

    def __init__(
        self,
        view: SchemaView,
        mapping: Mapping[str, Sequence[Rule]],
        folder: Path,
        files: FileReads | None,
        *,
        kind: RuleKind,
    ) -> None:
        super().__init__(view, mapping, folder, kind=kind)
        self._files = files

    @property
    def has_rules(self) -> bool:
        """Whether any rule is registered; with none, a guarded write or removal costs nothing (G-4)."""
        return bool(self._rules)

    def select(
        self, root_iri: str, type_iris: Iterable[str]
    ) -> tuple[str, tuple[Rule, ...]] | None:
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
        """The reader for one write or removal: it answers for ``session``'s caller and sees what
        ``context`` collected.

        ``decode`` turns a root's graph into its model; ``root`` is the IRI the write guards, which
        ``any_hidden_referrer`` asks about (None: that call is refused).
        """
        return Reader(
            session, context, self._class_names, decode, self.model_class, root, self._files
        )
