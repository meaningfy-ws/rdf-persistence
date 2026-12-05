"""Face tests' helpers (split-the-themes D-12): the public face of a class, a function or a module.

A face is recorded as a literal and compared with ``differences``. A class or function records its
members (a class's over its MRO, ``object`` apart) with their names, kinds and parameters ``(name, kind, default)``; annotations and module paths are
not recorded, so a type that moves changes its path, not the face. A module with ``__all__``
records each listed name with its kind, and ``face_of`` fails when a listed name is not defined.
"""

import inspect
import types

REQ = "<required>"
P = "POSITIONAL_OR_KEYWORD"
K = "KEYWORD_ONLY"
PO = "POSITIONAL_ONLY"
VP = "VAR_POSITIONAL"
VK = "VAR_KEYWORD"
SELF = ("self", P, REQ)


def _default(value: object) -> str:
    if value is inspect.Parameter.empty:
        return REQ
    if callable(value) and hasattr(value, "__qualname__"):
        return value.__qualname__
    text = repr(value)
    # an instance default prints its address, which changes per run: record its type instead
    return f"<{type(value).__qualname__} instance>" if " at 0x" in text else text


def _parameters(function) -> tuple:
    return tuple(
        (p.name, p.kind.name, _default(p.default))
        for p in inspect.signature(function).parameters.values()
    )


def _kind(function) -> str:
    inner = getattr(function, "__wrapped__", None)
    if inner is not None and inspect.isasyncgenfunction(inner):
        return "async context manager"
    if inspect.isasyncgenfunction(function):
        return "async generator"
    if inspect.iscoroutinefunction(function):
        return "async method"
    return "method"


def undefined_exports(module: types.ModuleType) -> list[str]:
    """The names in the module's ``__all__`` that the module does not define."""
    return [name for name in module.__all__ if not hasattr(module, name)]


def _module_kind(value: object) -> str:
    if inspect.isclass(value):
        return "class"
    if inspect.iscoroutinefunction(value):
        return "async function"
    if inspect.isroutine(value):
        return "function"
    return "constant"


def face_of(obj) -> dict:
    """The face of a module (name -> kind), a class (public members and ``__init__``) or a function."""
    if isinstance(obj, types.ModuleType):
        missing = undefined_exports(obj)
        assert not missing, f"{obj.__name__}.__all__ lists undefined names: {missing}"
        return {name: _module_kind(getattr(obj, name)) for name in obj.__all__}
    if not inspect.isclass(obj):
        return {obj.__name__: (_kind(obj), _parameters(obj))}
    face = {}
    # base first, so a member defined on a subclass wins, as attribute lookup does
    for cls in reversed(obj.__mro__):
        if cls is object:
            continue
        for name, raw in vars(cls).items():
            if name.startswith("_") and name != "__init__":
                continue
            if isinstance(raw, property):
                face[name] = ("property", ())
            elif callable(raw):
                face[name] = (_kind(raw), _parameters(raw))
            else:
                face[name] = ("attribute", ())
    return face


def differences(actual: dict, expected: dict) -> list[str]:
    """One line per member that differs, each naming the member."""
    lines = [f"{n}: missing" for n in expected if n not in actual]
    lines += [f"{n}: unexpected member" for n in actual if n not in expected]
    lines += [
        f"{n}: {actual[n]} != {expected[n]}"
        for n in expected
        if n in actual and actual[n] != expected[n]
    ]
    return lines
