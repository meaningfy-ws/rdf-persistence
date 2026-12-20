"""What the OpenAPI document says of the catalogue's listings (catalogue-port D-8, D-16, D-30, RISK-6).

The parameters every aggregate listing shares are components, pointed at by ``$ref`` (``id``, ``fields``, ``cursor``). Each aggregate class has one summary schema, ``<Class>Summary``,
that a listing's page points at when ``fields`` is given, and that each line of its NDJSON stream
holds.
"""

import copy
from collections.abc import Iterable

from fastapi.openapi.models import MediaType, Parameter, ParameterInType, Reference, Schema
from linkml_runtime.linkml_model.meta import ClassDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.catalogue_routes import (
    LOOKUP_LIMIT,
    LOOKUP_TEXT,
    LOOKUP_TYPE,
)
from rdf_persistence.api.entrypoints.search_routes import (
    SEARCH_LANG,
    SEARCH_LIMIT,
    SEARCH_OFFSET,
    SEARCH_TEXT,
    SEARCH_TYPE,
)
from rdf_persistence.api.services.components import JsonSchema
from rdf_persistence.api.services.lookup import DEFAULT_LIMIT, MAX_TEXT
from rdf_persistence.api.services.search import MAX_WORDS, SEARCH_WINDOW
from rdf_persistence.api.services.summaries import ID, IRI, LABEL, RP_PATH, TYPE
from rdf_persistence.core.domain.media import JSON, NDJSON
from rdf_persistence.core.services.artifacts import REF
from rdf_persistence.persistence.services import list_parameters
from rdf_persistence.persistence.services.list_request import PAGE, STAMPS
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_families import (
    family_kinds,
    family_listable_slots,
    listable_slots,
)
from rdf_persistence.schema.services.schema_slots import label_slots
from rdf_persistence.schema.services.served_structure import DESCRIPTION

PARAMETER_REFERENCES = "#/components/parameters/"
SCHEMA_REFERENCES = "#/components/schemas/"
SUMMARY_SUFFIX = "Summary"
PAGE_SUFFIX = "Page"
PAGE_POSITION = "PagePosition"
# The keys every item holds, whatever slots it shows (D-7).
_REQUIRED = [IRI, TYPE, RP_PATH, ID]
# The listing's success answer: the paging parameters hold for a page, never for the stream (D-13).
LISTING_ANSWER = (
    "A page of the listing. The NDJSON answer (`Accept: application/x-ndjson`) gives every "
    "match, one summary to a line, and refuses `limit`, `offset` and `cursor` (400)."
)


def shared_parameters() -> dict[str, Parameter | Reference]:
    """The parameters every aggregate listing shares, by component name (RISK-6)."""
    return {
        list_parameters.ID: Parameter.model_validate(
            {
                "name": list_parameters.ID,
                "in": ParameterInType.query,
                "required": False,
                "explode": True,
                DESCRIPTION: "Only the aggregates at these IRIs, an absolute or a compact IRI. May be repeated.",
                "schema": Schema(
                    type="array",
                    items=Schema(type="string", format="iri"),
                    maxItems=list_parameters.MAX_IRIS,
                ),
            }
        ),
        list_parameters.FIELDS: Parameter.model_validate(
            {
                "name": list_parameters.FIELDS,
                "in": ParameterInType.query,
                "required": False,
                "style": "form",
                "explode": False,
                DESCRIPTION: (
                    "Answer each item as a summary of these slots, comma separated: "
                    "`fields=a,b`. Empty (`fields=`) is the class's default summary. "
                    "Plain JSON only."
                ),
                "schema": Schema(type="array", items=Schema(type="string")),
            }
        ),
        list_parameters.CURSOR: Parameter.model_validate(
            {
                "name": list_parameters.CURSOR,
                "in": ParameterInType.query,
                "required": False,
                DESCRIPTION: (
                    "The page after the one that gave this `next_cursor`, of the same listing: "
                    "the same filters, sort and `fields`. Opaque. It cannot go with `offset`, "
                    "and the NDJSON answer refuses it."
                ),
                "schema": Schema(type="string"),
            }
        ),
    }


def parameter_ref(name: str) -> Reference:
    """The reference to the shared parameter ``name``."""
    return Reference.model_validate({REF: f"{PARAMETER_REFERENCES}{name}"})


def summary_name(cls: ClassDefinition) -> str:
    """The name of the component schema of the summary of ``cls``."""
    return f"{cls.name}{SUMMARY_SUFFIX}"


def _property(raw: dict[str, JsonSchema], class_name: str, name: str) -> JsonSchema:
    """A copy of the property ``name`` of the component ``class_name``, without its description."""
    target = raw[class_name]["properties"][name]
    return {k: copy.deepcopy(v) for k, v in target.items() if k != DESCRIPTION}


def summary_schema(
    view: SchemaView, cls: ClassDefinition, raw: dict[str, JsonSchema]
) -> JsonSchema:
    """The schema of one item of a summary listing of ``cls``: its keys, its label and each slot the listing can show (D-7, D-8).

    A slot's schema is a copy of the class's own (of the first of the family that has it), so a
    value is described as the body's is and no pointer into a property is left.
    """
    kinds = family_kinds(view, cls)
    properties: dict[str, JsonSchema] = {
        IRI: {"type": "string", "format": "iri"},
        TYPE: {"type": "string"},
        RP_PATH: {"type": "string"},
        ID: {"type": "string"},
    }
    labels = label_slots(view, cls)
    if labels:
        properties[LABEL] = _property(raw, cls.name, json_name(labels[0]))
    for name in sorted(family_listable_slots(view, cls)):
        kind = next((k for k in kinds if name in listable_slots(view, k)), cls)
        properties.setdefault(name, _property(raw, kind.name, name))
    for stamp in STAMPS:  # shown on request, unless a slot has the name (DEC-3)
        properties.setdefault(stamp, {"type": "string", "format": "date-time"})
    return {"type": "object", "properties": properties, "required": _REQUIRED}


