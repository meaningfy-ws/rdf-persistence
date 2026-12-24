"""The lint step: ``lint.yaml``'s rules over the schema and its modules (PD-22)."""

import functools
import re
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from typing import Any
from unittest import mock

import yaml
from linkml.linter.config.datamodel.config import RuleLevel
from linkml.linter.linter import Linter, LinterProblem
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import metamodel_importmap
from rdf_persistence.schema.services.schema_slots import own_schemas
from rdf_persistence_generation.generated.rp_generation import CheckProblem
from rdf_persistence_generation.pipeline import Run

LINT_CONFIG = Path(__file__).parents[1] / "lint.yaml"
# Both messages of linkml's ``canonical_prefixes`` rule start with the schema's prefix; a test pins it.
PREFIX_RULE = "canonical_prefixes"
CANONICAL_PREFIX = re.compile(r"^Schema maps prefix '([^']+)'")
# The name Linter looks its SchemaView up by; a test pins it so a linkml upgrade cannot break the patch silently.
LINTER_SCHEMA_VIEW = "linkml.linter.linter.SchemaView"


@functools.cache
def _lint_config() -> dict[str, Any]:
    """The raw ``lint.yaml``, which is the shape ``Linter`` takes."""
    config: dict[str, Any] = yaml.safe_load(LINT_CONFIG.read_text(encoding="utf-8"))
    return config


def raised_rules() -> tuple[str, ...]:
    """The lint rules the toolkit makes errors (the keys of ``lint.yaml``'s ``rules``)."""
    rules = _lint_config()["rules"]
    return tuple(
        rule for rule, config in rules.items() if RuleLevel(config["level"]) == RuleLevel.error
    )


def _lint_files(run: Run) -> list[Path]:
    """The root schema and every module of its import closure kept beside it (not the metamodel's)."""
    modules = {
        Path(str(schema.source_file)).resolve()
        for schema in own_schemas(run.view, run.schema_path.parent)
    }
    return [run.schema_path, *sorted(modules - {run.schema_path.resolve()})]


@contextmanager
def metamodel_aware_linter() -> Iterator[None]:
    """Within it, ``Linter`` opens schemas through the metamodel import map (PD-22).

    shortcut: the linter builds its own SchemaView, so it is patched; upgrade when linkml's Linter
    accepts a SchemaView.
    """
    with mock.patch(LINTER_SCHEMA_VIEW, partial(SchemaView, importmap=metamodel_importmap())):
        yield


def _excluded(problem: LinterProblem, excluded: list[str]) -> bool:
    """True for a ``canonical_prefixes`` problem about a prefix the target excludes (both messages)."""
    named = CANONICAL_PREFIX.match(problem.message)
    return problem.rule_name == PREFIX_RULE and named is not None and named.group(1) in excluded


def _lint_problems(path: Path, excluded: list[str]) -> Iterator[CheckProblem]:
    with metamodel_aware_linter():
        for problem in Linter(_lint_config()).lint(str(path)):
            if problem.level != RuleLevel.error:
                continue  # warnings are not the toolkit's rules
            if _excluded(problem, excluded):
                continue
            yield CheckProblem(
                rule=problem.rule_name,
                element=Path(str(problem.schema_source)).name,
                message=problem.message,
            )


def lint_problems(run: Run) -> list[CheckProblem]:
    """Lint the schema and its modules with the raised rules; a problem repeated by two files is listed once."""
    excluded = run.target.canonical_prefixes_exclude or []
    found = (p for path in _lint_files(run) for p in _lint_problems(path, excluded))
    return list({p.model_dump_json(): p for p in found}.values())
