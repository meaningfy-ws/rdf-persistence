"""The ``rp-uml2linkml`` command (PD-1, PD-5, PD-22, PD-23): an Enterprise Architect model in, LinkML out.

The flow: parse, read the prefixes file into ``UmlSettings``, read the ``.qea``, convert, write.
Exit 0 written; 1 the model has problems (all printed, sorted, nothing written); 2 the setup is
unusable (arguments, prefixes file, ``.qea`` file or package) or ``--out`` cannot be written, one ``rp-uml2linkml: <message>`` line.
``--check`` (PD-14) converts and writes nothing: the convention lines go to stdout, exit 1 when there is one.
``--compare FOLDER`` (D-9) converts and writes nothing: a line ``missing``, ``changed`` or ``extra`` and
the path to stdout for each schema file of FOLDER that differs from the conversion, sorted, exit 1 when
there is one; it excludes ``--out`` and ``--check`` (exit 2), and a model with problems prints them, exit 1.
"""

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import yaml
from linkml_runtime.linkml_model.meta import SchemaDefinition
from linkml_runtime.utils.metamodelcore import NCName
from linkml_runtime.utils.uri_validator import validate_uri

from rdf_persistence_generation.exceptions import (
    OutputError,
    PrefixesFileError,
    QeaUsageError,
    StagedFileRefused,
    UsageError,
)
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationAnnotation,
    ReportLine,
    UmlModel,
    UmlPrefix,
    UmlSettings,
)
from rdf_persistence_generation.problems import format_problems
from rdf_persistence_generation.schema_reading import is_dotted_name
from rdf_persistence_generation.uml.adapters.qea import read_qea
from rdf_persistence_generation.uml.adapters.toolkit import load_toolkit
from rdf_persistence_generation.uml.adapters.write import compare, report_text, write
from rdf_persistence_generation.uml.services.conventions.lines import CONVENTION_KINDS
from rdf_persistence_generation.uml.services.convert import convert

EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2
PROG = "rp-uml2linkml"
DEFAULT_ROOT_NAME = "app"
DEFAULT_MIXINS = "Described,Tracked"
DEFAULT_NOT_GENERATED = ("loaded graph",)
LIST_SEPARATOR = ","
REQUIRED_KEYS = ("schema_base", "default_prefix", "version", "prefixes")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG, description="Convert an Enterprise Architect .qea model to LinkML schemas."
    )
    parser.add_argument("qea", type=Path, help="the `.qea` file; required")
    parser.add_argument(
        "--package",
        required=True,
        help=(
            "the package to convert, with its subpackages: a name, or a path from the model's "
            "root package (`MODEL/library`) when the name is ambiguous; required"
        ),
    )
    parser.add_argument(
        "--prefixes",
        required=True,
        type=Path,
        help="the prefixes file (step 1 of the how-to); required",
    )
    parser.add_argument(
        "--out", type=Path, help="the folder to write into; required unless `--check` is given"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help=(
            "convert and report, write nothing; prints the convention lines the model breaks on "
            "standard output and exits 1 when there is one, 0 when there is none"
        ),
    )
    parser.add_argument(
        "--compare",
        type=Path,
        metavar="FOLDER",
        help=(
            "the drift check: convert, write nothing, and print `missing`, `changed` or `extra` "
            "with the path of each schema file of FOLDER that differs from the conversion (an "
            "`extra` is a `<root name>_*.yaml` it does not produce); exits 1 when there is a "
            "line, 0 when there is none; not with `--out` or `--check`"
        ),
    )
    parser.add_argument(
        "--root-name",
        default=DEFAULT_ROOT_NAME,
        help=(
            "the root schema's name (default `app`); it is also the prefix of every module file "
            "and of the report"
        ),
    )
    parser.add_argument(
        "--exclude-package",
        action="append",
        default=[],
        metavar="PATH",
        help=(
            "a package path to leave out with its subtree; repeatable; a connector that reaches "
            "an excluded package makes no slot (`excluded-link` in the report)"
        ),
    )
    parser.add_argument(
        "--default-mixins",
        default=DEFAULT_MIXINS,
        help=(
            "the toolkit mixins of a root and of its parts, comma separated (default "
            "`Described,Tracked`); a name that is not a toolkit class is a model problem (exit 1)"
        ),
    )
    parser.add_argument(
        "--not-generated",
        action="append",
        metavar="STEREOTYPE",
        help=(
            "a stereotype whose classes and enumerations are not generated; repeatable; the "
            "default is `loaded graph`, and naming one or more replaces it, so name "
            "`loaded graph` again to keep it; quote a stereotype with a space: "
            '`--not-generated "loaded graph"`'
        ),
    )
    return parser


def _read_mapping(path: Path) -> Mapping[str, object]:
    try:
        content = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise PrefixesFileError(f"{path}: cannot be read: {error}") from error
    if not isinstance(content, Mapping):
        raise PrefixesFileError(f"{path}: not a mapping")
    return content


def _is_ncname(text: str) -> bool:
    return bool(text) and NCName.is_valid(text)


def _is_absolute_iri(text: str) -> bool:
    return bool(validate_uri(text))


