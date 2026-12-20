"""The checks on the service's routes: a consumer route the toolkit's would shadow, and the file classes a consumer declines (D-3, D-13).

Imports nothing from ``route_assembly``, which imports ``route_keys`` from here.
"""

import re
from collections.abc import Collection, Iterable, Iterator, Sequence
from http import HTTPMethod

from fastapi.routing import iter_route_contexts
from starlette.routing import BaseRoute, compile_path

from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.schema.services.schema_roots import is_stored_file, stored_file_class

_GROUP_NAME = re.compile(r"\(\?P<\w+>")
FILES = "files"  # the family of the file routes
TENANT_DUMP = "tenant-dump"  # the family of the dump and restore routes

# the last path segment of a route of each declinable family; a family's task adds its own
_FAMILY_SEGMENTS = {
    "comments": "comments",
    "rp-comments": "comments",
    "assignees": "assignees",
    "assignments": "assignees",
    "self": "assignees",
    "rp-assignable": "assignees",
    "content": FILES,
    "dump": TENANT_DUMP,
    "restore": TENANT_DUMP,
}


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
