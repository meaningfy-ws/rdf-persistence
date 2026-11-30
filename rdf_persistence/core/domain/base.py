"""RpModel, the strict base of every metamodel class and of every consumer's generated class."""

from typing import Any, Self

from pydantic import BaseModel, ConfigDict, model_validator

_TYPE = "type"  # the key a read body names its class under


class RpModel(BaseModel):
    """A pydantic model that refuses unknown fields and validates every assignment.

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

    @model_validator(mode="before")
    @classmethod
    def _read_type(cls, data: Any) -> Any:
        """Take a read body's ``type`` when it names this class, and refuse any other.

        A read answer carries the class name under ``type``, which the model does not hold. A class
        with a field named or aliased ``type`` keeps it as its own. The caller's dict is not changed.
        """
        if not isinstance(data, dict) or _TYPE not in data:
            return data
        if any(_TYPE in (name, field.alias) for name, field in cls.model_fields.items()):
            return data
        if data[_TYPE] != cls.__name__:
            raise ValueError(f"a {cls.__name__} cannot be typed {data[_TYPE]!r}")
        return {key: value for key, value in data.items() if key != _TYPE}

    def replaced(self, **changes: object) -> Self:
        """A new model of the same class with ``changes`` applied; ``self`` is untouched.

        The fields that were set are carried over and merged with ``changes`` into one mapping, which
        the class validates like any construction: a value of the wrong type or a misspelt name is a
        ``ValidationError``, where ``model_copy(update=...)`` accepts both without a check.
        """
        kept = {name: getattr(self, name) for name in self.model_fields_set}
        return type(self)(**(kept | changes))
