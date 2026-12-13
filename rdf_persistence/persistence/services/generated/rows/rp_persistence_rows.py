from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal as _Decimal
from enum import Enum as _Enum
from typing import (
    Any as _Any,
    ClassVar as _ClassVar,
    Literal as _Literal,
    Optional as _Optional,
    Union as _Union
)

from pydantic import (
    BaseModel as _BaseModel,
    ConfigDict as _ConfigDict,
    Field as _Field,
    RootModel as _RootModel,
    SerializationInfo as _SerializationInfo,
    SerializerFunctionWrapHandler as _SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None


class ReferrerRow(ConfiguredBaseModel):
    "One link to a resource, as the store holds it: the referrer, its class, the class of the subject when it is a part, and the predicate, all IRIs; the schema names are the caller\u0027s to find."
    referrer: str = _Field(default=..., title="Referrer", description="The IRI of the aggregate root that holds the link.")
    referrer_class: str = _Field(default=..., title="Referrer class", description="The IRI of a class of the referrer; a root of several classes gives one row per class.")
    subject_class: _Optional[str] = _Field(default=None, title="Subject class", description="The IRI of the class of the statement\u0027s subject when that is a part of the referrer; absent when the subject is the referrer itself.")
    predicate: str = _Field(default=..., title="Predicate", description="The IRI of the predicate that links to the resource.")


class TermDefinition(ConfiguredBaseModel):
    "What a JSON-LD context makes of one term, as pyld processes it."
    term: str = _Field(default=..., title="Term", description="A term of a JSON-LD context, as the context spells it.")
    iri: _Optional[str] = _Field(default=None, title="IRI", description="The IRI the term maps to; absent for a term the context maps to null.")
    usable_as_prefix: bool = _Field(default=..., title="Usable as prefix", description="Whether the term may start a compact IRI (`term:suffix`), as pyld marks it.")


class TermMap(ConfiguredBaseModel):
    "What a JSON-LD context maps, read once from pyld, so a request expands an IRI without calling it."
    term_definitions: dict[str, TermDefinition] = _Field(default=..., title="Term definitions", description="The terms of the context, each keyed by its term.")
    vocab: _Optional[str] = _Field(default=None, title="Vocab", description="The context\u0027s `@vocab`, which expands a key no term maps; absent when it has none.")


class ReferenceSlot(ConfiguredBaseModel):
    "A slot that refers to a tenant aggregate: its JSON name and what its values may be (#884, #932)."
    key: str = _Field(default=..., title="Key", description="The JSON name of a slot of the model.")
    range_name: str = _Field(default=..., title="Range name", description="The name of the class a reference slot ranges over.")
    accepted: _Optional[list[str]] = _Field(default=None, title="Accepted", description="The IRIs of the range class and of the classes derived from it, which a value may be of.")
    tenant_root: bool = _Field(default=..., title="Tenant root", description="Whether the range is the tenant root, whose one value is the tenant\u0027s own IRI.")


class Reference(ConfiguredBaseModel):
    "One value of a reference slot in a body, with the slot\u0027s JSON name, the IRI named, and the slot (#932)."
    key: str = _Field(default=..., title="Key", description="The JSON name of a slot of the model.")
    value: str = _Field(default=..., title="Value", description="The IRI a body names.")
    slot: ReferenceSlot = _Field(default=..., title="Slot", description="The reference slot that holds a value.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
ReferrerRow.model_rebuild()
TermDefinition.model_rebuild()
TermMap.model_rebuild()
ReferenceSlot.model_rebuild()
Reference.model_rebuild()
