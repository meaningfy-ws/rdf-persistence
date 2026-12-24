"""What git says to ``changed_tests``: the files changed against a base or a commit, and the seed's commit."""

import re
import subprocess
from pathlib import Path

from rdf_persistence_test_control.selection_files import SEED_COMMIT

SHA_FORM = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


# nosemgrep: mfy-exception-outside-exceptions-module -- the failure of this module's git calls, imported with them (D-4)
class GitError(Exception):
    """Git is missing, this is not a checkout, or the base does not exist."""


def git(*args: str) -> str:
    try:
        done = subprocess.run(["git", *args], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or str(error)
        raise GitError(f"git {' '.join(args)}: {detail.strip()}") from error
    return done.stdout


def changed_files(base: str) -> list[str]:
    """Files changed against the merge base with `base`: committed, uncommitted, untracked."""
    try:
        merge_base = git("merge-base", "--end-of-options", "HEAD", base).strip()
    except GitError as error:
        raise GitError(f"{error} (is `{base}` a local branch? try BASE=origin/{base})") from error
    tracked = git("diff", "--name-only", "-z", "--no-renames", merge_base).split("\0")
    untracked = git("ls-files", "-z", "--others", "--exclude-standard").split("\0")
    return sorted({*tracked, *untracked} - {""})


def changed_since(commit: str) -> list[str]:
    """Files that differ from `commit` itself: committed, uncommitted, untracked (PD-8)."""
    tracked = git("diff", "--name-only", "-z", "--no-renames", commit).split("\0")
    untracked = git("ls-files", "-z", "--others", "--exclude-standard").split("\0")
    return sorted({*tracked, *untracked} - {""})


def seed_commit(root: Path) -> str | None:
    """The sha the seed ran on, or None: missing, unreadable, or not 40 or 64 lower-case hex."""
    try:
        text = (root / SEED_COMMIT).read_text().strip()
    except (OSError, UnicodeDecodeError):
        return None
    return text if SHA_FORM.fullmatch(text) else None
