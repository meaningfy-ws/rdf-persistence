"""``rp-openapi``: write an application's OpenAPI document without serving it (typed-ts-client D-4).

``rp-openapi <module>:<attribute> [--out <file>]`` imports the module with the working folder first
on ``sys.path`` (as uvicorn does), calls the attribute's ``openapi()`` and writes the document as
indented JSON and a newline, to ``--out`` or to standard output. Exit 0 on success, 2 on a usage
error, 1 with one line on standard error when the module does not import, the attribute is missing,
it has no ``openapi()`` or the file cannot be written. Standard library only: it imports no library module.
"""

import argparse
import importlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path

PROG = "rp-openapi"


def _target(value: str) -> tuple[str, str]:
    module, separator, attribute = value.partition(":")
    if not (separator and module and attribute):
        raise argparse.ArgumentTypeError(f"{value!r} is not <module>:<attribute>")
    return module, attribute


def target_parser(prog: str, description: str) -> argparse.ArgumentParser:
    """The command line ``<module>:<attribute> [--out <file>]``, which ``rp-graphql-schema`` shares."""
    parser = argparse.ArgumentParser(prog=prog, description=description)
    parser.add_argument("target", type=_target, metavar="<module>:<attribute>")
    parser.add_argument(
        "--out", type=Path, default=None, help="the file to write; standard output when absent"
    )
    return parser


def _fail(message: str) -> int:
    print(f"{PROG}: {message}", file=sys.stderr)
    return 1


def load_target(module_name: str, attribute: str) -> object:
    """``attribute`` of the module, imported with the working folder first on ``sys.path``.

    Raises:
        LookupError: The module does not import or has no such attribute; the message says which.
    """
    sys.path.insert(0, str(Path.cwd()))
    importlib.invalidate_caches()
    try:
        module = importlib.import_module(module_name)
    except Exception as error:  # a module body may fail on anything (a store unreachable)
        raise LookupError(f"cannot import {module_name}: {error}") from error
    if not hasattr(module, attribute):
        raise LookupError(f"{module_name} has no attribute {attribute}")
    return getattr(module, attribute)


def write_text(text: str, out: Path | None) -> None:
    """Write ``text`` to ``out``, or to standard output when absent.

    Raises:
        SystemExit: ``out`` cannot be written; code 1, after one line on standard error.
    """
    if out is None:
        sys.stdout.write(text)
        return
    try:
        out.write_text(text)
    except OSError as error:
        # two commands share this function: the line starts with the name of the one that runs
        print(f"{Path(sys.argv[0]).name}: cannot write the file: {error}", file=sys.stderr)
        raise SystemExit(1) from error


def main(argv: Sequence[str] | None = None) -> int:
    args = target_parser(PROG, "Write an application's OpenAPI document.").parse_args(argv)
    module_name, attribute = args.target
    try:
        target = load_target(module_name, attribute)
    except LookupError as error:
        return _fail(str(error))
    openapi = getattr(target, "openapi", None)
    if not callable(openapi):
        return _fail(f"{module_name}:{attribute} has no openapi()")
    write_text(json.dumps(openapi(), indent=2) + "\n", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
