"""Packages and modules (R-1, PD-5, PD-14 as D-5 amends it): what a package's module is called and
which modules each module reaches by imports; where a package sits is ``packages.py``'s.

Pure functions over package paths; a path is the tuple of package names below the subtree package.
A package is its own module, whether or not it imports one that imports it (PD-8).
"""

import re
from collections.abc import Mapping

MAIN = "main"
PATH_SEPARATOR = "/"
SEGMENT_SEPARATOR = "__"
_NON_ALNUM = re.compile(r"[^a-z0-9]+")

ModulePath = tuple[str, ...]


def segment_name(segment: str) -> str:
    """A package name in module form: lower case, each run of other characters one underscore."""
    return _NON_ALNUM.sub("_", segment.lower())


def module_name(root_name: str, path: ModulePath) -> str:
    """``app_library__rare_books`` for ``(library, rare-books)``; the subtree package itself is ``app_main``."""
    tail = SEGMENT_SEPARATOR.join(segment_name(segment) for segment in path) or MAIN
    return f"{root_name}_{tail}"


def reachable(edges: Mapping[ModulePath, set[ModulePath]]) -> dict[ModulePath, set[ModulePath]]:
    """The modules each module reaches by imports, directly or through others (LinkML imports are transitive)."""
    reached: dict[ModulePath, set[ModulePath]] = {}
    for start in edges:
        seen: set[ModulePath] = set()
        pending = list(edges[start])
        while pending:
            node = pending.pop()
            if node not in seen:
                seen.add(node)
                pending.extend(edges.get(node, ()))
        seen.discard(start)
        reached[start] = seen
    return reached
