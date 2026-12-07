"""The ignore every test copy of the toy library passes to ``shutil.copytree``.

The toy's ``web/node_modules`` (installed by ``make typecheck-web``, about 150 MB) is never copied:
a copy per test filled ``/tmp`` (react-layer DD-4).
"""

import shutil
from collections.abc import Callable

NODE_MODULES = "node_modules"


def toy_ignore(*names: str) -> Callable[[str, list[str]], set[str]]:
    """An ``ignore`` for ``copytree`` that skips ``names`` and ``node_modules``."""
    return shutil.ignore_patterns(*names, NODE_MODULES)
