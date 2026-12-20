"""The views of a schema the service shares: one parse for every kit built over one file (PD-22)."""

import hashlib
import threading
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import load_schema

SERVICE_VIEWS = 8  # the most views the store keeps; the oldest used leaves first, and is freed
# One entry per resolved path, the least recently used first; an index, guarded by the lock. An entry
# is ``((size, sha256 of the bytes), view)``: the content decides, not the modification time, so a
# rewrite within the clock's step is a new key. Imported modules are not hashed, only the root file.
_SERVICE_STORE: OrderedDict[Path, tuple[tuple[int, str], SchemaView]] = OrderedDict()
_SERVICE_LOCK = threading.Lock()


def _content_key(resolved: Path) -> tuple[int, str] | None:
    """The size and sha256 of the file's bytes; ``None`` when it cannot be read."""
    try:
        content = resolved.read_bytes()
    except OSError:
        return None
    return len(content), hashlib.sha256(content).hexdigest()


def service_view(
    path: str | Path, *, load: Callable[[str | Path], SchemaView] = load_schema
) -> SchemaView:
    """The view of the schema at ``path``, shared by every caller until the file's content changes.

    The view is shared: never modify it (copy it or ``load_schema`` your own). ``generation_view``
    modifies the views it loads, so it never comes here. Up to ``SERVICE_VIEWS`` views are kept; a
    view the store drops (evicted or replaced) is freed by clearing ``SchemaView``'s caches.
    Only the root file is hashed, so an edit to a schema it imports is not seen until the store is
    cleared (RISK-2). A view is stored only if the file's key is the same after loading as before.

    Raises:
        Exception: Whatever ``load_schema`` raises for a missing or unreadable file, a file that is not
            a schema, or an import that is missing; nothing is stored then.
    """
    resolved = Path(path).resolve()
    key = _content_key(resolved)
    if key is None:
        return load(path)  # raises what load_schema raises; the error is the same
    with _SERVICE_LOCK:
        entry = _SERVICE_STORE.get(resolved)
        if entry is not None and entry[0] == key:
            _SERVICE_STORE.move_to_end(resolved)
            return entry[1]
        view = load(path)
        if _content_key(resolved) != key:
            return view  # the file changed while it loaded: the view may not match the key
        dropped = entry is not None
        _SERVICE_STORE[resolved] = (key, view)
        _SERVICE_STORE.move_to_end(resolved)
        while len(_SERVICE_STORE) > SERVICE_VIEWS:
            _SERVICE_STORE.popitem(last=False)
            dropped = True
        if dropped:
            _free_dropped_views()
        return view


def _free_dropped_views() -> None:
    """Clear every ``SchemaView`` method cache, so a view the store dropped is no longer pinned (#735).

    linkml-runtime's caches are ``lru_cache(None)`` per method, keyed on ``self``: a dropped view stays
    alive until they are cleared. They hold no per-view entry to remove, so all are cleared; the views
    still in use recompute what they ask for next.
    """
    for value in vars(SchemaView).values():
        clear = getattr(value, "cache_clear", None)
        if callable(clear):
            clear()


def clear_service_views() -> int:
    """Empty the store of shared views and free them; the number of views it held."""
    with _SERVICE_LOCK:
        held = len(_SERVICE_STORE)
        _SERVICE_STORE.clear()
        _free_dropped_views()
        return held
