"""The pure planner of ``changed_tests``: what a project's classifier selects for the changed paths,
and the pytest runs that follow. No git, no lock, no process.
"""

from collections.abc import Callable, Collection, Sequence
from typing import Protocol

from rdf_persistence.testkit.generated.rp_testkit import (
    ChangedSelection,
    ChangedTestsInvocation,
    ChangedTestsLayout,
    ChangedTestsPlan,
)

# The same distribution as the Makefile's PARALLEL: tests in one xdist_group share a worker.
DIST = ("--dist", "loadgroup")
TESTMON = ("--testmon", "--testmon-nocollect", "--testmon-forceselect")
NO_DATA_HINT = "no test selection data in this worktree: run make test-seed"


class Classifier(Protocol):
    """What a project says about a changed path."""

    def classify(self, path: str) -> ChangedSelection:
        """What one changed path selects, hints and falls back on."""
        ...

    def is_testmon_visible(self, path: str) -> bool:
        """Whether testmon tracks the file, so its selection covers a change to it."""
        ...


def _covered_hint(path: str) -> str:
    return f"{path}: unchanged since the seed; its selection data covers it"


def select(
    paths: Sequence[str],
    existing: Callable[[str], bool],
    classifier: Classifier,
    *,
    since_seed: Collection[str] | None = None,
) -> ChangedSelection:
    """The selection for changed paths; `existing` says whether a selected path is still there.

    With `since_seed` (the paths that differ from the seed's commit), the fallback reasons of a path
    not in it become hints: the seed ran with that file as it is (PD-8).
    """
    chosen: set[str] = set()  # strings, never models: a model is not hashable (RISK-3)
    hints: list[str] = []
    reasons: list[str] = []
    for path in paths:
        one = classifier.classify(path)
        chosen.update(one.paths)
        hints += one.hints
        if since_seed is None or path in since_seed:
            reasons += one.fallback_reasons
        else:
            hints += [_covered_hint(path) for _ in one.fallback_reasons]
        reasons += [
            f"{path}: {folder} does not exist; run make test-fast"
            for folder in one.paths
            if folder.endswith("/") and not existing(folder)
        ]
    return ChangedSelection(paths=_kept(chosen, existing), hints=hints, fallback_reasons=reasons)


def _kept(chosen: set[str], existing: Callable[[str], bool]) -> list[str]:
    """The chosen paths that still exist and lie in no other chosen folder, sorted."""
    folders = [p for p in chosen if p.endswith("/")]
    return sorted(
        p for p in chosen if existing(p) and not any(p != f and p.startswith(f) for f in folders)
    )


def _is_extra_file(path: str, layout: ChangedTestsLayout) -> bool:
    return any(path == root or path.startswith(f"{root}/") for root in layout.extra_selected_by)


def _folder_invocation(
    paths: Sequence[str], workers: int, layout: ChangedTestsLayout
) -> ChangedTestsInvocation:
    one_process = all(not p.endswith("/") for p in paths)
    arguments = [*paths, *layout.ignores, *layout.markers]
    arguments += ["-n", "0" if one_process else str(workers), *DIST]
    return ChangedTestsInvocation(arguments=arguments)


def _testmon_invocation(
    workers: int, with_extra: bool, layout: ChangedTestsLayout
) -> ChangedTestsInvocation:
    folders = [*layout.testmon_folders]
    if with_extra and layout.extra_testmon_folder:
        folders.append(layout.extra_testmon_folder)
    arguments = [*folders, *layout.ignores, *layout.markers, *TESTMON]
    arguments += ["-n", str(workers), *DIST]
    return ChangedTestsInvocation(arguments=arguments)


def _split(
    changed: Sequence[str], has_data: bool, classifier: Classifier, layout: ChangedTestsLayout
) -> tuple[bool, list[str]]:
    """Whether testmon has a run, and the paths the folder rules cover."""
    if not has_data:
        return False, list(changed)
    visible = any(classifier.is_testmon_visible(p) for p in changed)
    rest = [p for p in changed if not classifier.is_testmon_visible(p) or _is_extra_file(p, layout)]
    return visible, rest


def _extra_selected(selection: ChangedSelection, layout: ChangedTestsLayout) -> bool:
    extra = layout.extra_testmon_folder
    return extra is not None and f"{extra.rstrip('/')}/" in selection.paths


def _reverted_reasons(
    changed: Sequence[str], since_seed: Collection[str], classifier: Classifier
) -> list[str]:
    """Reasons of paths that differ from the seed's commit but not from the base (PD-8).

    A shared file the branch changed, seeded, then reverted: the data was recorded under a
    configuration the worktree no longer has. Testmon-visible files are left out: testmon judges
    them by fingerprint.
    """
    in_base_diff = set(changed)
    reverted = [
        p for p in since_seed if p not in in_base_diff and not classifier.is_testmon_visible(p)
    ]
    return [r for p in sorted(reverted) for r in classifier.classify(p).fallback_reasons]


def plan(  # noqa: PLR0913 -- the signature PD-3 fixes: today's three arguments, the classifier and the layout
    changed: Sequence[str],
    has_data: bool,
    existing: Callable[[str], bool],
    workers: int,
    classifier: Classifier,
    layout: ChangedTestsLayout,
    *,
    since_seed: Collection[str] | None = None,
) -> ChangedTestsPlan:
    """The pytest runs for the changed files (agent-test-control PD-4, PD-5).

    With selection data, testmon selects for the files it can see (one run) and the folder rules
    cover the rest and the files under the layout's extra roots; without it, the folder rules cover
    every file. A fallback reason or nothing selected means no run. `since_seed`, the paths that
    differ from the seed's commit, matters only with data: a path outside it keeps its selection
    but not its fallback reasons (PD-8).
    """
    use_seed = since_seed if has_data else None
    visible, rest = _split(changed, has_data, classifier, layout)
    selection = select(rest, existing, classifier, since_seed=use_seed)
    hints = list(selection.hints)
    if not has_data and changed:
        hints.append(NO_DATA_HINT)
    reasons = list(selection.fallback_reasons)
    if use_seed is not None:
        reasons += _reverted_reasons(changed, use_seed, classifier)
    if reasons:
        return ChangedTestsPlan(invocations=[], hints=hints, fallback_reasons=reasons)
    runs: list[ChangedTestsInvocation] = []
    if visible:
        runs.append(_testmon_invocation(workers, not _extra_selected(selection, layout), layout))
    if selection.paths:
        runs.append(_folder_invocation(selection.paths, workers, layout))
    return ChangedTestsPlan(invocations=runs, hints=hints, fallback_reasons=[])
