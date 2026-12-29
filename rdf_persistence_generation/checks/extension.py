"""The extension check (model-extension D-7, rules E1 to E10): a declared extension of a toolkit class is one the toolkit can build.

A class with ``rp_extends: <Toolkit class>`` shares the toolkit class's IRI and only adds optional
slots, so the toolkit reads it as it reads the class (DEC-8). Another class below Comment is refused
when it is served at a path (E9), and so is a served class, or an extension of
Comment, that holds a comment in its body (E10).
"""

from collections.abc import Iterator
from pathlib import Path

from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.schema.services.schema_annotations import (
    annotation_text,
    flag,
    is_owned,
    is_tenant_root,
)
from rdf_persistence.schema.services.schema_families import concrete_members, extension_of
from rdf_persistence.schema.services.schema_roots import served_roots
from rdf_persistence.schema.services.schema_slots import declared_slot_names
from rdf_persistence_generation.generated.rp_generation import CheckProblem, HardRule
from rdf_persistence_generation.problems import rule_problem
from rdf_persistence_generation.technical_checks import METAMODEL_DIR

COMMENT = "Comment"  # the toolkit class whose audience limits who may read it

# E10: why a body may not hold a comment, and what to do instead
_HELD_IN_BODY = (
    "only the comment routes, which apply a comment's audience, serve one",
    "refer to the comment with a slot that is not owned, or drop the slot and use the comment routes",
)
_HELD_IN_COMMENT = (
    "the comment routes apply a comment's audience to a comment of its own",
    "refer to the other comment with a slot that is not owned, or post it as a comment of its own",
)


def _problem(cls: str, rule: str, reason: str) -> CheckProblem:
    return rule_problem(HardRule.EXTENSION, cls, f"{rule} {reason}")


def _is_toolkit(schema: SchemaDefinition) -> bool:
    source = schema.source_file
    return bool(source) and METAMODEL_DIR.resolve() in Path(str(source)).resolve().parents


def _toolkit_classes(view: SchemaView) -> set[str]:
    """The names of the classes the toolkit's metamodel defines."""
    view.imports_closure()
    return {
        str(name)
        for schema in view.schema_map.values()
        if _is_toolkit(schema)
        for name in schema.classes
    }


def _own_classes(view: SchemaView) -> set[str]:
    """The names of the classes the view reads from a schema of the application, one that reuses a toolkit class's name included."""
    # of two definitions of a name the view keeps the last, so the last schema decides here too
    read_from = {str(name): schema for schema in view.all_schema() for name in schema.classes}
    return {name for name, schema in read_from.items() if not _is_toolkit(schema)}


def _iri(view: SchemaView, cls: ClassDefinition) -> str:
    return str(view.get_uri(cls, expand=True))


def _identity_problems(
    view: SchemaView, cls: ClassDefinition, toolkit: set[str]
) -> list[CheckProblem]:
    """E1 to E4: the class it extends is a toolkit class that can be extended, is its ``is_a`` and has its IRI."""
    name, target = str(cls.name), str(annotation_text(cls, RpAnnotation.RP_EXTENDS))
    if target not in toolkit:
        return [
            _problem(
                name, "E1", f"extends {target}, which is not a class of the toolkit's metamodel"
            )
        ]
    base = view.get_class(target)
    problems = []
    if not flag(base, RpAnnotation.RP_EXTENSIBLE):
        problems.append(_problem(name, "E2", f"extends {target}, which is not rp_extensible"))
    if cls.is_a != target:
        problems.append(_problem(name, "E3", f"has is_a {cls.is_a}: it must be {target}"))
    if _iri(view, cls) != _iri(view, base):
        problems.append(
            _problem(
                name, "E4", f"has the class IRI {_iri(view, cls)}: it must be {_iri(view, base)}"
            )
        )
    return problems


