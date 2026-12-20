"""The steps in the order they run."""

from rdf_persistence_generation.behaviour_files import write_behaviour
from rdf_persistence_generation.components.render import render as components_render
from rdf_persistence_generation.extensions import (
    jsonld_context,
    shacl,
)
from rdf_persistence_generation.extensions.asciidoc.render import render as asciidoc_render
from rdf_persistence_generation.extensions.pydantic_split.render import (
    render as pydantic_split_render,
)
from rdf_persistence_generation.lock_step import lock_problems, write_lock
from rdf_persistence_generation.pipeline import Step, check_step, render_step
from rdf_persistence_generation.steps.checks import boundary_problems, hard_problems, rules_problems
from rdf_persistence_generation.steps.lint import lint_problems
from rdf_persistence_generation.steps.writes import (
    components_folder,
    docs_folder,
    python_folder,
    write_diagrams,
    write_typescript,
)

LINT_STEP = check_step("lint", lint_problems)
BOUNDARY_STEP = check_step("boundary check", boundary_problems)
HARD_STEP = check_step("hard check", hard_problems)
RULES_STEP = check_step("rules check", rules_problems)
LOCK_CHECK_STEP = check_step("lock check", lock_problems)
PYTHON_STEP = render_step("python", pydantic_split_render, python_folder)
SHAPES_STEP = render_step("shapes", shacl.render, python_folder)
CONTEXT_STEP = render_step("context", jsonld_context.render, python_folder)
POLICY_STEP = Step("policy", write_behaviour, writes=True)
COMPONENTS_STEP = render_step("openapi components", components_render, components_folder)
TYPESCRIPT_STEP = Step("typescript", write_typescript, writes=True)
DIAGRAMS_STEP = Step("diagrams", write_diagrams, writes=True)
DOCS_STEP = render_step("docs", asciidoc_render, docs_folder)
# Last, so a draft is never written by a run whose earlier steps of the target failed.
LOCK_STEP = Step("lock", write_lock, writes=True)

# One step per line, in order; a later task adds its step here.
STEPS = (
    LINT_STEP,
    BOUNDARY_STEP,
    HARD_STEP,
    RULES_STEP,
    LOCK_CHECK_STEP,
    PYTHON_STEP,
    SHAPES_STEP,
    CONTEXT_STEP,
    POLICY_STEP,
    COMPONENTS_STEP,
    TYPESCRIPT_STEP,
    DIAGRAMS_STEP,
    DOCS_STEP,
    LOCK_STEP,
)
