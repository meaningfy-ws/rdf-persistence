"""The ``q`` and ``q_in`` query parameters of an aggregate listing (search-in-list-screens D-7)."""

from fastapi.openapi.models import Parameter, ParameterInType, Schema
from linkml_runtime.linkml_model.meta import SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.route_docs import query
from rdf_persistence.schema.services.schema_slots import holds_text
from rdf_persistence.schema.services.served_structure import DESCRIPTION


def text_match_parameters(
    view: SchemaView, rp_path: str, listable: dict[str, SlotDefinition]
) -> list[Parameter]:
    """``q`` and ``q_in`` over the text slots of ``listable``, those with a ``<slot>~``; none when there is no such slot."""
    slots = sorted(name for name, slot in listable.items() if holds_text(view, slot))
    if not slots:
        return []
    text = query(
        "q",
        Schema(type="string", minLength=1),
        f"Only the {rp_path} where any slot named in q_in contains this text, ignoring case. "
        "Goes with q_in; may be given once.",
    )
    names = Parameter.model_validate(
        {
            "name": "q_in",
            "in": ParameterInType.query,
            "required": False,
            "style": "form",
            "explode": True,
            DESCRIPTION: "The slots q looks in. May be repeated or comma-separated. Goes with q.",
            "schema": Schema(type="array", items=Schema(type="string", enum=slots), minItems=1),
        }
    )
    return [text, names]
