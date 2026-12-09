"""Which files ``--check`` calls stray: one level deep in a generated folder, nothing the run may leave there (#1007).

The positive case through the CLI is ``test_check_reports_a_file_added_to_the_layer``; here the rule
branches are driven on hand-built manifests, with no generation.
"""

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from rdf_persistence_generation.generated.rp_generation import (
    GenerationManifest,
    GenerationTarget,
    ManifestEntry,
)
from rdf_persistence_generation.manifest import write_manifest
from rdf_persistence_generation.strays import stray_files

pytestmark = pytest.mark.spec("rp-generation", "Stale or edited generated output is detected")

SHA = "0" * 64


@dataclass(frozen=True)
class Entry:
    """One target: where its manifest goes, its migrations folder and the outputs its manifest records."""

    python: str
    outputs: tuple[str, ...]
    migrations: str | None = None
    manifest: bool = True


@dataclass(frozen=True)
class Case:
    entries: tuple[Entry, ...]
    extra: tuple[str, ...] = ()
    gitignore: str | None = None
    stray: list[str] = field(default_factory=list)


CASES = {
    "clean folder": Case((Entry("a/gen", ("web/a.ts",)),)),
    "a stray file": Case(
        (Entry("a/gen", ("web/a.ts",)),), extra=("web/extra.ts",), stray=["web/extra.ts"]
    ),
    "a file in the migrations folder": Case(
        (Entry("a/gen", ("mig/schema.lock.json",), migrations="mig"),), extra=("mig/1__2.yaml",)
    ),
    "a file of another target in a shared folder": Case(
        (Entry("a/gen", ("web/a.ts",)), Entry("b/gen", ("web/b.ts",)))
    ),
    "a stray file beside two targets": Case(
        (Entry("a/gen", ("web/a.ts",)), Entry("b/gen", ("web/b.ts",))),
        extra=("web/extra.ts",),
        stray=["web/extra.ts"],
    ),
    "a target with no manifest": Case((Entry("a/gen", ("web/a.ts",), manifest=False),)),
    "a git-ignored file": Case(
        (Entry("a/gen", ("web/a.ts",)),), extra=("web/built.js",), gitignore="built.js\n"
    ),
}


def _target(entry: Entry) -> GenerationTarget:
    return GenerationTarget(
        schema=f"{entry.python}.yaml",
        package="p.gen",
        python=entry.python,
        migrations=entry.migrations,
    )


def _build(base: Path, case: Case) -> list[GenerationTarget]:
    (base / "pyproject.toml").write_text("", encoding="utf-8")
    targets = [_target(e) for e in case.entries]
    for entry, target in zip(case.entries, targets, strict=True):
        for name in entry.outputs:
            (base / name).parent.mkdir(parents=True, exist_ok=True)
            (base / name).write_text("x\n", encoding="utf-8")
        (base / entry.python).mkdir(parents=True, exist_ok=True)
        if entry.manifest:
            outputs = [ManifestEntry(path=n, sha256=SHA) for n in entry.outputs]
            write_manifest(target, base, GenerationManifest(linkml="", inputs=[], outputs=outputs))
    for name in case.extra:
        (base / name).parent.mkdir(parents=True, exist_ok=True)
        (base / name).write_text("x\n", encoding="utf-8")
    if case.gitignore is not None:
        subprocess.run(["git", "init", "-q"], cwd=base, check=True)
        (base / ".gitignore").write_text(case.gitignore, encoding="utf-8")
    return targets


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_stray_files_names_only_what_the_generator_may_not_leave(
    tmp_path: Path, case: Case
) -> None:
    targets = _build(tmp_path, case)
    reported = [
        p.message.split(" (")[0].removeprefix("stray file: ")
        for p in stray_files(targets, tmp_path)
    ]
    assert reported == case.stray, "exactly the stray files are reported, each once"
