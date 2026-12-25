"""The per-machine cache of green seeds (test-time-cuts PD-2): where it is, how an entry is named, how
one is stored and how the oldest are evicted. ``selection_data`` swaps and restores through it.
"""

import hashlib
import os
import shutil
import sys
import time
from pathlib import Path

from rdf_persistence_test_control.selection_files import current_packages, delete

ENTRY_SUFFIX = ".testmondata"
DIGEST_LENGTH = 16
KEPT_ENTRIES = 8
TEMPORARY_MAX_AGE = 600  # seconds: an older ``<entry>.<pid>.tmp`` is left by an interrupted store


def default_cache_dir() -> Path:
    """``seeds/`` beside the queue's lock, so ``XDG_CACHE_HOME`` moves both."""
    # The directory of ``run_queue.lock_path``, repeated here: this module may import only
    # ``selection_files`` among the test-control modules, never a tool face such as ``run_queue``
    # (``test-control-parts`` contract; ``test_test_control_imports.py``: a consumer may lack them).
    cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")  # noqa: TID251 -- the cache location is this module's config boundary
    return Path(cache) / "meaningfy" / "seeds"


def entry_name(commit: str, packages: str) -> str:
    """The cache entry of a commit and a package string: ``<commit>-<digest>.testmondata``."""
    digest = hashlib.sha256(packages.encode()).hexdigest()[:DIGEST_LENGTH]
    return f"{commit}-{digest}{ENTRY_SUFFIX}"


def store(seed: Path, commit: str, cache_dir: Path | None = None) -> None:
    """Copy the folded ``seed`` into the cache as the entry of ``commit``, then keep the newest few.

    The copy goes to a per-process temporary file and is renamed whole, so a reader or a second
    store never sees half an entry. Raises ``OSError`` when the cache cannot be written.
    """
    cache = cache_dir or default_cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    entry = cache / entry_name(commit, current_packages())
    temporary = cache / f"{entry.name}.{os.getpid()}.tmp"
    try:
        shutil.copyfile(seed, temporary)  # a new mtime, so eviction by age works
        os.replace(temporary, entry)
    finally:
        temporary.unlink(missing_ok=True)
    try:
        _evict(cache)
    except OSError as error:  # the entry is stored; only the housekeeping failed
        print(f"cannot evict old seeds from the cache: {error}", file=sys.stderr)


def _mtime(path: Path) -> float | None:
    """The modification time of ``path``; ``None`` when a concurrent store evicted it meanwhile."""
    try:
        return path.stat().st_mtime
    except FileNotFoundError:
        return None


def _evict(cache: Path) -> None:
    """Keep the newest ``KEPT_ENTRIES`` entries; delete the temporary files of interrupted stores."""
    timed = [(p, _mtime(p)) for p in cache.glob(f"*{ENTRY_SUFFIX}")]
    entries = sorted(((m, p) for p, m in timed if m is not None), reverse=True)
    delete(*(p for _, p in entries[KEPT_ENTRIES:]))
    oldest_in_progress = time.time() - TEMPORARY_MAX_AGE
    stale = [
        p for p in cache.glob(f"*{ENTRY_SUFFIX}.*.tmp") if (_mtime(p) or 0) < oldest_in_progress
    ]
    delete(*stale)


def store_or_warn(seed: Path, commit: str, cache_dir: Path | None) -> None:
    try:
        store(seed, commit, cache_dir)
    except OSError as error:
        print(
            f"cannot store the seed in the cache, it stays in this worktree: {error}",
            file=sys.stderr,
        )
