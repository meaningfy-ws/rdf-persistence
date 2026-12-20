"""The key checks and the chains the three rule registries share (aggregate-validators PD-2, PD-3).

A rule is keyed by a class name; these functions check the keys against the schema and select the rules
of a root by the types it carries.
"""

from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from linkml_runtime.utils.schemaview import SchemaView
from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.schema.services.schema_roots import root_classes
from rdf_persistence.schema.services.schema_slots import own_classes, own_schemas
from rdf_persistence.schema.services.specificity import most_specific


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
    kind: str = "aggregate validator",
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


def check_callable(key: str, rules: Sequence[object], kind: str) -> None:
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
