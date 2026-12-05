"""Steps of ``model_reference.feature``: ``rp-generate`` writes the class reference of a copy of the toy library.

Each scenario copies the toy library to ``tmp_path``, makes the copy ask for a reference (the
``docs`` key of its ``pyproject.toml``) and calls ``cli.main`` there. The helpers are those of
``generation.feature`` (``toy_run``); the steps are redefined here because pytest-bdd binds a step
to the module that declares it.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from pytest_bdd import given, parsers, scenario, scenarios, then, when

from .toy_run import TOY, copy_toy, edit, generate, tree

pytestmark = pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "the toy library's reference is the golden file",
)


# the hosted runner ran these more than 4 x slower than locally (safe-defaults-and-green-nightly D-16)
@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow from the workflow files beside the schema",
    "a reference page edited by hand",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario("model_reference.feature", "A reference page edited by hand is reported")
def test_a_reference_page_edited_by_hand_is_reported() -> None:
    pass


@pytest.mark.spec(
    "rp-generation",
    "The reference shows the roles of the roles file beside the schema",
    "a roles file changed after generation",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario("model_reference.feature", "A role added without regenerating is reported as stale")
def test_a_role_added_without_regenerating_is_reported_as_stale() -> None:
    pass


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow from the workflow files beside the schema",
    "a workflow file changed after generation",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario("model_reference.feature", "A workflow changed without regenerating is reported as stale")
def test_a_workflow_changed_without_regenerating_is_reported_as_stale() -> None:
    pass


@pytest.mark.spec(
    "rp-generation",
    "The reference shows the roles of the roles file beside the schema",
    "an invalid roles file",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario(
    "model_reference.feature",
    "An invalid policy in the model stops generation and nothing is written",
)
def test_an_invalid_policy_in_the_model_stops_generation_and_nothing_is_written() -> None:
    pass


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow from the workflow files beside the schema",
    "an invalid workflow file",
)
@pytest.mark.slow
@pytest.mark.timeout(600)
@scenario(
    "model_reference.feature",
    "An invalid workflow in the model stops generation and nothing is written",
)
def test_an_invalid_workflow_in_the_model_stops_generation_and_nothing_is_written() -> None:
    pass


scenarios("model_reference.feature")

DOCS = "domain/generated/docs"
MANIFEST = "domain/generated/rp-manifest.json"
REVIEW = "domain/generated/workflows/review.workflow.yaml"
ROLES = "domain/generated/library.roles.yaml"
BOOKS_PAGE = f"{DOCS}/books.adoc"
LAST_TRANSITION = "  comment_required: true\n"
ADDED_TRANSITION = "- from_state: accepted\n  to_state: draft\n  transition_roles:\n  - librarian\n"
LAST_ROLE = "- role: app-editor\n  level: system\n  actions:\n  - read\n  - modify\n"
ADDED_ROLE = "- role: auditor\n  level: tenant\n  actions:\n  - read\n"
REGENERATE_COMMAND = "run `rp-generate` to regenerate, then commit the result"
PAGES = (
    "audits",
    "books",
    "books_activities",
    "library_access",
    "library_tenant",
    "scans",
    "templates",
)


class Reference:
    """What one scenario has built and seen so far."""

    def __init__(self, tmp_path: Path) -> None:
        self.folder = tmp_path / "library"
        self.code: int | None = None
        self.error = ""
        self.pages_before: dict[str, bytes] = {}

    @property
    def project(self) -> Path:
        return self.folder / "pyproject.toml"

    @property
    def pages(self) -> dict[str, bytes]:
        return tree(self.folder / DOCS) if (self.folder / DOCS).exists() else {}


@pytest.fixture
def reference(tmp_path: Path) -> Reference:
    return Reference(tmp_path)


def asking_for_a_reference(reference: Reference) -> None:
    copy_toy(reference.folder)


@given("a copy of the toy library that asks for a reference")
def a_copy_asking(reference: Reference) -> None:
    asking_for_a_reference(reference)


@given("a copy of the toy library that has been generated")
def a_generated_copy(reference: Reference, capsys: pytest.CaptureFixture[str]) -> None:
    asking_for_a_reference(reference)
    code, error = generate(reference.project, capsys)
    assert code == 0, f"the toy must generate: {error}"
    reference.pages_before = reference.pages
    assert reference.pages_before, "the toy that asks for a reference must have generated pages"


@when("the library is generated")
def generated(reference: Reference, capsys: pytest.CaptureFixture[str]) -> None:
    reference.code, reference.error = generate(reference.project, capsys)


@when("the freshness of the generated files is checked")
def checked(reference: Reference, capsys: pytest.CaptureFixture[str]) -> None:
    reference.code, reference.error = generate(reference.project, capsys, "--check")


@when("a transition is added to the review workflow")
def transition_added(reference: Reference) -> None:
    edit(reference.folder / REVIEW, LAST_TRANSITION, LAST_TRANSITION + ADDED_TRANSITION)


@when("a line of the books reference page is changed by hand")
def page_edited(reference: Reference) -> None:
    edit(reference.folder / BOOKS_PAGE, "== Book\n", "== Tome\n")


def edit_annotation(reference: Reference, name: str, change: Callable[[Any], None]) -> None:
    """Change the value of the root schema's annotation ``name`` in the copy, through its parsed YAML."""
    root = reference.folder / "library.yaml"
    schema = yaml.safe_load(root.read_text(encoding="utf-8"))
    change(schema["annotations"][name]["value"])
    root.write_text(yaml.safe_dump(schema, sort_keys=False), encoding="utf-8")


