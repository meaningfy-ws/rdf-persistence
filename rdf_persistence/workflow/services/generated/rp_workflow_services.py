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


class Assignable(ConfiguredBaseModel):
    "A principal who may be assigned in a tenant, with the sorted names of its roles on the tenant; empty for a principal that holds none by role."
    assignable_principal: str = _Field(default=..., title="Assignable principal", description="The IRI of the principal who may be assigned.")
    assignable_roles: _Optional[list[str]] = _Field(default=None, title="Assignable roles", description="The sorted names of the roles the principal holds on the tenant.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Assignable.model_rebuild()
