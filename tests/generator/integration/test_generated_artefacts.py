"""The artefacts a fresh generation writes hold up outside the generator: shapes, context, frames, TypeScript (PD-12).

The toy library is generated once per session (``fresh_toy``); nothing here reads the committed
``domain/generated/`` folder.
"""

import json
import os
import subprocess
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import pytest
import yaml
from linkml_runtime.utils.schemaview import SchemaView
from pyld import jsonld
from rdflib import SH, Graph

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import InvalidBody
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_structure import generation_view
from rdf_persistence.schema.services.shacl import validate_locked
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.testkit.conformance import Conformance, load_cases
from rdf_persistence_generation.testkit.roundtrip import without_framing

from .generated_project import (
    EXAMPLE_1_CLIENT,
    EXAMPLE_1_TYPES,
    example_1_project,
    generate_project,
    set_client_key,
    toy_copy,
)

pytestmark = pytest.mark.spec(
    "rp-generation", "The generator has its own test pyramid", confidence="medium"
)

ROOT = Path(__file__).parents[3]
CASES = ROOT / "tests" / "fixtures" / "conformance" / "cases.yaml"
INTEGRATION = Path(__file__).parent
TSC = ["npx", "-y", "-p", "typescript@5.9.3", "tsc", "--noEmit", "--strict"]  # the Makefile's pin

# The SHACL constraint component that reports each kind of constraint (the case's `kind`).
COMPONENT = {
    "required": "MinCountConstraintComponent",
    "range_type": "DatatypeConstraintComponent",
    "range_enum": "InConstraintComponent",
    "pattern": "PatternConstraintComponent",
    "identifier": "NodeKindConstraintComponent",  # no id: a blank node, which the shape refuses
    "closed": "ClosedConstraintComponent",
    "exactly_one_of": "XoneConstraintComponent",
    "unique_keys": "SPARQLConstraintComponent",
    "value_bounds": "MinInclusiveConstraintComponent",
}


@dataclass(frozen=True)
class Fresh:
    """The fresh toy's schema view and the router's reader of its freshly generated documents."""

    conformance: Conformance
    folder: Path

    @property
    def view(self) -> SchemaView:
        return self.conformance.view


@cache
def _opened(schema: Path) -> Fresh:
    view = generation_view(schema, roots=toolkit_roots())
    folder = schema.parent / "domain" / "generated"
    documents = Documents(view, folder)
    return Fresh(
        Conformance(view=view, models={}, shapes=documents.shapes, documents=documents), folder
    )


@pytest.fixture
def fresh(fresh_toy: Path) -> Fresh:
    return _opened(fresh_toy / "library.yaml")


def _rows(files: str) -> list:
    """One parameter per instance file of the cases of the toy library (rows of other schemas are theirs)."""
    toy = ROOT / "tests" / "fixtures" / "library" / "library.yaml"
    classes = set(generation_view(toy, roots=toolkit_roots()).all_classes())
    return [
        pytest.param(case.kind, case.class_name, Path(file), id=f"{case.kind}-{Path(file).stem}")
        for case in load_cases(CASES)
        if case.class_name in classes
        for file in getattr(case, files) or []
    ]


def _verdict(fresh: Fresh, class_name: str, file: Path) -> tuple[bool, set[str]]:
    """Whether the fresh shapes accept the instance, and the components the report names."""
    data = yaml.safe_load(file.read_text(encoding="utf-8"))
    body = fresh.conformance.public(class_name, data)
    graph = fresh.conformance.documents.expand(body, fresh.view.get_class(class_name))
    conforms, report, _ = validate_locked(graph, fresh.conformance.shapes)
    named = {str(c).rpartition("#")[2] for c in report.objects(None, SH.sourceConstraintComponent)}
    return conforms, named


@pytest.mark.spec(
    "rp-generation",
    "The generator has its own test pyramid",
    "fresh shapes judge the conformance cases",
)
@pytest.mark.parametrize(("kind", "class_name", "file"), _rows("valid"))
def test_a_valid_instance_conforms_to_the_fresh_shapes(
    fresh: Fresh, kind: str, class_name: str, file: Path
) -> None:
    conforms, named = _verdict(fresh, class_name, file)
    assert conforms, f"the fresh shapes refuse a valid {kind} instance of {class_name}: {named}"


