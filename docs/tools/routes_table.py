"""Write the routes table of the HTTP API page from the served OpenAPI document (docs-generated-reference D-5).

Text processing only: it reads the document as JSON and imports nothing of the toolkit, so no app
is started. `docs/tools/reference.py` calls `routes_table` on the golden and writes the result.

The first path segment of a tagged operation becomes `{tenant_segment}`; the tag of a root is its
`rp_path` and the schema its `GET .../{aggregate_id}` answers is its class, shown as `{rp_path}` and
`{Class}` in the path, the summary and the description, so the routes of every root merge into one.
"""

import re

METHODS = ("get", "put", "post", "delete", "patch")
READ = "GET"
TENANTS = "tenants"
PREFIX = "{prefix}"
MEMBER = "/{aggregate_id}"
NEEDS = "Needs: "
CONDITIONS = ("Served on ", "With ?", "Not mounted when ", "Mounted when ", "On every ")
OPENAPI_ROW = (
    "|`/openapi.json` |`GET` |the OpenAPI document, completed from the schema "
    "(FastAPI's path, not under `{prefix}`) |nothing"
)
HEADER = '[cols="3,1,3,2",options="header"]\n|===\n|Route |Method |Does |Needs\n\n'


def sentences(description: str) -> list[str]:
    return re.split(r"(?<=\.)\s+", description.strip())


def operations(openapi: dict) -> list[tuple[str, str, dict]]:
    """Every operation as (path, METHOD, operation), in the document's order."""
    return [
        (path, method.upper(), item[method])
        for path, item in openapi["paths"].items()
        for method in METHODS
        if method in item
    ]


def class_of(operation: dict) -> str | None:
    """The class an aggregate read answers: the first `$ref` of its `200` JSON schema."""
    schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    found = schema.get("$ref") or next((s["$ref"] for s in schema.get("anyOf", [])), None)
    return found.rsplit("/", 1)[-1] if found else None


def root_classes(items: list[tuple[str, str, dict]]) -> dict[str, str]:
    """Tag of a root to its class, from the read of one aggregate under that tag."""
    return {
        tags[0]: cls
        for path, method, op in items
        if method == READ
        and path.endswith(MEMBER)
        and (tags := op.get("tags"))
        and tags[0] != TENANTS
        and (cls := class_of(op))
    }


def generalise(text: str, tag: str | None, cls: str | None) -> str:
    """`text` with the root's tag as `{rp_path}` and its class as `{Class}`, as whole words."""
    for word, placeholder in ((tag, "{rp_path}"), (cls, "{Class}")):
        if word:
            text = re.sub(rf"(?<![\w-]){re.escape(word)}(?![\w-])", placeholder, text)
    return text


def cell(text: str) -> str:
    """Text for one table cell: a bar would end the cell."""
    return text.replace("|", "\\|")


def row_texts(
    path: str, method: str, op: dict, segment: str | None, classes: dict[str, str]
) -> tuple[str, str, bool, str]:
    """(route, Does, whether Does has a condition, Needs) of one operation."""
    parts = sentences(op.get("description", ""))
    if not parts[0].startswith(NEEDS):
        raise ValueError(f"{method} {path} has no `Needs:` sentence in its description")
    needs = parts[0].removeprefix(NEEDS).removesuffix(".")
    conditions = [p for p in parts[1:] if p.startswith(CONDITIONS)]
    does = f"{op['summary']}. {' '.join(conditions)}" if conditions else op["summary"]
    tags = op.get("tags")
    if not tags:
        return f"{PREFIX}{path}", does, False, needs
    if segment and path.startswith(f"/{segment}"):
        path = "/{tenant_segment}" + path.removeprefix(f"/{segment}")
    tag = None if tags[0] == TENANTS else tags[0]  # the tenants are no root
    cls = classes.get(tags[0])
    return PREFIX + generalise(path, tag, cls), generalise(does, tag, cls), bool(conditions), needs


def routes_table(openapi: dict) -> str:
    """The table: Route, Method, Does, Needs; one row per route, method and distinct Does text.

    Tagged operations come first in the document's order, then the untagged ones, then the fixed
    `/openapi.json` row. A route repeats its cell only on its first row; of one route and method,
    the Does text without a condition comes first.
    """
    items = operations(openapi)
    classes = root_classes(items)
    tenant_paths = [path for path, _, op in items if TENANTS in (op.get("tags") or [])]
    segment = tenant_paths[0].split("/")[1] if tenant_paths else None
    ordered = [i for i in items if i[2].get("tags")] + [i for i in items if not i[2].get("tags")]
    table: dict[str, dict[str, dict[tuple[bool, str], str]]] = {}
    needs_of: dict[tuple[str, str], tuple[str, str]] = {}
    for path, method, op in ordered:
        route, does, conditioned, needs = row_texts(path, method, op, segment, classes)
        known_needs, known_path = needs_of.setdefault((route, method), (needs, path))
        if known_needs != needs:
            raise ValueError(
                f"{method} {route} needs `{known_needs}` at {known_path} and `{needs}` at {path}"
            )
        table.setdefault(route, {}).setdefault(method, {}).setdefault((conditioned, does), needs)
    rows = []
    for route, methods in table.items():
        for method, texts in methods.items():
            for conditioned, does in sorted(texts, key=lambda t: t[0]):  # stable: plain first
                shown = f"`{route}`" if not rows or rows[-1][0] != route else ""
                rows.append(
                    (
                        route,
                        f"|{shown} |`{method}` |{cell(does)} |{cell(texts[(conditioned, does)])}",
                    )
                )
    return HEADER + "\n".join([*(r[1] for r in rows), OPENAPI_ROW]) + "\n|===\n"
