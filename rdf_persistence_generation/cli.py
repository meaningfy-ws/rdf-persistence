"""The ``rp-generate`` command (PD-2, PD-18): regenerate everything a schema makes."""

import argparse
import os
import sys
from pathlib import Path

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.checks.hard.check import warning_problems
from rdf_persistence_generation.checks.importable import import_problems, type_problems
from rdf_persistence_generation.checks.project_iris import project_iri_problems
from rdf_persistence_generation.checks.provenance import provenance_warnings
from rdf_persistence_generation.config import cli_flags, python_folder, read_targets, toml_key
from rdf_persistence_generation.exceptions import ConfigError
from rdf_persistence_generation.generated.rp_generation import CheckProblem, GenerationTarget
from rdf_persistence_generation.manifest import fix_hint, freshness_report, stale_targets
from rdf_persistence_generation.pipeline import RunOptions, Step, generate
from rdf_persistence_generation.problems import format_problem
from rdf_persistence_generation.strays import stray_files

EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2
LINKML_PACKAGE = "linkml"  # the top-level package the `generate` extra installs
EXTRA_HINT = "rp-generate needs LinkML's generators: install rdf-persistence[generate]"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rp-generate", description="Generate code from a LinkML schema."
    )
    parser.add_argument(
        "--project", type=Path, default=Path("pyproject.toml"), help="the pyproject.toml to read"
    )
    for flag in cli_flags():
        parser.add_argument(
            flag.option, dest=flag.field, help=f"overrides the `{toml_key(flag.field)}` key"
        )
    parser.add_argument("--check", action="store_true", help="lint and check; write nothing")
    parser.add_argument(
        "--reset-lock",
        action="store_true",
        help="accept, at an unchanged version, the changes the lock refuses, and record them in the lock",
    )
    parser.add_argument(
        "--list-python-folders",
        action="store_true",
        help="print the Python output folder of each target, relative to the working folder, and exit",
    )
    return parser


def _pipeline_steps() -> tuple[Step, ...] | None:
    """The pipeline, or ``None`` without the ``generate`` extra (a check then only compares the manifest)."""
    try:
        from rdf_persistence_generation.steps import order  # lazy: needs the `generate` extra
    except ModuleNotFoundError as error:
        if (error.name or "").split(".")[0] != LINKML_PACKAGE:
            raise
        return None
    return order.STEPS


def _freshness(targets: list[GenerationTarget], base: Path) -> list[CheckProblem]:
    """The manifest comparison of a check (PD-26), with the command that fixes what it finds."""
    stale = stale_targets(targets, base)
    strays = stray_files(targets, base)  # --check only: the pytest guard ignores them
    if not stale:
        return strays
    return [
        *freshness_report(stale),
        *strays,
        CheckProblem(message=fix_hint(target for target, _ in stale)),
    ]


def _warnings(targets: list[GenerationTarget], base: Path) -> list[CheckProblem]:
    """What the generator warns about in each target's schema; a warning never fails the run (D-19)."""
    found = []
    for target in targets:
        path = base / target.schema_file
        view = load_schema(path)
        found += [
            warning.replaced(schema_file=target.schema_file)
            for warning in [
                *warning_problems(view, path.parent),
                *provenance_warnings(view, path.parent),
            ]
        ]
    return found


def _written_problems(
    targets: list[GenerationTarget], base: Path, *, check: bool
) -> list[CheckProblem]:
    """What was written imports, and in a check type-checks (#242).

    Without the `generate` extra a check only compares the manifests, as before.
    """
    problems = import_problems(targets, base)
    return [*problems, *type_problems(targets, base)] if check else problems


def _print(problems: list[CheckProblem], warnings: list[CheckProblem]) -> None:
    """The problems, then the warnings, one line each on stderr."""
    for problem in problems:
        print(format_problem(problem), file=sys.stderr)
    for warning in warnings:
        print(f"warning: {format_problem(warning)}", file=sys.stderr)


def _list_python_folders(targets: list[GenerationTarget], base: Path) -> int:
    """Print each target's Python folder, relative to the working folder; a make target reads them."""
    for target in targets:
        print(os.path.relpath(base / python_folder(target)))
    return EXIT_OK


def _run(
    args: argparse.Namespace,
    targets: list[GenerationTarget],
    base: Path,
    pipeline_steps: tuple[Step, ...] | None,
) -> int:
    """Generate (or check) the targets and report; the exit code is 0 or 1."""
    problems = generate(
        targets,
        base,
        pipeline_steps or (),
        check=args.check,
        options=RunOptions(
            reset_lock=args.reset_lock,
            project_checks=(project_iri_problems,) if pipeline_steps is not None else (),
        ),
    )
    if not problems and pipeline_steps is not None:
        problems += _written_problems(targets, base, check=args.check)
    if args.check:
        problems += _freshness(targets, base)
    _print(problems, _warnings(targets, base) if not problems and pipeline_steps else [])
    if problems:
        return EXIT_FAILED
    print(
        f"rp-generate: {'checked' if args.check else 'generated'} {len(targets)} target(s), no problems"
    )
    return EXIT_OK


def _reset_lock_usage(args: argparse.Namespace, targets: list[GenerationTarget]) -> str | None:
    """Why ``--reset-lock`` cannot run with these arguments and targets, or ``None``."""
    if not args.reset_lock:
        return None
    if args.check:
        return "--reset-lock writes the lock; it cannot run with --check"
    if not any(t.migrations and t.reseeds for t in targets):
        return "--reset-lock needs reseeds = true on a target with migrations"
    return None


def main(argv: list[str] | None = None) -> int:
    """Run ``rp-generate``; return the exit code: 0 done, 1 problems found, 2 unusable setup."""
    args = build_parser().parse_args(argv)
    # the listing writes nothing, so it is decided before the pipeline needs the `generate` extra
    pipeline_steps = None if args.list_python_folders else _pipeline_steps()
    if pipeline_steps is None and not (args.check or args.list_python_folders):
        print(EXTRA_HINT, file=sys.stderr)
        return EXIT_USAGE
    try:
        targets = read_targets(args.project, args)
    except ConfigError as error:
        print(f"rp-generate: {error}", file=sys.stderr)
        return EXIT_USAGE
    if refusal := _reset_lock_usage(args, targets):
        print(f"rp-generate: {refusal}", file=sys.stderr)
        return EXIT_USAGE
    base = args.project.resolve().parent
    if args.list_python_folders:
        return _list_python_folders(targets, base)
    return _run(args, targets, base, pipeline_steps)
