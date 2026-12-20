"""``canonical-prefixes-exclude`` silences the lint's prefix rule for the prefixes a target names (D-2).

The lint runs through real linkml, so a linkml upgrade that rewords the rule's message fails here
(RISK-1) instead of failing a consumer's build.
"""

import re
from pathlib import Path

import pytest

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.cli import build_parser
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.exceptions import ConfigError
from rdf_persistence_generation.pipeline import Run
from rdf_persistence_generation.steps.lint import lint_problems

pytestmark = pytest.mark.spec(
    "rp-generation", "A consumer may keep a deliberate prefix binding", confidence="medium"
)

RML = (
    "rml: http://semweb.mmlab.be/ns/rml#"  # the canonical namespace of rml is http://w3id.org/rml/
)
DCT = "dct: http://purl.org/dc/terms/"  # the canonical prefix of that namespace is dcterms

SCHEMA = """
id: https://example.org/lint
name: lint
title: Lint
description: A schema that binds prefixes.
prefixes:
  lint: https://example.org/lint#
  linkml: https://w3id.org/linkml/
  {bindings}
default_prefix: lint
imports: [linkml:types]
default_range: string
classes:
  Thing:
    title: Thing
    description: A thing.
    class_uri: lint:Thing
"""

PYPROJECT = """
[tool.rp-generate]
schema = "lint.yaml"
package = "lint.domain.generated"
{key}
"""


def flagged(tmp_path: Path, bindings: list[str], key: str) -> set[str]:
    """The prefixes the ``canonical_prefixes`` rule still flags for a schema binding ``bindings``."""
    (tmp_path / "lint.yaml").write_text(
        SCHEMA.format(bindings="\n  ".join(bindings)), encoding="utf-8"
    )
    (tmp_path / "pyproject.toml").write_text(PYPROJECT.format(key=key), encoding="utf-8")
    (target,) = read_targets(tmp_path / "pyproject.toml", build_parser().parse_args([]))
    view = load_schema(tmp_path / "lint.yaml")
    run = Run(target=target, base=tmp_path, staging=tmp_path / "staging", view=view)
    return {
        match.group(1)
        for problem in lint_problems(run)
        if problem.rule == "canonical_prefixes"
        and (match := re.match(r"Schema maps prefix '([^']+)'", problem.message))
    }


@pytest.mark.spec(
    "rp-generation",
    "A consumer may keep a deliberate prefix binding",
    "A legacy namespace bound on purpose",
)
@pytest.mark.parametrize(
    ("bindings", "key", "expected"),
    [
        pytest.param([RML], "", {"rml"}, id="no-key-fails"),
        pytest.param([RML], 'canonical-prefixes-exclude = ["rml"]', set(), id="named-passes"),
        pytest.param(
            [RML, DCT],
            'canonical-prefixes-exclude = ["rml"]',
            {"dct"},
            id="named-prefix-only",
        ),
        pytest.param(
            [DCT],
            'canonical-prefixes-exclude = ["dct"]',
            set(),
            id="prefix-for-namespace-message-silenced",
        ),
        pytest.param(
            [RML], 'canonical-prefixes-exclude = ["dct"]', {"rml"}, id="unbound-prefix-no-effect"
        ),
    ],
)
def test_the_prefix_rule_skips_only_the_prefixes_a_target_excludes(
    tmp_path: Path, bindings: list[str], key: str, expected: set[str]
) -> None:
    assert flagged(tmp_path, bindings, key) == expected, "the prefixes the rule still flags"


def test_a_key_that_is_not_a_list_of_strings_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="canonical-prefixes-exclude"):
        flagged(tmp_path, [RML], 'canonical-prefixes-exclude = "rml"')
