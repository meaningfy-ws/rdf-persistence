"""The generated classes of some modules, found by the name of the schema class they come from.

``Mapper`` takes a ``GeneratedModels``. Its factories, ``generated_models`` and
``generated_models_of``, are defined in ``mapper``, which re-exports ``GeneratedModels``.
"""

from collections.abc import Iterable
from types import ModuleType

from linkml_runtime.utils.formatutils import camelcase

from rdf_persistence.core.domain.base import RpModel


class GeneratedModels:
    """The generated classes of some modules, found by the name of the schema class they come from."""

    def __init__(self, modules: Iterable[ModuleType]) -> None:
        self._by_name = {
            name: member
            for module in modules
            for name, member in vars(module).items()
            if isinstance(member, type)
            and issubclass(member, RpModel)
            and member.__module__ == module.__name__
        }

    def classes(self) -> dict[str, type[RpModel]]:
        """Every class, by its name in the generated module."""
        return dict(self._by_name)

    def named(self, schema_name: str) -> type[RpModel]:
        """The generated class of the schema class ``schema_name``; ``LookupError`` if there is none."""
        try:
            return self._by_name[camelcase(schema_name)]
        except KeyError:
            raise LookupError(f"no generated class for {schema_name}") from None
