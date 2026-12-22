"""The ``_`` aliases of the library names a generated module imports (#243)."""

import ast

from linkml.generators.pydanticgen.template import Import, Imports, ObjectImport

TYPING = "typing"

# The library names a generated module refers to under `_` aliases, so no schema class shadows
# them (#243): a class named `Field` would rebind `Field`, and every later `x: str = Field(...)`
# would build that class. A generated class is named in camel case, which never starts with `_`;
# only a capitalised name needs an alias, since the lint refuses a lower-case class name
# (standard_naming), so `datetime`, `re` or `field_validator` are safe as they are.
LIBRARY_MODULES = frozenset({"decimal", "enum", "pydantic", "typing"})
SHADOWABLE = frozenset(
    {
        "Any",
        "BaseModel",
        "ClassVar",
        "ConfigDict",
        "Decimal",
        "Enum",
        "Field",
        "Literal",
        "Optional",
        "RootModel",
        "SerializationInfo",
        "SerializerFunctionWrapHandler",
        "Union",
    }
)


def alias_imports(imports: Imports) -> None:
    """Import every shadowable library name as its alias (``from pydantic import Field as _Field``)."""
    for each in imports.imports:
        if each.module in LIBRARY_MODULES:
            _alias_names(each.objects or [])


def _alias_names(objects: list[ObjectImport]) -> None:
    for name in objects:
        if name.name in SHADOWABLE:
            name.alias = f"_{name.name}"


def drop_imports(imports: Imports, names: set[str], *, only: str | None = None) -> None:
    """Import none of ``names`` from a schema's module (from ``only`` when given); a module left with no name is not imported."""
    for each in imports.imports:
        if _is_schema_import(each, only):
            each.objects = [name for name in each.objects or [] if name.name not in names]
    imports.imports = [each for each in imports.imports if each.objects != []]


def reroute_imports(imports: Imports, *, source: str, keep: frozenset[str], target: str) -> None:
    """Import from ``target`` the names ``source`` does not export (``keep`` is what it exports)."""
    moved = [
        name for each in imports.imports if each.module == source for name in _unlist(each, keep)
    ]
    if moved:
        home = _import_of(imports, target)
        home.objects = sorted([*(home.objects or []), *moved], key=lambda name: name.name)
    imports.imports = [each for each in imports.imports if each.objects != []]


def _import_of(imports: Imports, module: str) -> Import:
    """The import of ``module`` in ``imports``, added empty when there is none."""
    for each in imports.imports:
        if each.module == module:
            return each
    added = Import(module=module, objects=[])
    imports.imports.append(added)
    return added


def _unlist(each: Import, keep: frozenset[str]) -> list[ObjectImport]:
    """Remove from ``each`` the names not in ``keep``; the removed ones."""
    names = each.objects or []
    each.objects = [name for name in names if name.name in keep]
    return [name for name in names if name.name not in keep]


def _is_schema_import(each: Import, only: str | None) -> bool:
    return bool(each.module not in LIBRARY_MODULES and each.objects and only in (None, each.module))


def alias_leaf(pyrange: str) -> str:
    """A type's Python range (``Decimal``, ``Any``) as its alias; the caller knows it names no class."""
    return f"_{pyrange}" if pyrange in SHADOWABLE else pyrange


def alias_heads(expression: str) -> str:
    """Alias the library names an annotation subscripts (``Optional[...]``); its leaves are left as they are.

    A subscripted name is always the library's: a schema class is never subscripted. Offsets are
    in UTF-8 bytes, so the splice is done on the encoded text.
    """
    heads = [
        node.value.col_offset
        for node in ast.walk(ast.parse(expression, mode="eval"))
        if isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Name)
        and node.value.id in SHADOWABLE
    ]
    text = expression.encode()
    for offset in sorted(heads, reverse=True):
        text = text[:offset] + b"_" + text[offset:]
    return text.decode()


def import_type_checking(imports: Imports) -> None:
    """Add ``TYPE_CHECKING as _TYPE_CHECKING`` (the alias rule of #243) to the ``typing`` import."""
    guard = ObjectImport(name="TYPE_CHECKING", alias="_TYPE_CHECKING")
    for each in imports.imports:
        if each.module == TYPING and each.objects is not None:
            each.objects = sorted([*each.objects, guard], key=lambda o: o.name)
            return
    imports.imports.append(Import(module=TYPING, objects=[guard]))
