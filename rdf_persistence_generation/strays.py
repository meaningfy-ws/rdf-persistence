"""The files in a generated folder that the generator did not write (#1007); a ``--check`` report only."""

import subprocess
from collections.abc import Iterable
from pathlib import Path

from rdf_persistence_generation.config import migrations_folder
from rdf_persistence_generation.generated.rp_generation import CheckProblem, GenerationTarget
from rdf_persistence_generation.manifest import manifest_path, recorded_outputs_of, recorded_path

BYTECODE_SUFFIX = ".pyc"


def _ignored_by_git(files: list[Path], base: Path) -> set[Path]:
    """The files git ignores (build output, ``node_modules``); none when ``base`` is not in a git work tree."""
    try:
        done = subprocess.run(
            ["git", "check-ignore", "--stdin", "-z"],
            input="\0".join(str(f) for f in files),
            cwd=base,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return set()
    return {Path(p) for p in done.stdout.split("\0") if p}


def _known_of(target: GenerationTarget, base: Path) -> set[Path]:
    """The recorded outputs of ``target`` and its manifest, resolved; none without a readable manifest."""
    manifest = manifest_path(target, base)
    outputs = {p.resolve() for p in recorded_outputs_of(manifest)}
    return outputs | {manifest.resolve()} if outputs else set()


def _generated_folders(targets: list[GenerationTarget], base: Path, known: set[Path]) -> list[Path]:
    """The folders holding a recorded output; not a migrations folder, where people write steps."""
    authored = {(base / m).resolve() for t in targets if (m := migrations_folder(t))}
    return sorted(f for f in {file.parent for file in known} - authored if f.is_dir())


def _unknown_files(folders: list[Path], known: set[Path]) -> list[Path]:
    """The files of ``folders`` (not below them) that are not ``known`` and not bytecode."""
    files = {f for d in folders for f in d.iterdir() if f.is_file() and f.suffix != BYTECODE_SUFFIX}
    return sorted(files - known)


def _not_ignored(files: list[Path], base: Path) -> list[Path]:
    ignored = _ignored_by_git(files, base) if files else set()
    return [f for f in files if f not in ignored]


def stray_files(targets: Iterable[GenerationTarget], base: Path) -> list[CheckProblem]:
    """One problem per file in a generated folder that the generator did not write, in order, once.

    A generated folder is one that holds a recorded output of any target, but for a target's migrations
    folder, where people write the migration steps beside the generated lock. What the targets record
    together is known, so a folder two targets share reports neither's files. Bytecode and git-ignored
    files are not content. This is a ``--check`` report only: a stray file leaves the generated code
    fresh, so the pytest freshness guard (``stale_targets``) does not stop a session on it.
    """
    targets = list(targets)
    known = set().union(*(_known_of(t, base) for t in targets))
    folders = _generated_folders(targets, base, known)
    strays = _not_ignored(_unknown_files(folders, known), base)
    return [
        CheckProblem(
            message=f"stray file: {recorded_path(f, base)} (not written by the generator; delete it)"
        )
        for f in strays
    ]
