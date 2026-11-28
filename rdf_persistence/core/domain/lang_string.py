"""Language strings: an rdflib ``Literal`` with a well-formed language tag (langstring-support PD-10).

rdflib accepts a tag such as ``"en\\n"``, so the tag is checked here, with the one
pattern ``sparql.term()`` also uses.
"""

import re
from typing import Annotated, Any

from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema
from rdflib import Literal

LANGUAGE_TAG = re.compile(r"[A-Za-z]+(-[A-Za-z0-9]+)*")

_REFUSED = "a language string needs a well-formed language tag"
_VALUE_OBJECT_KEYS = frozenset({"@value", "@language"})


def _tagged(value: object) -> Literal:
    """The ``Literal`` of a tagged literal or of a ``{"@value", "@language"}`` object.

    Raises:
        ValueError: The value is anything else, or its tag is not well formed.
    """
    if isinstance(value, dict) and value.keys() == _VALUE_OBJECT_KEYS:
        text, tag = value["@value"], value["@language"]
        if not isinstance(text, str) or not isinstance(tag, str):
            raise ValueError(_REFUSED)
        try:
            value = Literal(text, lang=tag)
        except ValueError as error:  # rdflib refuses a tag such as "not a tag!"
            raise ValueError(_REFUSED) from error
    if not isinstance(value, Literal):
        raise ValueError(_REFUSED)
    if not value.language or not LANGUAGE_TAG.fullmatch(value.language):
        raise ValueError(_REFUSED)
    return value


def _value_object(literal: Literal) -> dict[str, str]:
    return {"@value": str(literal), "@language": str(literal.language)}


class _LangStringSchema:
    """The pydantic hooks of ``LangString``."""

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source: type[Any], handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        """Validate a tagged ``Literal`` or a value object; dump the ``Literal``, or the object in JSON."""
        return core_schema.no_info_plain_validator_function(
            _tagged,
            serialization=core_schema.plain_serializer_function_ser_schema(
                _value_object, return_schema=core_schema.dict_schema(), when_used="json"
            ),
        )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        """The value object, for validation and for serialisation alike."""
        return {
            "type": "object",
            "required": ["@value", "@language"],
            "additionalProperties": False,
            "properties": {"@value": {"type": "string"}, "@language": {"type": "string"}},
        }


LangString = Annotated[Literal, _LangStringSchema]