def _redefined_problems(
    view: SchemaView, cls: ClassDefinition, inherited: set[str], inherited_iris: set[str]
) -> Iterator[CheckProblem]:
    """E5 for an own ``attributes`` entry named like an inherited slot (a ``slot_usage`` one is reported apart), E6 if its ``slot_uri`` is a slot IRI of the target."""
    name = str(cls.name)
    for slot_name in sorted((set(cls.attributes) & inherited) - set(cls.slot_usage)):
        yield _problem(name, "E5", f"redefines the inherited slot {slot_name} as an attribute")
        uri = cls.attributes[slot_name].slot_uri
        if uri and str(view.expand_curie(str(uri))) in inherited_iris:
            yield _problem(name, "E6", f"gives the own slot {slot_name} the IRI of a slot")


def _shape_problems(view: SchemaView, cls: ClassDefinition, target: str) -> Iterator[CheckProblem]:
    """E5 and E6: only optional own slots of IRIs of their own, no narrowing, mixins, path or abstract."""
    name = str(cls.name)
    inherited = {str(slot.name) for slot in view.class_induced_slots(target)}
    inherited_iris = {
        str(view.get_uri(slot, expand=True)) for slot in view.class_induced_slots(target)
    }
    for slot_name in sorted(set(cls.slot_usage) & inherited):
        yield _problem(name, "E5", f"narrows the inherited slot {slot_name} with slot_usage")
    yield from _redefined_problems(view, cls, inherited, inherited_iris)
    for slot_name in declared_slot_names(cls):
        if slot_name in inherited:
            continue
        slot = view.induced_slot(slot_name, name)
        if slot.required:
            yield _problem(name, "E5", f"has the required own slot {slot_name}: make it optional")
        if str(view.get_uri(slot, expand=True)) in inherited_iris:
            yield _problem(
                name, "E6", f"gives the own slot {slot_name} the IRI of a slot of {target}"
            )
    for present, what in (
        (cls.mixins, "mixins"),
        (annotation_text(cls, RpAnnotation.RP_PATH), "an rp_path"),
        (cls.abstract, "abstract: true"),
    ):
        if present:
            yield _problem(name, "E5", f"has {what}: an extension has none")


def declared_extensions(view: SchemaView) -> dict[str, str]:
    """Each toolkit class with a declared extension that passes E1 to E4, by name, with the extension's name."""
    toolkit = _toolkit_classes(view)
    return {
        str(annotation_text(cls, RpAnnotation.RP_EXTENDS)): str(cls.name)
        for cls in view.all_classes().values()
        if annotation_text(cls, RpAnnotation.RP_EXTENDS)
        and not _identity_problems(view, cls, toolkit)
    }


def _undeclared(
    view: SchemaView, cls: ClassDefinition, toolkit: set[str]
) -> Iterator[CheckProblem]:
    """E8: a subclass of an extensible toolkit class with its IRI, and no ``rp_extends``."""
    name = str(cls.name)
    if name in toolkit or annotation_text(cls, RpAnnotation.RP_EXTENDS):
        return
    for ancestor in view.class_ancestors(name, mixins=False)[1:]:
        base = view.get_class(ancestor)
        if (
            ancestor in toolkit
            and flag(base, RpAnnotation.RP_EXTENSIBLE)
            and _iri(view, cls) == _iri(view, base)
        ):
            yield _problem(
                name, "E8", f"shares the IRI of {ancestor} and is_a it: add rp_extends: {ancestor}"
            )


def _served_paths(view: SchemaView) -> dict[str, str]:
    """The ``rp_path`` of each root the generic routes serve, by class name; they serve no application data."""
    return {
        str(root.name): str(annotation_text(root, RpAnnotation.RP_PATH))
        for root in served_roots(view)
    }


def _served_comment(
    view: SchemaView, cls: ClassDefinition, paths: dict[str, str]
) -> Iterator[CheckProblem]:
    """E9: an application's class below the toolkit's Comment, by ``is_a`` or a mixin, with a path or a served ancestor.

    A comment is served by the comment routes only, which apply its audience.
    """
    name = str(cls.name)
    if annotation_text(cls, RpAnnotation.RP_EXTENDS):
        return
    ancestors = [str(ancestor) for ancestor in view.class_ancestors(name)]
    served = next((paths[ancestor] for ancestor in ancestors if ancestor in paths), None)
    if served and COMMENT in ancestors:
        yield _problem(
            name,
            "E9",
            f"is a {COMMENT} served at the path {served}, but only the comment routes, which apply a "
            f"comment's audience, serve one: declare it with rp_extends: {COMMENT}, the class IRI of "
            f"{COMMENT} and no rp_path; only one class may extend {COMMENT}: give it the slots of all "
            "your comment classes, as optional slots",
        )