@when(parsers.parse('the root schema\'s rp_workflows lists the state "{state}" twice'))
def state_twice(reference: Reference, state: str) -> None:
    edit_annotation(
        reference,
        "rp_workflows",
        lambda workflows: workflows[0]["workflow_states"].append(state),
    )


@when(parsers.parse('the root schema\'s rp_policy gives a role the level "{level}"'))
def role_level(reference: Reference, level: str) -> None:
    edit_annotation(reference, "rp_policy", lambda policy: policy["roles"][0].update(level=level))


@when("a role is added to the roles file")
def role_added(reference: Reference) -> None:
    edit(reference.folder / ROLES, LAST_ROLE, LAST_ROLE + ADDED_ROLE)


@then("generation succeeds")
def succeeds(reference: Reference) -> None:
    assert reference.code == 0, f"generation failed with {reference.code}: {reference.error}"


@then("generation fails")
def fails(reference: Reference) -> None:
    assert reference.code == 1, f"expected exit 1, got {reference.code}: {reference.error}"


@then("the check fails")
def check_fails(reference: Reference) -> None:
    fails(reference)


@then("there is one reference page for each module that defines a class or a list of values")
def one_page_each(reference: Reference) -> None:
    assert sorted(reference.pages) == [f"{m}.adoc" for m in PAGES], (
        f"the pages are not those of the modules: {sorted(reference.pages)}"
    )


@then("the reference pages equal the committed ones")
def pages_equal_committed(reference: Reference) -> None:
    committed = tree(TOY / DOCS)
    assert reference.pages == committed, "a generated page differs from the committed one"


@then("the manifest lists the reference pages")
def manifest_lists_pages(reference: Reference) -> None:
    text = (reference.folder / MANIFEST).read_text(encoding="utf-8")
    missing = [m for m in PAGES if f"{DOCS}/{m}.adoc" not in text]
    assert not missing, f"the manifest does not list the pages of {missing}"


@then("it names the review workflow file")
def names_review(reference: Reference) -> None:
    assert REVIEW in reference.error, f"{REVIEW} is not named in {reference.error!r}"


@then("it names the books reference page")
def names_books_page(reference: Reference) -> None:
    assert BOOKS_PAGE in reference.error, f"{BOOKS_PAGE} is not named in {reference.error!r}"


@then("it names the roles file")
def names_roles(reference: Reference) -> None:
    assert ROLES in reference.error, f"{ROLES} is not named in {reference.error!r}"


@then("it names the command that regenerates")
def names_command(reference: Reference) -> None:
    assert REGENERATE_COMMAND in reference.error, (
        f"the regenerate command is not named in {reference.error!r}"
    )


@then(parsers.parse('the problem names "{name}"'))
def problem_names(reference: Reference, name: str) -> None:
    assert name in reference.error, f"{name} is not named in {reference.error!r}"


@then("no reference page has changed")
def pages_unchanged(reference: Reference) -> None:
    assert reference.pages == reference.pages_before, "a reference page changed or went missing"
