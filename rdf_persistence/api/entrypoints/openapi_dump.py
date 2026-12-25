"""``rp-openapi``: write an application's OpenAPI document without serving it (typed-ts-client D-4).

``rp-openapi <module>:<attribute> [--out <file>]`` imports the module with the working folder first
on ``sys.path`` (as uvicorn does), calls the attribute's ``openapi()`` and writes the document as
indented JSON and a newline, to ``--out`` or to standard output. Exit 0 on success, 2 on a usage
error, 1 with one line on standard error when the module does not import, the attribute is missing
or it has no ``openapi()``. Standard library only: it imports no library module.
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


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG, description="Write an application's OpenAPI document."
    )
    parser.add_argument("target", type=_target, metavar="<module>:<attribute>")
    parser.add_argument(
        "--out", type=Path, default=None, help="the file to write; standard output when absent"
    )
    return parser


def _fail(message: str) -> int:
    print(f"{PROG}: {message}", file=sys.stderr)
    return 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    module_name, attribute = args.target
    sys.path.insert(0, str(Path.cwd()))
    importlib.invalidate_caches()
    try:
        module = importlib.import_module(module_name)
    except Exception as error:  # noqa: BLE001 -- a module body may fail on anything (a store unreachable)
        return _fail(f"cannot import {module_name}: {error}")
    if not hasattr(module, attribute):
        return _fail(f"{module_name} has no attribute {attribute}")
    openapi = getattr(getattr(module, attribute), "openapi", None)
    if not callable(openapi):
        return _fail(f"{module_name}:{attribute} has no openapi()")
    text = json.dumps(openapi(), indent=2) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
