"""Spec rp-generation: a hand-written domain class is caught, and this repo has none (PD-28)."""

import shutil
from pathlib import Path

import pytest

from rdf_persistence.testkit.guards import SCANNED_LAYERS, assert_models_generated
from tests.unit.layout_table import TURNED_ON

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact"
)

REPO = Path(__file__).resolve().parents[3]
GENERATOR = "rdf_persistence_generation"
CONTROL = REPO / "test-control" / "rdf_persistence_test_control"  # the test-control package (DD-8)


@pytest.mark.spec(
    "rp-generation",
    "LinkML is the single source of every model artefact",
    "a hand-written domain class",
)
def test_hand_written_domain_class_fails_the_guard_and_names_it(tmp_path):
    shutil.copytree(
        REPO / "rdf_persistence",
        tmp_path / "rdf_persistence",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    planted = tmp_path / "rdf_persistence" / "core" / "domain" / "handwritten.py"
    planted.write_text(
        "from pydantic import BaseModel\n\n\nclass Handwritten(BaseModel):\n    x: int\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError) as err:
        assert_models_generated(tmp_path / "rdf_persistence", roots=[], layers=("core",))
    assert "Handwritten" in str(err.value), "the class is named"
    assert "core/domain/handwritten.py:4" in str(err.value), "the file and line are named"


@pytest.mark.parametrize(
    ("name", "layer"),
    [
        ("rdf_persistence", "persistence"),  # a theme: every layer folder of it
        ("rdf_persistence", "testkit"),
        (GENERATOR, ""),  # the generator is a package of its own: its whole tree is the layer
    ],
    ids=["theme", "testkit", "generator"],
)
def test_a_hand_written_record_in_a_widened_layer_is_caught_only_when_the_layer_is_scanned(
    tmp_path, name, layer
):
    shutil.copytree(
        REPO / name,
        tmp_path / name,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (tmp_path / name / layer / "record.py").write_text(
        "from dataclasses import dataclass\n\n\n@dataclass\nclass Record:\n    x: int\n",
        encoding="utf-8",
    )
    package = tmp_path / name
    where = f"{name}/{layer}/" if layer else f"{name}/"
    assert_models_generated(package, roots=[], allow=HAND_WRITTEN)  # the default layers ignore it
    with pytest.raises(AssertionError, match=f"{where}record.py:5"):
        assert_models_generated(package, roots=[], layers=(layer,), allow=HAND_WRITTEN)


# Every plain data record of adapters, generation and testkit is generated (PD-24); what stays hand-written
# holds a foreign runtime object that LinkML cannot express.
# A type that subclasses a LinkML generator or template class is not flagged by the guard, so it
# needs no entry here.
HAND_WRITTEN = (
    # holds the open tar a dump's thread step opens, so a cancelled caller still closes it (D-3)
    "rdf_persistence/tenancy/services/tenant_archive.py:Writer",
    # holds the open tar, gzip stream and members a restore's head step opens, so a cancelled caller still closes it (D-3)
    "rdf_persistence/tenancy/services/tenant_archive.py:Head",
    # holds a SchemaView, the loaded schema a step reads
    "rdf_persistence_generation/pipeline.py:Run",
    # holds a callable, the function a step runs
    "rdf_persistence_generation/pipeline.py:Step",
    # holds the callables of a run's project checks, the options of generate (generator-layers D-9)
    "rdf_persistence_generation/pipeline.py:RunOptions",
    # holds the steps, a callable each, one run passes between its targets (generator-layers D-9)
    "rdf_persistence_generation/pipeline.py:_Batch",
    # a NamedTuple read as the tuple it replaces, sorted and compared by position (generator-layers D-11)
    "rdf_persistence_generation/checks/project_iris.py:Entry",
    # a dataclass subclass of gen-pydantic's PydanticGenerator, configured by its own fields
    "rdf_persistence_generation/extensions/pydantic_split/generator.py:SplitPydanticGenerator",
    # a dataclass subclass of gen-typescript's TypescriptGenerator, configured by its source_folder (generator-layers D-12)
    "rdf_persistence_generation/extensions/typescript/generator.py:ToolkitTypescriptGenerator",
    # a dataclass subclass of gen-shacl's ShaclGenerator
    "rdf_persistence_generation/extensions/shacl.py:RpShaclGenerator",
    # holds a SchemaView, the generated classes and an rdflib Graph of the shapes
    "rdf_persistence_generation/testkit/conformance.py:Conformance",
    # holds a callable, the rely_on of the transaction a write guard is handed (nested-collections PD-5)
    "rdf_persistence/persistence/services/guard_port.py:GuardContext",
    # holds the rdflib triples of every add and replace of a transaction, what a deferred check reads
    # at the commit (#1034)
    "rdf_persistence/persistence/services/guard_port.py:CommitView",
    "rdf_persistence/persistence/services/session_scope.py:SessionScope",
    "rdf_persistence/persistence/services/session_scope.py:CommitRules",
    # holds the state one transaction collects and the bookkeeping over it: behaviour, not data (D-5)
    "rdf_persistence/persistence/services/commit_state.py:Ledger",
    # holds a Logger and the session's behaviour objects (reads, loaded graphs), and builds a
    # transaction's ledger, cascade and commit request from them (#914)
    "rdf_persistence/persistence/services/session_parts.py:SessionParts",
    # holds behaviour objects, a RemovalRefusal and the session's invariants derived from a schema
    # (safe-defaults-and-green-nightly D-2)
    "rdf_persistence/persistence/services/session_scope.py:SessionInvariants",
    # holds callables and ports, the options every session of a tenancy shares (split-the-themes D-9)
    "rdf_persistence/tenancy/services/tenant_sessions.py:TenantSessionOptions",
    # names the three kinds of rule a registry holds, the words its messages print (split-the-themes D-7)
    "rdf_persistence/collaboration/services/rule_registry.py:RuleKind",
    # holds the parts a Tenancy's constructor wires, which Tenancy assigns to its attributes
    # (split-the-themes D-9, DD-4)
    "rdf_persistence/tenancy/services/tenancy_wiring.py:TenancyParts",
    # holds rdflib Graphs, one page of a catalogue read (catalogue-port D-3)
    "rdf_persistence/persistence/services/catalogue.py:CataloguePage",
    # holds a Session and a GuardContext, what one collection check of the write guard reads
    # (review-floors PD-5, D-11)
    "rdf_persistence/reference_collections/services/collection_check.py:CollectionCheck",
    # holds an open spooled file, what a streamed upload's parse leaves for the caller to read and
    # close: a file object is no LinkML type (file-routes-per-class D-10)
    "rdf_persistence/api/services/multipart_stream.py:UploadParts",
    # holds an rdflib Graph, the read state the mapper carries down a walk
    # (delivery-tooling-fixes DEC-6, D-10)
    "rdf_persistence/persistence/services/graph_reader.py:_Walk",
    # stdlib only, so a consumer runs them without the toolkit's dependencies
    # (test_test_control_imports.py; test-queue-core-slots D-6): no generated model can be imported
    "rdf_persistence_test_control/queue_rule.py:Demand",
    "rdf_persistence_test_control/queue_slots.py:_Admission",
    "rdf_persistence_test_control/queue_slots.py:_Plan",
    "rdf_persistence_test_control/run_queue.py:_Settings",
    "rdf_persistence/testkit/reaper.py:Stack",
    # holds a ClassDefinition and rdflib triples, one planned write of write_all
    # (generic-api-collection-routes PD-12)
    "rdf_persistence/api/services/write_planning.py:Planned",
    # holds a ClassDefinition, a stored rdflib graph and the caller's access, what a shared write
    # leaves for a query surface to answer (graphql-read-write D-32, D-37)
    "rdf_persistence/api/entrypoints/surface_writes.py:Written",
    # holds a graphql-core GraphQLSchema and DocumentNode, one parsed operation (graphql-read-write D-63)
    "rdf_persistence/api/entrypoints/graphql_calls.py:Operation",
    # holds two sets of names, the keyword arguments of ``install_service`` once checked, passed on
    # inside the entrypoints: neither stored nor served (graphql-rest-coverage D-1)
    "rdf_persistence/api/entrypoints/route_checks.py:Declined",
    # holds a SchemaView, the generated context and shapes and the tables derived from the schema,
    # what every part of Documents reads (split-the-api-kit D-1, D-6)
    "rdf_persistence/api/services/document_scope.py:DocumentScope",
    # holds the objects the kit's constructor wires, which ServiceKit assigns to its attributes
    # (split-the-api-kit D-2, D-6)
    "rdf_persistence/api/entrypoints/kit_parts.py:KitParts",
    # holds a SchemaDefinition per member, the schema its generator imports from (class-hierarchy-parts D-2)
    "rdf_persistence_generation/pydantic_members.py:Members",
    # holds the Members above and the render's folder, what every module's generator shares
    # (class-hierarchy-parts D-2)
    "rdf_persistence_generation/extensions/pydantic_split/render.py:_Run",
    # holds the argument and result classes of one MCP tool (mcp-surface D-6, DD-3)
    "rdf_persistence/api/entrypoints/mcp_catalogue.py:ToolRow",
    # the gate vocabulary of a route: the words of its Needs: sentence and the check that builds
    # its gate, HTTP-doc behaviour and not domain data (docs-generated-reference D-5)
    "rdf_persistence/api/entrypoints/need.py:Scope",
    "rdf_persistence/api/entrypoints/need.py:Need",
)


# Every turned-on theme is scanned: a stage that turns a theme on needs no edit here (D-13 C2, D-16 C2).
LIBRARY_LAYERS = (*SCANNED_LAYERS, "adapters", "testkit", *sorted(TURNED_ON))
THEME_LAYERS = [
    pytest.param(theme, layer, id=f"{theme}-{layer}")
    for theme in sorted(TURNED_ON)
    for layer in ("domain", "services", "adapters")
    if (REPO / "rdf_persistence" / theme / layer).is_dir()
]


@pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)
@pytest.mark.parametrize("theme", sorted(TURNED_ON))
def test_the_library_layers_name_every_turned_on_theme(theme):
    assert theme in LIBRARY_LAYERS


@pytest.mark.spec(
    "rp-generation",
    "LinkML is the single source of every model artefact",
    "a hand-written domain class",
)
@pytest.mark.parametrize(("theme", "layer"), THEME_LAYERS)
def test_a_hand_written_record_in_a_theme_layer_is_caught_by_the_library_layers(
    tmp_path, theme, layer
):
    """The toolkit's own guard call names every turned-on theme: a record planted there is flagged."""
    shutil.copytree(
        REPO / "rdf_persistence",
        tmp_path / "rdf_persistence",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (tmp_path / "rdf_persistence" / theme / layer / "handwritten.py").write_text(
        "from pydantic import BaseModel\n\n\nclass Handwritten(BaseModel):\n    x: int\n",
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match=f"{theme}/{layer}/handwritten.py:4"):
        assert_models_generated(
            tmp_path / "rdf_persistence", roots=[], layers=LIBRARY_LAYERS, allow=HAND_WRITTEN
        )


def test_this_repo_has_no_hand_written_model_or_generated_artefact_outside_generated():
    assert_models_generated(
        "rdf_persistence",
        roots=[REPO / "rdf_persistence", REPO / "tests"],
        # tests/client is a Node project (installed packages, test TypeScript), never a model:
        # typed-ts-client G-7
        exempt=[REPO / "tests" / "fixtures", REPO / "tests" / "client"],
        layers=LIBRARY_LAYERS,
        allow=HAND_WRITTEN,
    )
    assert_models_generated(
        REPO / GENERATOR,
        roots=[REPO / GENERATOR],
        # the React layer's templates are hand-written sources the generator copies, never
        # generated artefacts: react-layer D-2
        exempt=[REPO / GENERATOR / "templates" / "typescript" / "rp_react"],
        layers=("",),
        allow=HAND_WRITTEN,
    )
    assert_models_generated(CONTROL, roots=[CONTROL], layers=("",), allow=HAND_WRITTEN)


def test_every_hand_written_type_in_the_allow_list_still_exists_and_is_flagged_without_it():
    """An entry that names nothing is dead weight; drop it when the type is generated or gone."""
    flagged = ""
    for package, layers in (
        ("rdf_persistence", LIBRARY_LAYERS),
        (REPO / GENERATOR, ("",)),
        (CONTROL, ("",)),
    ):
        try:  # the library has no entry left since Conformance moved: nothing may be flagged there
            assert_models_generated(package, roots=[], layers=layers)
        except AssertionError as err:
            flagged += str(err)
    for entry in HAND_WRITTEN:
        path, name = entry.split(":")
        assert f"{path}:" in flagged, f"{entry} is allowed but the guard does not flag it"
        assert f"class {name} " in flagged, f"{entry} is allowed but the guard does not flag it"


def test_the_default_layers_leave_generation_and_testkit_alone_so_consumers_are_unaffected():
    assert SCANNED_LAYERS == ("domain", "services", "entrypoints"), "the consumer default changed"
    assert_models_generated("rdf_persistence", roots=[])
