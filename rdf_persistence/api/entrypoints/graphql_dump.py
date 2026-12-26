"""``rp-graphql-schema``: print the GraphQL schema a service serves (graphql-read-write D-16).

``rp-graphql-schema <module>:<attribute> [--out <file>]`` imports the module as ``rp-openapi`` does,
reads the attribute as the service kit (``kit = install_service(app, …)``) and writes its schema and
a newline, to ``--out`` or to standard output, whether or not the GraphQL surface is on. Exit 0 on
success, 2 on a usage error, 1 with one line on standard error otherwise. ``graphql`` is an optional
extra, imported only when the schema is printed.
"""

import sys
from collections.abc import Sequence

from rdf_persistence.api.entrypoints.graphql_routes import MISSING_GRAPHQL
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.openapi_dump import load_target, target_parser, write_text

PROG = "rp-graphql-schema"


def _fail(message: str) -> int:
    print(f"{PROG}: {' '.join(message.split())}", file=sys.stderr)  # one line, whatever it holds
    return 1


def main(argv: Sequence[str] | None = None) -> int:
    args = target_parser(PROG, "Print the GraphQL schema a service serves.").parse_args(argv)
    module_name, attribute = args.target
    try:
        kit = load_target(module_name, attribute)
    except LookupError as error:
        return _fail(str(error))
    if not isinstance(kit, ServiceKit):
        return _fail(
            f"{module_name}:{attribute} is not a service kit (what install_service returns)"
        )
    try:
        from graphql import print_schema

        from rdf_persistence.api.entrypoints.graphql_schema import build_schema
    except ImportError:
        return _fail(MISSING_GRAPHQL)
    try:
        schema = build_schema(kit)
    except ValueError as error:
        return _fail(str(error))
    write_text(print_schema(schema) + "\n", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
