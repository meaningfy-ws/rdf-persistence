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
from rdf_persistence.core.domain.generated.rp_core import AggregateRoot


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None


class PrefixDeclaration(AggregateRoot):
    "One prefix of the tenant and the namespace it stands for. A prefix is declared at most once per tenant; several prefixes may share a namespace. The rules of form hold here, not on the slots, so a served request body that reuses the slots refuses nothing by pattern."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    prefix_name: str = _Field(default=..., title="Prefix name", description="A Turtle 1.1 PN_PREFIX, within the Basic Multilingual Plane: a letter first, then letters, digits, \u0027_\u0027, \u0027-\u0027, U+00B7 or \u0027.\u0027, not ending in \u0027.\u0027.")
    namespace_iri: str = _Field(default=..., title="Namespace IRI", description="An absolute IRI ending in \u0027#\u0027 or \u0027/\u0027.")

    @field_validator("prefix_name")
    def pattern_prefix_name(cls, v):
        pattern=re.compile("^[A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u02ff\u0370-\u037d\u037f-\u1fff\u200c-\u200d\u2070-\u218f\u2c00-\u2fef\u3001-\ud7ff\uf900-\ufdcf\ufdf0-\ufffd](?:[A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u02ff\u0370-\u037d\u037f-\u1fff\u200c-\u200d\u2070-\u218f\u2c00-\u2fef\u3001-\ud7ff\uf900-\ufdcf\ufdf0-\ufffd_\\-0-9\u00b7\u0300-\u036f\u203f-\u2040.]*[A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u02ff\u0370-\u037d\u037f-\u1fff\u200c-\u200d\u2070-\u218f\u2c00-\u2fef\u3001-\ud7ff\uf900-\ufdcf\ufdf0-\ufffd_\\-0-9\u00b7\u0300-\u036f\u203f-\u2040])?$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid prefix_name format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid prefix_name format: " + str(v)
            raise ValueError(err_msg)
        return v

    @field_validator("namespace_iri")
    def pattern_namespace_iri(cls, v):
        pattern=re.compile("^[A-Za-z][A-Za-z0-9+.\\-]*:[^\\x00-\\x20\u003c\u003e\"{}|\\\\^`]*[#/]$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid namespace_iri format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid namespace_iri format: " + str(v)
            raise ValueError(err_msg)
        return v


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
PrefixDeclaration.model_rebuild()