def summary_page_name(cls: ClassDefinition) -> str:
    """The name of the component schema of a summary page of ``cls``."""
    return f"{summary_name(cls)}{PAGE_SUFFIX}"


def summary_page_schema(cls: ClassDefinition) -> JsonSchema:
    """A summary page of ``cls``: the shared page (``total``, ``limit``, ``offset``) whose items are its summaries, and that carries ``next_cursor``."""
    return {
        "allOf": [{REF: f"{SCHEMA_REFERENCES}{PAGE_POSITION}"}],
        "properties": {
            "items": {"type": "array", "items": {REF: f"{SCHEMA_REFERENCES}{summary_name(cls)}"}},
            "next_cursor": {
                "type": "string",
                DESCRIPTION: "The cursor of the page that follows; absent on the last page.",
            },
        },
    }


def stream_media(cls: ClassDefinition) -> dict[str, MediaType]:
    """The NDJSON answer of an aggregate listing of ``cls``: one summary of the class to a line (D-13)."""
    return {
        NDJSON: MediaType(
            schema=Schema.model_validate({REF: f"{SCHEMA_REFERENCES}{summary_name(cls)}"})
        )
    }


def _query(name: str, schema: Schema, description: str, *, required: bool = False) -> Parameter:
    return Parameter.model_validate(
        {
            "name": name,
            "in": ParameterInType.query,
            "required": required,
            DESCRIPTION: description,
            "schema": schema,
        }
    )


def held_parameters() -> list[Parameter]:
    """The listing's collection filters, declared when a served class is a collection (listing-queries D-3)."""
    iri = Schema(type="string", format="iri")
    return [
        _query(
            list_parameters.HELD_BY,
            iri,
            "Only the aggregates this collection holds, by name or by rule, that the caller may read.",
        ),
        _query(
            list_parameters.NOT_HELD_BY,
            iri,
            "Only the aggregates this collection does not hold. Both filters may be given.",
        ),
        _query(
            list_parameters.DEEP,
            Schema(type="boolean", default=False),
            "With `held_by` or `not_held_by`: also count the members of the sub-collections.",
        ),
    ]


def lookup_parameters() -> list[Parameter]:
    """The query parameters of the lookup route: ``text``, the repeatable ``type`` and ``limit`` (D-14)."""
    query = _query
    return [
        query(
            LOOKUP_TEXT,
            Schema(type="string", minLength=1, maxLength=MAX_TEXT),
            "The text to find: an aggregate's IRI exactly, or part of its label or of a slot "
            "marked for lookup, in any case.",
            required=True,
        ),
        query(
            LOOKUP_TYPE,
            Schema(type="array", items=Schema(type="string")),
            "Look only in the aggregates of this `rp_path`. May be repeated.",
        ),
        query(
            LOOKUP_LIMIT,
            Schema(type="integer", minimum=1, maximum=MAX_TEXT, default=DEFAULT_LIMIT),
            "The most items answered.",
        ),
    ]


def lookup_media() -> dict[str, MediaType]:
    """The answer of the lookup: JSON only, a ``LookupPage`` of items with their identity, type, path and label."""
    return {JSON: MediaType(schema=Schema.model_validate({REF: f"{SCHEMA_REFERENCES}LookupPage"}))}


def search_parameters() -> list[Parameter]:
    """The query parameters of the search route: ``text``, the repeatable ``type``, ``lang``, ``limit`` and ``offset`` (search D-6)."""
    return [
        _query(
            SEARCH_TEXT,
            Schema(type="string", minLength=1, maxLength=MAX_TEXT),
            f"The words to find, at most {MAX_WORDS} distinct: each must be contained, in any case, in a "
            "label or a slot marked for search of the aggregate.",
            required=True,
        ),
        _query(
            SEARCH_TYPE,
            Schema(type="array", items=Schema(type="string")),
            "Search only the aggregates of this `rp_path`. May be repeated.",
        ),
        _query(
            SEARCH_LANG,
            Schema(type="string"),
            "A language tag such as `en` or `en-GB`: read only the values in it (or a sub-tag) "
            "and the untagged ones.",
        ),
        _query(
            SEARCH_LIMIT,
            Schema(type="integer", minimum=1, maximum=PAGE, default=DEFAULT_LIMIT),
            "The most items answered.",
        ),
        _query(
            SEARCH_OFFSET,
            Schema(type="integer", minimum=0, default=0),
            f"The matches to skip; `offset + limit` is at most {SEARCH_WINDOW:,}.",
        ),
    ]


def search_media() -> dict[str, MediaType]:
    """The answer of the search: JSON only, a ``SearchPage`` of items and the ``next_offset`` when more follows."""
    return {JSON: MediaType(schema=Schema.model_validate({REF: f"{SCHEMA_REFERENCES}SearchPage"}))}


def summary_schemas(
    view: SchemaView, classes: Iterable[ClassDefinition], raw: dict[str, JsonSchema]
) -> dict[str, JsonSchema]:
    """The summary schema of each of ``classes`` by its component name, and its summary page's."""
    listed = list(classes)
    return {
        **{summary_name(cls): summary_schema(view, cls, raw) for cls in listed},
        **{summary_page_name(cls): summary_page_schema(cls) for cls in listed},
    }
