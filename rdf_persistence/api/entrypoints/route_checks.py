"""The checks on the service's routes: a consumer route the toolkit's would shadow, what a consumer declines, by family and file class (D-3, D-13), and what REST mounts for a model.

Imports nothing from ``route_assembly``, which imports ``route_keys`` from here.
"""

import re
from collections.abc import Callable, Collection, Iterable, Iterator, Sequence
from http import HTTPMethod
from typing import NamedTuple

from fastapi.routing import iter_route_contexts
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView
from starlette.routing import BaseRoute, compile_path

from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.discussion.services.discussion import COMMENT
from rdf_persistence.reference_collections.services.collection_shape import collection_classes
from rdf_persistence.schema.services.schema_roots import is_stored_file, stored_file_class

_GROUP_NAME = re.compile(r"\(\?P<\w+>")
COMMENTS = "comments"  # the family of the thread routes
ASSIGNEES = "assignees"  # the family of the assignee, assignment and assignable routes
FILES = "files"  # the family of the file routes
TENANT_DUMP = "tenant-dump"  # the family of the dump and restore routes
FAMILIES = frozenset({COMMENTS, ASSIGNEES, FILES, TENANT_DUMP})
"""The families of toolkit routes a consumer may decline with ``declined_routes`` (D-11)."""

# the last path segment of a route of each declinable family; a family's task adds its own
_FAMILY_SEGMENTS = {
    "comments": COMMENTS,
    "rp-comments": COMMENTS,
    "assignees": ASSIGNEES,
    "assignments": ASSIGNEES,
    "self": ASSIGNEES,
    "rp-assignable": ASSIGNEES,
    "content": FILES,
    "dump": TENANT_DUMP,
    "restore": TENANT_DUMP,
}


class Declined(NamedTuple):
    """What the consumer serves itself, so REST does not mount it: checked names (graphql-rest-coverage D-1)."""

    families: frozenset[str]
    file_classes: frozenset[str]


NOTHING_DECLINED = Declined(frozenset(), frozenset())


def mounts_file_routes(
    view: SchemaView, cls: ClassDefinition, declined: Declined, stored_file: str | None
) -> bool:
    """Whether REST mounts the file routes of the served class ``cls``; ``stored_file`` is ``stored_file_class(view)``."""
    if FILES in declined.families or cls.name in declined.file_classes:
        return False
    return is_stored_file(view, cls, stored_file=stored_file)


def mounts_comments(kit: ServiceKit, declined: Declined) -> bool:
    """Whether REST mounts the thread routes: the model has the class ``Comment``, as ``Discussion`` needs (split-the-api-kit D-7)."""
    return COMMENTS not in declined.families and kit.view.get_class(COMMENT) is not None


def follows_workflow(kit: ServiceKit, cls: ClassDefinition) -> bool:
    """Whether ``cls`` follows a workflow, its own or inherited.

    REST then mounts the moves made and, assignable or not, the changes of the assignees (D-48).
    """
    return kit.workflows.for_class(cls.name) is not None


def has_assignees(kit: ServiceKit, cls: ClassDefinition) -> bool:
    """Whether ``cls`` follows an assignable workflow: REST then mounts the put, take and drop of its assignees."""
    workflow = kit.workflows.for_class(cls.name)
    return workflow is not None and bool(workflow.assignable)


def mounts_assignees(kit: ServiceKit, families: frozenset[str]) -> bool:
    """Whether REST mounts the put, take and drop of some served class, and who may be assigned; ``families`` are the declined ones."""
    return ASSIGNEES not in families and some_served(kit, has_assignees)


def is_collection(kit: ServiceKit, cls: ClassDefinition) -> bool:
    """Whether ``cls`` is a collection: REST then mounts its members."""
    return cls.name in collection_classes(kit.view).values()


def some_served(kit: ServiceKit, holds: Callable[[ServiceKit, ClassDefinition], bool]) -> bool:
    """Whether ``holds`` is true of some served class."""
    return any(holds(kit, cls) for cls in kit.documents.aggregates.values())


def route_keys(routes: Sequence[BaseRoute]) -> Iterator[tuple[tuple[str, str], str]]:
    """``((method, compiled path), full path)`` of each route of ``routes``, mounts and routes with no method left out."""
    for context in iter_route_contexts(routes):
        if context.path is None or context.methods is None:
            continue
        pattern = _GROUP_NAME.sub("(", compile_path(context.path)[0].pattern)
        for method in sorted(context.methods):
            yield (method, pattern), context.path


def _served_file_classes(kit: ServiceKit) -> set[str]:
    """The names of the served root classes with the ``StoredFile`` mixin."""
    stored_file = stored_file_class(kit.view)
    return {
        cls.name
        for cls in kit.documents.aggregates.values()
        if is_stored_file(kit.view, cls, stored_file=stored_file)
    }


def checked_file_classes(
    kit: ServiceKit, declined_file_classes: Iterable[str], declined_routes: Collection[str]
) -> frozenset[str]:
    """The classes whose file routes the consumer serves itself, as a set (file-routes-per-class D-3).

    Raises:
        ValueError: A name is no served root class with the ``StoredFile`` mixin (the first, sorted,
            is named), or any name is given while ``declined_routes`` holds ``files``.
    """
    declined = frozenset(declined_file_classes)
    if unknown := sorted(declined - _served_file_classes(kit)):
        raise ValueError(
            f"declined_file_classes names {unknown[0]}, which is no served root class with the StoredFile mixin"
        )
    if declined and FILES in declined_routes:
        raise ValueError(
            f"declined_file_classes names {min(declined)}, but declined_routes holds {FILES!r}, "
            "which is declined as a family: name one or the other"
        )
    return declined


def _decline_hint(method: str, toolkit_path: str, file_routes: Collection[tuple[str, str]]) -> str:
    """How to serve a route of one's own on a toolkit route's path: the keyword that declines it, if there is one.

    A file route of a class (``file_routes``) is declined by the class or by the family, so it names both.
    """
    if (method, toolkit_path) in file_routes:
        return f"; decline it with declined_file_classes or declined_routes ({FILES!r})"
    if method == HTTPMethod.POST and toolkit_path.endswith("/transitions"):
        return "; decline it with declined_moves"
    if family := _FAMILY_SEGMENTS.get(toolkit_path.rsplit("/", 1)[-1]):
        return f"; decline it with declined_routes ({family!r})"
    return ""


def refuse_shadowed(
    routes: Sequence[BaseRoute],
    ours: Sequence[BaseRoute],
    file_routes: Collection[tuple[str, str]] = (),
) -> None:
    """Refuse a route after the toolkit's whose method and path repeat one of the toolkit's: it is never reached (DEC-3, DEC-4).

    ``file_routes`` are the ``(method, full path)`` of the file routes among ``ours``, for the hint.
    """
    last = next(i for i, route in enumerate(routes) if route is ours[-1])
    mine = dict(route_keys(ours))
    for key, path in route_keys(routes[last + 1 :]):
        if key in mine:
            raise ValueError(
                f"{key[0]} {path} repeats {mine[key]}, which the toolkit serves; "
                f"a route added after install_service is never reached{_decline_hint(key[0], mine[key], file_routes)}"
            )
