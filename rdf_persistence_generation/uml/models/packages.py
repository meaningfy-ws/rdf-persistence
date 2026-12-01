"""Package paths and exclusion (DEC-2, PD-5): the one owner both the reader and the converter call.

Pure functions. A path text joins package names with ``PATH_SEPARATOR``; an exclusion matches a
path when it is the path, below it, or (being a tail of a path) below that tail.
"""

from collections.abc import Mapping
from typing import Final

from rdf_persistence_generation.generated.rp_generation import (
    UmlModel,
    UmlPackage,
    UmlPackagePath,
    UmlSettings,
)

PATH_SEPARATOR: Final = "/"


def leaf_of(path: str) -> str:
    """The last package name of a path text; the text itself when it has no separator."""
    return path.rsplit(PATH_SEPARATOR, 1)[-1]


def chain(
    package_id: int,
    parent_of: Mapping[int, int | None],
    name_of: Mapping[int, str],
) -> tuple[str, ...]:
    """The names from the top package down to ``package_id``; a parent loop ends the walk."""
    names: list[str] = []
    seen: set[int] = set()
    current: int | None = package_id
    while current is not None and current in name_of and current not in seen:
        seen.add(current)
        names.append(name_of[current])
        current = parent_of.get(current)
    return tuple(reversed(names))


def is_within(path: str, base: str) -> bool:
    """Whether ``path`` is ``base``, below it, or (``base`` being a tail of a path) below its tail."""
    return f"/{base}/" in f"/{path}/"


def is_excluded(full: tuple[str, ...], below: tuple[str, ...], excluded: list[str]) -> bool:
    texts = (PATH_SEPARATOR.join(full), PATH_SEPARATOR.join(below))
    return any(is_within(text, path) for path in excluded for text in texts if text)


def is_converted(path: str, root: str, excluded: tuple[str, ...]) -> bool:
    """Whether the package at ``path`` is the subtree package or below it, and not excluded."""
    below_root = path == root or path.startswith(f"{root}{PATH_SEPARATOR}")
    return below_root and not any(is_within(path, base) for base in excluded)


def subtree_root(
    converted: Mapping[int, UmlPackage], fulls: Mapping[int, tuple[str, ...]]
) -> tuple[str, ...] | None:
    """The path of the subtree package: the converted package whose parent is not converted.

    The reader lists the subtree package first and none of its ancestors, so the root is found by
    its place in the list, not by matching the ``--package`` text, which may be a name or a path.
    """
    tops = sorted(
        fulls[package_id]
        for package_id, package in converted.items()
        if package.parent_id not in converted
    )
    return tops[0] if tops else None


def package_paths(model: UmlModel, settings: UmlSettings) -> dict[int, UmlPackagePath]:
    """The packages of the subtree, each with its path below the subtree package and its exclusion.

    The outside packages (D-17) are laid out with the converted ones, so a path under an
    ``--exclude-package`` is told from one that is simply outside the subtree.
    """
    by_id = _all_packages(model)
    parent_of = {package_id: package.parent_id for package_id, package in by_id.items()}
    name_of = {package_id: package.name for package_id, package in by_id.items()}
    fulls = {package_id: chain(package_id, parent_of, name_of) for package_id in by_id}
    root = subtree_root({p.package_id: p for p in model.uml_packages or []}, fulls)
    excluded = list(settings.exclude_packages or [])
    return {
        package_id: _path_below(full, root, by_id[package_id].note, excluded)
        for package_id, full in fulls.items()
        if root is not None and full[: len(root)] == root
    }


def _all_packages(model: UmlModel) -> dict[int, UmlPackage]:
    packages = [*(model.uml_packages or []), *(model.uml_outside_packages or [])]
    return {package.package_id: package for package in packages}


def _path_below(
    full: tuple[str, ...], root: tuple[str, ...] | None, note: str | None, excluded: list[str]
) -> UmlPackagePath:
    below = full[len(root or ()) :]
    return UmlPackagePath(
        below=list(below), is_excluded=is_excluded(full, below, excluded), note=note
    )