def _held_kinds(view: SchemaView, slot: SlotDefinition) -> list[str]:
    """The classes the value of an owned slot may be, those of an ``any_of`` too; none for another slot, served as an IRI."""
    if not is_owned(slot):
        return []
    ranges = [name for name in view.slot_range_as_union(slot) if name in view.all_classes()]
    return [kind for name in ranges for kind in (name, *concrete_members(view, name))]


def _is_comment(view: SchemaView, name: str) -> bool:
    return COMMENT in view.class_ancestors(name)


def _served_bodies(view: SchemaView) -> Iterator[tuple[str, str]]:
    """Each class whose body a route serves, with the served class's name: the tenant's roots and the declared extension of Comment.

    Another comment is left out: with a path it is refused by E9, without one no route serves it.
    """
    tenant_roots = [cls for cls in view.all_classes().values() if is_tenant_root(cls)]
    for root in [*served_roots(view), *tenant_roots]:
        for kind in concrete_members(view, str(root.name)):
            if not _is_comment(view, kind):
                yield kind, str(root.name)
    extension = extension_of(view, COMMENT)
    if extension != COMMENT:
        yield extension, extension


def _body_classes(view: SchemaView) -> dict[str, str]:
    """Each class in a served body, a part at any depth too, with the served class's name; a held comment is none."""
    found: dict[str, str] = {}
    for kind, served in _served_bodies(view):
        waiting = [kind]
        while waiting:
            name = waiting.pop()
            if name in found:
                continue
            found[name] = served
            for slot in view.class_induced_slots(name):
                held = _held_kinds(view, slot)
                waiting.extend(part for part in held if not _is_comment(view, part))
    return found


def _held_comments(view: SchemaView) -> Iterator[CheckProblem]:
    """E10: a class in a served body holds a comment, whose audience only the comment routes apply."""
    for holder, served in _body_classes(view).items():
        reason, advice = _HELD_IN_COMMENT if _is_comment(view, served) else _HELD_IN_BODY
        for slot in view.class_induced_slots(holder):
            comments = [kind for kind in _held_kinds(view, slot) if _is_comment(view, kind)]
            if comments:
                yield _problem(
                    holder,
                    "E10",
                    f"holds the {COMMENT} class {comments[0]} in its slot {slot.name}, in the body of "
                    f"{served}, but {reason}: {advice}",
                )


def extension_problems(view: SchemaView) -> Iterator[CheckProblem]:
    """One problem for each rule E1 to E10 the view breaks: ``E<n> <reason>``, the class as the element."""
    toolkit = _toolkit_classes(view)
    own, paths = _own_classes(view), _served_paths(view)
    toolkit_comment = COMMENT in toolkit and COMMENT not in own  # an application may have its own
    classes = sorted(view.all_classes().values(), key=lambda cls: str(cls.name))
    extenders: dict[str, list[str]] = {}
    for cls in classes:
        yield from _undeclared(view, cls, toolkit)
        if toolkit_comment and str(cls.name) in own:
            yield from _served_comment(view, cls, paths)
        target = annotation_text(cls, RpAnnotation.RP_EXTENDS)
        if target is None:
            continue
        extenders.setdefault(target, []).append(str(cls.name))
        yield from _identity_problems(view, cls, toolkit)
        if target in toolkit:
            yield from _shape_problems(view, cls, target)
    for target, names in extenders.items():
        for second in names[1:]:
            yield _problem(second, "E7", f"also extends {target}, which {names[0]} extends")
    if toolkit_comment:
        yield from _held_comments(view)
