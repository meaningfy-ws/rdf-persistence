"""The OpenAPI create body of a route whose family holds a class served at a path of its own (D-7).

A create through the route of a class refuses a descendant another route serves (D-6), so the body
the document gives for it leaves that descendant out; the replace body, the answers and the
listing items keep the whole family.
"""

from collections.abc import Collection

from fastapi.openapi.models import Schema
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.core.services.artifacts import COMPONENT_REFERENCES, REF
from rdf_persistence.schema.services.schema_structure import write_form
from rdf_persistence.schema.services.specificity import served_root


def _served_by(view: SchemaView, cls: ClassDefinition, kind: ClassDefinition) -> bool:
    root = served_root(view, kind.name)
    return root is None or root.name == cls.name


def _form(kind: ClassDefinition, written: Collection[str]) -> Schema:
    name = write_form(kind.name) if kind.name in written else kind.name
    return Schema.model_validate({REF: f"{COMPONENT_REFERENCES}{name}"})


def create_body(
    view: SchemaView, cls: ClassDefinition, kinds: list[ClassDefinition], written: Collection[str]
) -> Schema:
    """The schema of the create body of the route of ``cls``: its write form, or ``anyOf`` those of
    the ``kinds`` the route serves; a kind with a write form in ``written`` is named by it."""
    forms = [_form(kind, written) for kind in kinds if _served_by(view, cls, kind)]
    return forms[0] if len(forms) == 1 else Schema(anyOf=forms)
