"""A stand-in kit that serves a few classes written in a test, for the tests of the GraphQL schema."""

from types import SimpleNamespace
from typing import cast

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api import ServiceKit
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import ToolkitSettings

SCHEMA_TEXT = """
id: https://example.org/ns/names
name: names
prefixes:
  n: https://example.org/ns/names#
default_prefix: n
default_range: string
types:
  string: {uri: "http://www.w3.org/2001/XMLSchema#string", base: str}
"""


def named_kit(classes: str) -> ServiceKit:
    """A stand-in kit whose served classes are all those of ``classes``."""
    view = SchemaView(SCHEMA_TEXT + classes)
    documents = SimpleNamespace(
        aggregates={name: view.get_class(name) for name in view.all_classes()}
    )
    stand_in = SimpleNamespace(view=view, documents=documents, toolkit=ToolkitSettings())
    return cast(ServiceKit, stand_in)
