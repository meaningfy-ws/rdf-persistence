import re

from linkml_runtime.linkml_model.meta import ClassDefinition, SchemaDefinition, SlotDefinition

TEMPLATES = "asciidoc"
TEMPLATE = "module.adoc.jinja"
ATTRIBUTE_REFERENCE = re.compile(r"\{([A-Za-z0-9_][A-Za-z0-9_-]*)\}")
NO_PREFIX = ""
MAPPING_KINDS = ("exact", "close", "broad", "narrow", "related")


def mappings_of(element: ClassDefinition | SlotDefinition) -> list[str]:
    """The ``<kind>: <CURIE>`` of each mapping of a class or slot: exact, close, broad, narrow, related."""
    return [
        f"{kind}: {curie}"
        for kind in MAPPING_KINDS
        for curie in getattr(element, f"{kind}_mappings") or []
    ]


def adoc_text(text: str | None) -> str:
    """``text`` with each attribute reference ``{name}`` escaped, so AsciiDoc prints it (D-5)."""
    return ATTRIBUTE_REFERENCE.sub(r"\\{\1}", text or "")


def adoc_cell(text: str | None) -> str:
    """``adoc_text`` with each ``|`` escaped, so a table cell keeps its column (D-5)."""
    return adoc_text(text).replace("|", "\\|")


def text_of(value: object) -> str:
    """The text of an enum member or a LinkML name."""
    return str(getattr(value, "value", value))


def prefix_of(schema: SchemaDefinition) -> str:
    return str(schema.default_prefix or schema.name)