@pytest.mark.spec(
    "rp-generation",
    "The generator has its own test pyramid",
    "fresh shapes judge the conformance cases",
)
@pytest.mark.parametrize(("kind", "class_name", "file"), _rows("invalid"))
def test_an_invalid_instance_does_not_conform_and_the_report_names_the_kind(
    fresh: Fresh, kind: str, class_name: str, file: Path
) -> None:
    try:
        conforms, named = _verdict(fresh, class_name, file)
    except InvalidBody as refused:
        # The router refuses a key the class has no slot for before the shapes see the body.
        assert kind == "closed", f"only a closed case is refused by the reader: {refused}"
        return
    assert not conforms, f"the fresh shapes accept an invalid {kind} instance of {class_name}"
    assert COMPONENT[kind] in named, f"the report names {named}, not the {kind} constraint"


def test_the_toy_cases_cover_every_kind_the_report_is_asserted_on() -> None:
    kinds = {p.values[0] for p in _rows("invalid")}
    assert kinds == set(COMPONENT), (
        "a kind has no invalid toy instance, or COMPONENT has a stale one"
    )


BOOK = {"id": "https://example.org/library/b1", "label": "Dune", "description": "A desert planet."}


@pytest.mark.spec("rp-generation", "The generator has its own test pyramid")
def test_a_book_body_expands_to_the_schema_predicates_and_frames_back_to_itself(
    fresh: Fresh,
) -> None:
    context = fresh.conformance.documents.context
    book = fresh.view.get_class("Book")
    document = {"@context": context, "@type": "Book", **BOOK}
    expanded = json.dumps(jsonld.expand(document))  # PyLD with the fresh context
    triples = Graph().parse(data=expanded, format="json-ld")
    predicates = {str(p) for p in triples.predicates()}
    expected = {
        str(fresh.view.get_uri(slot, expand=True))
        for slot in fresh.view.class_induced_slots("Book")
        if json_name(slot) in BOOK and json_name(slot) != "id"
    }
    assert expected, "the body names no slot"
    assert expected <= predicates, f"the expansion lacks {expected - predicates}"
    framed = fresh.conformance.documents.frame(fresh.conformance.documents.expand(BOOK, book), book)
    assert without_framing(framed) == BOOK, "the framed body differs from the body"


def run_tsc(files: list[Path], path: str | None = None) -> None:
    """Run ``tsc`` through ``npx`` on ``files`` (with ``path`` as PATH, if given); fail without Node."""
    env = {**os.environ, **({"PATH": path} if path is not None else {})}
    try:
        done = subprocess.run(
            [*TSC, *map(str, files)], capture_output=True, text=True, check=False, env=env
        )
    except FileNotFoundError:
        pytest.fail("npx is not on PATH: install Node 20 or later to run the TypeScript check")
    assert done.returncode == 0, f"tsc failed:\n{done.stdout}{done.stderr}"


@pytest.mark.spec("rp-generation", "The generator has its own test pyramid")
@pytest.mark.slow
def test_the_fresh_typescript_compiles_strictly(fresh_toy: Path) -> None:
    # rp_client.ts (openapi-fetch) and rp_client_fake.ts (async, bare tsc targets ES5) are left out;
    # `make typecheck-client` compiles both
    files = sorted(
        f
        for f in (fresh_toy / "web" / "src" / "domain" / "generated").glob("*.ts")
        if f.name not in {"rp_client.ts", "rp_client_fake.ts"}
    )
    assert files, "the generation wrote no TypeScript"
    run_tsc(files)


@pytest.mark.spec(
    "rp-typescript-client",
    "The client is written to the folder its entry names",
    "a server-only folder",
)
@pytest.mark.slow
def test_the_typescript_folder_holds_no_client_and_compiles_bare(tmp_path: Path) -> None:  # TC-1.2f
    project = example_1_project(tmp_path / "library")
    types = project / EXAMPLE_1_TYPES
    assert not (types / "rp_client.ts").exists(), "the client is not in the TypeScript folder"
    assert (project / EXAMPLE_1_CLIENT / "rp_client.ts").is_file(), "it is in the client folder"
    run_tsc(sorted(types.glob("*.ts")))  # no node_modules: nothing imports a runtime package