def _check_values(
    path: Path, content: Mapping[str, object], prefixes: Mapping[str, object]
) -> None:
    """Each value the file gives must be usable in the output (D-29 C-2), else a usage error."""
    schema_base = str(content["schema_base"])
    if not _is_absolute_iri(schema_base):
        raise PrefixesFileError(f"{path}: schema_base {schema_base} is not an absolute IRI")
    for name, namespace in prefixes.items():
        if not _is_ncname(str(name)):
            raise PrefixesFileError(f"{path}: prefix {name} is not an NCName")
        if not _is_absolute_iri(str(namespace)):
            raise PrefixesFileError(
                f"{path}: namespace {namespace} of prefix {name} is not an absolute IRI"
            )
    default_prefix = str(content["default_prefix"])
    if default_prefix not in {str(name) for name in prefixes}:
        raise PrefixesFileError(f"{path}: default_prefix {default_prefix} is not a key of prefixes")


def _python_package(path: Path, content: Mapping[str, object]) -> str | None:
    """The optional ``python_package`` key: a dotted Python name, else a usage error (D-2)."""
    value = content.get(GenerationAnnotation.PYTHON_PACKAGE.value)
    if value is None:
        return None
    if not isinstance(value, str) or not is_dotted_name(value):
        raise PrefixesFileError(f"{path}: python_package {value} is not a dotted Python name")
    return value


def _check_root_name(root_name: str) -> None:
    if not _is_ncname(root_name):
        raise UsageError(f"--root-name {root_name} is not an NCName")


def load_settings(path: Path, args: argparse.Namespace) -> UmlSettings:
    """The prefixes file (PD-5) and the command line as ``UmlSettings``.

    Raises:
        PrefixesFileError: The file is unreadable, not a mapping, or lacks a key.
    """
    content = _read_mapping(path)
    for key in REQUIRED_KEYS:
        if key not in content:
            raise PrefixesFileError(f"{path}: missing {key}")
    prefixes = content["prefixes"]
    if not isinstance(prefixes, Mapping):
        raise PrefixesFileError(f"{path}: prefixes is not a mapping")
    _check_values(path, content, prefixes)
    python_package = _python_package(path, content)
    return UmlSettings(
        schema_base=str(content["schema_base"]),
        default_prefix=str(content["default_prefix"]),
        schema_version=str(content["version"]),
        prefixes=[
            UmlPrefix(prefix_name=str(name), namespace=str(namespace))
            for name, namespace in prefixes.items()
        ],
        subtree_package=args.package,
        root_name=args.root_name,
        exclude_packages=list(args.exclude_package),
        default_mixins=[item for item in args.default_mixins.split(LIST_SEPARATOR) if item],
        not_generated_stereotypes=list(args.not_generated or DEFAULT_NOT_GENERATED),
        python_package=python_package,
    )


def _usage_error(message: str) -> int:
    print(f"{PROG}: {message}", file=sys.stderr)
    return EXIT_USAGE


def _problems_found(problems: Sequence[CheckProblem]) -> int:
    print(format_problems(problems), file=sys.stderr)
    return EXIT_FAILED


def _check_conventions(report: Sequence[ReportLine]) -> int:
    """``--check`` (PD-14): the convention lines on stdout, exit 1 when there is one, else 0."""
    failing = [line for line in report if line.report_kind in CONVENTION_KINDS]
    if failing:
        print(report_text(failing), end="")
        return EXIT_FAILED
    return EXIT_OK


def _check_mode(args: argparse.Namespace) -> None:
    """One mode per run: ``--compare`` alone, else ``--out``, or ``--check`` (``--out`` optional)."""
    if args.compare is not None:
        if args.out is not None or args.check:
            raise UsageError("--compare cannot be given with --out or --check")
        if not args.compare.is_dir():
            raise UsageError(f"{args.compare} is not a folder")
    elif args.out is None and not args.check:
        raise UsageError("--out is required unless --check is given")


def _compare_drift(schemas: Sequence[SchemaDefinition], root_name: str, folder: Path) -> int:
    """``--compare`` (D-9): the drift lines on stdout, exit 1 when there is one, else 0."""
    try:
        lines = compare(schemas, root_name, folder)
    except OutputError as error:
        return _usage_error(f"cannot compare {error.path}: {error.reason}")
    for line in lines:
        print(line)
    return EXIT_FAILED if lines else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    """Run ``rp-uml2linkml``; return the exit code: 0 written or checked, 1 problems, 2 unusable setup."""
    args = build_parser().parse_args(argv)
    try:
        _check_mode(args)
        _check_root_name(args.root_name)
        settings = load_settings(args.prefixes, args)
        model = read_qea(args.qea, args.package, args.exclude_package)
    except UsageError as error:
        return _usage_error(str(error))
    except QeaUsageError as error:
        return _usage_error(error.message)
    if not isinstance(model, UmlModel):
        return _problems_found(model)
    schemas, report, problems = convert(model, settings, load_toolkit())
    if problems:
        return _problems_found(problems)
    if args.compare is not None:
        return _compare_drift(schemas, args.root_name, args.compare)
    if args.check:
        return _check_conventions(report)
    try:
        write(schemas, report, args.out, args.root_name)
    except StagedFileRefused as error:
        print(f"{PROG}: {error}", file=sys.stderr)
        return EXIT_FAILED
    except OutputError as error:
        return _usage_error(f"cannot write {error.path}: {error.reason}")
    return EXIT_OK
