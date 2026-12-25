"""The dependencies a handler or an observer names, bound by name (message-bus PD-14)."""

import functools
import inspect
from collections.abc import Callable, Mapping
from typing import Any


def name_of(function: Callable[..., object]) -> str:
    """The name a handler or an observer goes by in a log line."""
    return getattr(function, "__qualname__", repr(function))


def _takers(function: Callable[..., Any]) -> list[inspect.Parameter]:
    """The parameters after the first two that a call by name can fill."""
    named = list(inspect.signature(function).parameters.values())[2:]
    return [p for p in named if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]


def bind(
    function: Callable[..., Any], dependencies: Mapping[str, Any], used: set[str]
) -> Callable[..., Any]:
    """``function`` with the dependencies its parameters name, after the first two, bound by name.

    Only a positional-or-keyword or keyword-only parameter takes one (``*args`` cannot be called by name).

    Raises:
        ValueError: A parameter after the first two has no default and no dependency.
    """
    takers = _takers(function)
    if missing := [p.name for p in takers if p.name not in dependencies and p.default is p.empty]:
        raise ValueError(
            f"{name_of(function)} needs {missing[0]}, which no dependency provides and has no default"
        )
    names = [p.name for p in takers if p.name in dependencies]
    if not names:
        return function
    used.update(names)
    bound = functools.partial(function, **{n: dependencies[n] for n in names})
    bound.__qualname__ = name_of(function)  # type: ignore[attr-defined]  # -- a partial takes attributes
    return bound