@pytest.mark.spec(
    "rp-generation",
    "A TypeScript target may hold the client runtime",
    "the runtime moved from the TypeScript folder",
)
def test_a_key_changed_to_a_folder_moves_the_client(tmp_path: Path) -> None:  # TC-1.2e
    pyproject = toy_copy(tmp_path / "library")
    generate_project(pyproject)
    old = pyproject.parent / EXAMPLE_1_TYPES / "rp_client.ts"
    assert old.is_file(), "the first run writes the client beside the types"
    set_client_key(pyproject, f'"{EXAMPLE_1_CLIENT}"')
    generate_project(pyproject)
    assert (pyproject.parent / EXAMPLE_1_CLIENT / "rp_client.ts").is_file(), "written in the folder"
    assert not old.exists(), "the first run's copy is deleted"


def test_a_missing_node_is_a_failure_that_says_to_install_it(tmp_path: Path) -> None:
    with pytest.raises(pytest.fail.Exception, match="install Node 20"):
        run_tsc([], path=str(tmp_path))


@pytest.mark.spec(
    "rp-generation", "The identifier keeps its JSON-LD term", "the toolkit's API context"
)
@pytest.mark.parametrize(
    ("context_file", "batch_terms"),
    [
        (ROOT / "rdf_persistence" / "api" / "entrypoints" / "generated" / "context.jsonld", True),
        (
            ROOT / "tests" / "fixtures" / "library" / "services" / "generated" / "context.jsonld",
            True,
        ),
        (ROOT / "rdf_persistence" / "core" / "domain" / "generated" / "context.jsonld", False),
        (
            ROOT / "tests" / "fixtures" / "library" / "domain" / "generated" / "context.jsonld",
            False,
        ),
    ],
    ids=["api", "toy-services", "core", "toy-domain"],
)
def test_a_committed_context_keeps_id_for_the_identifier(
    context_file: Path, batch_terms: bool
) -> None:
    """#612, D-3: `id` is `@id` in every committed context; the batch slots shown as `id` keep their names."""
    context = json.loads(context_file.read_text(encoding="utf-8"))["@context"]
    assert context["id"] == "@id", f"id is not the identifier: {context['id']}"
    if batch_terms:
        named = {term: context.get(term) for term in ("operation_id", "result_id")}
        assert all(isinstance(entry, dict) for entry in named.values()), f"batch terms: {named}"


def _ignores(config: pytest.Config, folder: Path) -> bool:
    """Whether the session's ``--ignore`` or ``--ignore-glob`` options leave out ``folder``."""
    base = Path(config.invocation_params.dir)
    ignored = [(base / path).resolve() for path in config.getoption("ignore") or []]
    globs = config.getoption("ignore_glob") or []
    return folder.resolve() in ignored or any(folder.match(glob) for glob in globs)


def test_the_tier_loads_no_container_plugin(request: pytest.FixtureRequest) -> None:
    """No container starts in this lane, so the session has not registered the fixtures plugin (D-20 S3, D-27, D-29).

    The generator's e2e conftest registers it whenever a session collects ``tests/generator``;
    the lanes that run this tier ignore ``tests/generator/e2e`` so that it never does. The
    session assertion therefore holds only when the session ignores that folder: ``make
    test-containers`` collects it on purpose, loads the plugin and runs this tier too, and
    asserts nothing here. The static scan of the tier's conftests holds in every session.
    """
    e2e = ROOT / "tests" / "generator" / "e2e"
    if _ignores(request.config, e2e):
        registered = request.config.pluginmanager.has_plugin(
            "rdf_persistence.testkit.containers.fixtures"
        )
        assert not registered, (
            "the container fixtures plugin is registered: tests/generator/e2e was collected"
        )
    sources = [*INTEGRATION.rglob("conftest.py"), INTEGRATION.parent / "conftest.py"]
    named = [
        str(path)
        for path in sources
        if path.exists()
        and any(
            word in path.read_text(encoding="utf-8")
            for word in ("testkit.containers", "load_container_plugin", "CONTAINER_PLUGIN")
        )
    ]
    assert named == [], f"these conftests load the container plugin: {named}"
