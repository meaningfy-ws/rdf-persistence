"""RpModel, the strict base of every metamodel class and of every consumer's generated class."""

from typing import Any, ClassVar, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    GetJsonSchemaHandler,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema

_TYPE = "type"  # the key a read body names its class under
_SERIALIZATION = "serialization"  # the JSON-schema mode that describes a dump
_ALLOW = "allow"  # the extra setting of a class that models an outside service's answer


def _field_keys(cls: type[BaseModel]) -> set[str | None]:
    """The names and aliases of the fields of ``cls``."""
    return {*cls.model_fields, *(field.alias for field in cls.model_fields.values())}


def _keeps_type(cls: type[BaseModel]) -> bool:
    """Whether ``cls`` holds a ``type`` key itself: as a field, or as an allowed extra."""
    return cls.model_config.get("extra") == _ALLOW or _TYPE in _field_keys(cls)


# nosemgrep: mfy-model-not-on-strict-base -- this class is the shared strict base itself
class RpModel(BaseModel):
    """A pydantic model that refuses unknown fields, except a read body's own ``type``, and validates every assignment.

    The settings other than ``extra`` and ``validate_assignment`` are those gen-pydantic's own base
    sets, so generated classes keep their usual behaviour: ``validate_by_name`` and
    ``serialize_by_alias`` for aliased slots, ``validate_default`` so a default is checked too, and
    ``use_enum_values`` so enum slots hold plain strings that serialise as they are.
    """

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        validate_by_name=True,
        serialize_by_alias=True,
        validate_default=True,
        use_enum_values=True,
    )

    __rp_member__: ClassVar[bool] = (
        False  # the generator sets True on a member of a generated union (D-13)
    )

    @model_serializer(mode="wrap")
    def _dump_member_type(self, handler: SerializerFunctionWrapHandler):  # type: ignore[no-untyped-def, unused-ignore]  # -- an annotated Any return empties the JSON schema (DD-7)
        """Name the class under ``type`` in the dump of a union member, so the dump validates back as it.

        Only a marked class gets the key, and never one that holds ``type`` itself; every other model
        dumps as the handler does. A subclass held in a union field reaches here as itself.
        The return is left unannotated on purpose: an ``Any`` return makes pydantic's serialization
        JSON schema of every model ``{}`` (DD-7).
        """
        data = handler(self)
        cls = type(self)
        if cls.__rp_member__ and not _keeps_type(cls) and isinstance(data, dict):
            data[_TYPE] = cls.__name__
        return data

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        """Add the optional ``type`` the dump of a marked class carries to its serialization schema (DD-7)."""
        schema = handler(core_schema)
        if handler.mode == _SERIALIZATION and cls.__rp_member__ and not _keeps_type(cls):
            target = handler.resolve_ref_schema(schema)
            target.setdefault("properties", {})[_TYPE] = {"title": "Type", "type": "string"}
        return schema

    @model_validator(mode="before")
    @classmethod
    def _read_type(cls, data: Any) -> Any:
        """Take a read body's ``type`` when it names this class, and refuse any other.

        A read answer carries the class name under ``type``, which the model does not hold. A class
        with a field named or aliased ``type`` keeps it as its own, and so does a class that allows
        extra fields (an outside service's answer). The caller's dict is not changed.
        """
        if not isinstance(data, dict) or _TYPE not in data or _keeps_type(cls):
            return data
        if data[_TYPE] != cls.__name__:
            raise ValueError(f"a {cls.__name__} cannot be typed {data[_TYPE]!r}")
        rest = dict(data)
        del rest[_TYPE]
        return rest

    def replaced(self, **changes: object) -> Self:
        """A new model of the same class with ``changes`` applied; ``self`` is untouched.

        The fields that were set are carried over and merged with ``changes`` into one mapping, which
        the class validates like any construction: a value of the wrong type or a misspelt name is a
        ``ValidationError``, where ``model_copy(update=...)`` accepts both without a check.
        """
        kept = {name: getattr(self, name) for name in self.model_fields_set}
        return type(self)(**(kept | changes))
