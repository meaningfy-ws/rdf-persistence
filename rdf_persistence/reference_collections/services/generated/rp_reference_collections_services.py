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


class MemberList(ConfiguredBaseModel):
    "The members of a collection that the caller may read, and the number of members left out because the caller may not read them."
    member_iris: _Optional[list[str]] = _Field(default=None, title="Member IRIs", description="The IRIs of the members of a collection.")
    hidden_count: int = _Field(default=..., title="Hidden count", description="The number of referrers or members the caller may not read, so are not listed.", ge=0)
    by_rule_iris: _Optional[list[str]] = _Field(default=None, title="By-rule IRIs", description="Of the listed IRIs, those held by a rule only, not named.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
MemberList.model_rebuild()
