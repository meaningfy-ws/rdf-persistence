"""The import contracts that guard the themes (thematic-structure PD-6, D-16, D-17).

The themes keep their order and a domain reaches no technical model. These tests read ``.importlinter``
and name the contract that does it; the themes come from
``TURNED_ON`` of ``layout_table``, so a stage that turns a theme on is checked without an edit here.

Each probe plants one import in a scratch package whose theme folders are the turned-on themes, runs the
repository's own contract on it (copied from ``.importlinter``, re-rooted), and expects it to be named
BROKEN (TC-60, TC-61 included); a control run on the unplanted layout is KEPT, so a broken run is the
plant's doing.
"""

import configparser
import fnmatch
from pathlib import Path

import pytest

from tests.import_contracts import CONTRACT_ADAPTERS, lint_contracts, run_contracts
from tests.unit.layout_table import TURNED_ON

pytestmark = pytest.mark.spec("rp-package-boundaries", "Layers import downward only")

ROOT = Path(__file__).resolve().parents[3]
THEMES = tuple(sorted(TURNED_ON))
THEME_LAYERS = ("domain", "services", "adapters", "entrypoints")
DOMAIN_CONTRACT = "domain-of-a-theme-imports-no-upper-layer"
EVENT_BUS_LIBRARIES = "event-bus-libraries-in-one-module"
FASTSTREAM = "faststream"
API_NO_BUS = "api-services-never-import-the-bus"


def _contracts(text: str | None = None) -> dict[str, dict[str, list[str]]]:
    """The contracts of ``.importlinter``, or of ``text`` when given."""
    parser = configparser.ConfigParser(inline_comment_prefixes=None, interpolation=None)
    parser.read_string(text if text is not None else (ROOT / ".importlinter").read_text("utf-8"))
    return {
        section.removeprefix("importlinter:contract:"): {
            key: [
                line.strip()
                for line in value.splitlines()
                if line.strip() and not line.strip().startswith(";")
            ]
            for key, value in parser.items(section)
        }
        for section in parser.sections()
        if section.startswith("importlinter:contract:")
    }


def _covers(source: str, module: str) -> bool:
    """Whether a contract source expression covers ``module`` (a package covers its descendants)."""
    parts = source.split(".")
    head = ".".join(module.split(".")[: len(parts)])
    return fnmatch.fnmatchcase(head, source)


@pytest.mark.spec(
    "rp-package-boundaries",
    "Layers import downward only",
    "a domain module imports a technical model",
)
@pytest.mark.parametrize("theme", THEMES)
def test_the_domain_contract_covers_the_domain_of_each_turned_on_theme(theme):
    contract = _contracts()[DOMAIN_CONTRACT]

    assert any(
        _covers(source, f"rdf_persistence.{theme}.domain") for source in contract["source_modules"]
    ), f"{DOMAIN_CONTRACT} does not cover the domain of {theme}"


# --- the scratch layout the probes run on ---

SCRATCH_PACKAGES = (
    "",
    *(theme for theme in THEMES),
    *(f"{theme}/{layer}" for theme in THEMES for layer in THEME_LAYERS),
    "iris/services/generated",
    "access/adapters/generated",
)
# Modules the event bus contract needs on the scratch layout: the one module that may import faststream
# (the contract's ``ignore_imports`` names it), and the bus, workflow and relay modules the plants aim at.
SCRATCH_MODULES = {
    "messaging/services/messagebus.py": "",
    "workflow/services/workflows.py": "",
    "events/services/relay.py": "",
    "events/adapters/redis_events.py": f"import {FASTSTREAM}\n",
}


def _importing(*modules: str) -> str:
    return "".join(f"import rdf_persistence.{module}\n" for module in modules)


def _lint(
    tmp_path: Path, planted: dict[str, str], contracts: tuple[str, ...]
) -> tuple[int, list[str]]:
    """Run import-linter on a scratch package with only the named contracts of ``.importlinter``."""
    files = {f"{package}/__init__.py".removeprefix("/"): "" for package in SCRATCH_PACKAGES}
    files |= SCRATCH_MODULES
    overrides = {
        # the scratch layout has no generator package
        # and the one module that may import faststream is the contract's own ignore
        EVENT_BUS_LIBRARIES: {
            "source_modules": "\nrdf_persistence",
            "ignore_imports": f"\nrdf_persistence.events.adapters.redis_events -> {FASTSTREAM}",
        }
    }
    return run_contracts(tmp_path, {**files, **planted}, contracts, overrides)


# --- the themes keep their order and their domain stays pure (D-16 C1, W2, S1) ---


def _breaks(tmp_path: Path, contract: str, planted: dict[str, str]) -> bool:
    code, broken = _lint(tmp_path, planted, (contract,))
    return code != 0 and contract in broken


@pytest.mark.spec("rp-package-boundaries", "Themes import in one order")
@pytest.mark.parametrize(
    ("contract", "where", "imports"),
    [
        pytest.param(
            "themes-ordered", "provenance/services/x.py", "files.services", id="provenance-to-files"
        ),  # E-9, DEC-3: provenance ranks below files, as rp_files imports rp_provenance
        pytest.param(
            "themes-ordered",
            "provenance/domain/x.py",
            "files.domain",
            id="provenance-domain-to-files",
        ),
        pytest.param(
            "themes-ordered", "schema/services/x.py", "files.services", id="schema-to-files"
        ),
        pytest.param(
            "themes-ordered", "schema/services/x.py", "access.services", id="schema-to-access"
        ),
        pytest.param(
            "themes-ordered", "iris/services/x.py", "schema.services", id="iris-to-schema"
        ),
        pytest.param(
            "domain-of-a-theme-imports-no-upper-layer",
            "iris/domain/x.py",
            "iris.services.generated",
            id="iris-domain-to-iris-generated",
        ),
        pytest.param(
            "themes-ordered",
            "persistence/services/x.py",
            "migrations.services",
            id="persistence-to-migrations",
        ),
        pytest.param(
            "themes-ordered",
            "persistence/services/x.py",
            "access.services",
            id="persistence-to-access",
        ),  # TC-45
    ],
)
def test_a_planted_import_between_the_new_themes_breaks_its_contract(
    tmp_path, contract, where, imports
):  # TC-35
    assert _breaks(tmp_path, contract, {where: _importing(imports)})


@pytest.mark.spec("rp-package-boundaries", "Themes import in one order", "files above provenance")
def test_files_importing_provenance_keeps_the_theme_order(tmp_path):
    """E-8, DEC-3: ``files.domain`` imports ``provenance.domain`` (``rp_files`` imports ``rp_provenance``)."""
    planted = {"files/domain/x.py": _importing("provenance.domain")}

    assert _lint(tmp_path, planted, ("themes-ordered",)) == (0, [])


@pytest.mark.spec("rp-package-boundaries", "Themes import in one order", "files above provenance")
def test_provenance_importing_files_names_both_themes_in_the_failure(tmp_path):
    """E-9: the failure of ``themes-ordered`` names the importing and the imported module."""
    planted = {"provenance/domain/x.py": _importing("files.domain")}

    files = {f"{package}/__init__.py".removeprefix("/"): "" for package in SCRATCH_PACKAGES}
    linted = lint_contracts(tmp_path, {**files, **SCRATCH_MODULES, **planted}, ("themes-ordered",))

    assert linted.code != 0, "the contract is broken"
    assert linted.broken == ["themes-ordered"], linted.broken
    assert "rdf_persistence.provenance.domain.x" in linted.report, "the importer is named"
    assert "rdf_persistence.files.domain" in linted.report, "the imported module is named"


LIBRARY = "rdf_persistence"
REMOVED_SHIMS = ("rdf_persistence.domain", "rdf_persistence.adapters")


def test_no_contract_names_a_removed_shim_module():
    """8.1: the two shims are gone, so no contract lists them as a source, a layer or a forbidden module."""
    named = [
        f"{name}: {key} {line}"
        for name, contract in _contracts().items()
        for key, lines in contract.items()
        for line in lines
        if _names_a_removed_shim(line)
    ]

    assert named == []


def _names_a_removed_shim(line: str) -> bool:
    """Whether a contract line starts with a removed shim package or one of its submodules."""
    token = line.split(" ")[0]
    return any(token == shim or token.startswith(f"{shim}.") for shim in REMOVED_SHIMS)


@pytest.mark.spec("rp-package-boundaries", confidence="medium")
@pytest.mark.parametrize(
    ("line", "named"),
    [
        ("rdf_persistence.domain", True),
        (f"{LIBRARY}.domain.base", True),
        (f"{LIBRARY}.adapters.fuseki -> httpx", True),
        ("rdf_persistence.adapters", True),
        ("rdf_persistence.*.domain", False),
        ("rdf_persistence.domains", False),
        ("rdf_persistence.persistence.adapters.fuseki", False),
    ],
)
def test_the_removed_shim_check_matches_the_package_and_its_submodules_only(line, named):
    assert _names_a_removed_shim(line) is named


@pytest.mark.spec("rp-package-boundaries", "Layers import downward only", confidence="medium")
def test_domain_pure_and_the_runtime_contract_cover_every_theme_domain():
    contracts = _contracts()

    assert "rdf_persistence.*.domain" in contracts["domain-pure"]["source_modules"]
    assert "rdf_persistence.*.domain" in contracts["runtime-without-extras"]["source_modules"]


@pytest.mark.spec(
    "rp-package-boundaries",
    "Layers import downward only",
    "a domain module imports a service of another theme",
)
def test_a_domain_module_importing_a_service_of_another_theme_breaks_layers_across_themes(
    tmp_path,
):
    planted = {"iris/domain/x.py": _importing("core.services")}

    assert _breaks(tmp_path, DOMAIN_CONTRACT, planted)


ROUTE_MODULES = "toolkit-route-modules"


@pytest.mark.spec(
    "rp-package-boundaries",
    "Each collaboration feature has a theme of its own",
    "a route module reaches a feature's services",
)
def test_a_route_module_importing_the_prefixes_services_breaks_its_contract(tmp_path):
    """themes-follow-features INV-3: the route modules stay off the services of the new theme."""
    routes = {
        f"{module.removeprefix(f'{LIBRARY}.').replace('.', '/')}.py": ""
        for module in _contracts()[ROUTE_MODULES]["source_modules"]
    }
    planted = {"api/entrypoints/thread_routes.py": _importing("prefixes.services")}

    assert _breaks(tmp_path, ROUTE_MODULES, {**routes, **planted})


@pytest.mark.spec(
    "rp-package-boundaries",
    "Each collaboration feature has a theme of its own",
    "a route module reaches a feature's services",
)
def test_a_route_module_importing_the_discussion_services_breaks_its_contract(tmp_path):
    """themes-follow-features INV-3: the route modules stay off the services of the new theme."""
    routes = {
        f"{module.removeprefix(f'{LIBRARY}.').replace('.', '/')}.py": ""
        for module in _contracts()[ROUTE_MODULES]["source_modules"]
    }
    planted = {"api/entrypoints/thread_routes.py": _importing("discussion.services")}

    assert _breaks(tmp_path, ROUTE_MODULES, {**routes, **planted})


@pytest.mark.spec(
    "rp-package-boundaries",
    "Each collaboration feature has a theme of its own",
    "a route module reaches a feature's services",
)
def test_a_route_module_importing_the_workflow_services_breaks_its_contract(tmp_path):
    """themes-follow-features INV-3: the route modules stay off the services of the new theme."""
    routes = {
        f"{module.removeprefix(f'{LIBRARY}.').replace('.', '/')}.py": ""
        for module in _contracts()[ROUTE_MODULES]["source_modules"]
    }
    planted = {"api/entrypoints/thread_routes.py": _importing("workflow.services")}

    assert _breaks(tmp_path, ROUTE_MODULES, {**routes, **planted})


@pytest.mark.spec(
    "rp-package-boundaries",
    "Each collaboration feature has a theme of its own",
    "a route module reaches a feature's services",
)
def test_a_route_module_importing_the_reference_collections_services_breaks_its_contract(tmp_path):
    """themes-follow-features INV-3: the route modules stay off the services of the new theme."""
    routes = {
        f"{module.removeprefix(f'{LIBRARY}.').replace('.', '/')}.py": ""
        for module in _contracts()[ROUTE_MODULES]["source_modules"]
    }
    planted = {"api/entrypoints/thread_routes.py": _importing("reference_collections.services")}

    assert _breaks(tmp_path, ROUTE_MODULES, {**routes, **planted})


@pytest.mark.spec(
    "rp-package-boundaries",
    "Themes import in one order",
    "one feature imports another beside it",
)
def test_prefixes_importing_workflow_names_both_modules_in_the_failure(tmp_path):
    """themes-follow-features: the features of one rank import neither the other."""
    planted = {"prefixes/services/x.py": _importing("workflow.services")}

    files = {f"{package}/__init__.py".removeprefix("/"): "" for package in SCRATCH_PACKAGES}
    linted = lint_contracts(tmp_path, {**files, **SCRATCH_MODULES, **planted}, ("themes-ordered",))

    assert linted.broken == ["themes-ordered"], linted.broken
    assert "rdf_persistence.prefixes.services.x" in linted.report, "the importer is named"
    assert "rdf_persistence.workflow.services" in linted.report, "the imported module is named"


SERVICES_NO_ENTRYPOINTS = "services-of-themes-import-no-entrypoints"


@pytest.mark.spec(
    "rp-package-boundaries", "Layers import downward only", "an adapter imports a service"
)
@pytest.mark.spec(
    "rp-package-boundaries", "Layers import downward only", "an adapter imports an entrypoint"
)
@pytest.mark.spec(
    "rp-package-boundaries", "Layers import downward only", "a service imports an adapter"
)
@pytest.mark.spec(
    "rp-package-boundaries", "Layers import downward only", "a service imports a wire model"
)
@pytest.mark.spec(
    "rp-package-boundaries",
    "Layers import downward only",
    "a technical model used by a service and an adapter",
    confidence="medium",
)
@pytest.mark.parametrize(
    ("planted", "broken"),
    [
        pytest.param(  # L2, D-8: an adapter reaches no service of any theme
            {"access/adapters/x.py": _importing("persistence.services")},
            [CONTRACT_ADAPTERS],
            id="adapter-to-service",
        ),
        pytest.param(  # L2
            {"access/adapters/x.py": _importing("api.entrypoints")},
            [CONTRACT_ADAPTERS],
            id="adapter-to-entrypoint",
        ),
        pytest.param(  # L3: a service may use the adapters layer
            {"persistence/services/x.py": _importing("access.adapters")},
            [],
            id="service-to-adapter",
        ),
        pytest.param(  # L3, TC-51: and a wire model of it
            {"tenancy/services/x.py": _importing("access.adapters.generated")},
            [],
            id="service-to-wire-model",
        ),
        pytest.param(  # the one thing a service may not reach
            {"persistence/services/x.py": _importing("api.entrypoints")},
            [SERVICES_NO_ENTRYPOINTS],
            id="service-to-entrypoint",
        ),
    ],
)
def test_a_planted_import_against_the_layer_direction_breaks_exactly_its_contract(
    tmp_path, planted, broken
):
    code, found = _lint(tmp_path, planted, (CONTRACT_ADAPTERS, SERVICES_NO_ENTRYPOINTS))

    assert found == broken, f"the contracts broken are {found}"
    assert (code == 0) == (not broken), "the exit code follows the verdict"


# --- the theme contracts name every turned-on theme (thematic-structure D-17 W2), on a modified config text ---

LAYERED = "themes-layered"
ORDERED = "themes-ordered"


def _config_text() -> str:
    return (ROOT / ".importlinter").read_text(encoding="utf-8")


def _themes_missing_from_the_theme_contracts(text: str) -> list[str]:
    """The ``contract: theme`` pairs where a turned-on theme is absent from the containers or the layers."""
    contracts = _contracts(text)
    containers = set(contracts[LAYERED].get("containers", []))
    ordered = {
        module.strip()
        for line in contracts[ORDERED].get("layers", [])
        for module in line.split("|")
    }
    return [
        f"{name}: {theme}"
        for theme in THEMES
        for name, present in ((LAYERED, containers), (ORDERED, ordered))
        if f"rdf_persistence.{theme}" not in present
    ]


def _without_line(text: str, section: str, line: str) -> str:
    """``text`` with the one ``line`` of the contract ``section`` removed."""
    start = text.index(f"[importlinter:contract:{section}]")
    end = text.find("\n[importlinter:contract:", start + 1)
    block = text[start : end if end != -1 else len(text)]
    assert block.count(line) == 1, f"{line!r} is not once in {section}"
    return text[:start] + block.replace(line, "", 1) + (text[end:] if end != -1 else "")


@pytest.mark.spec("rp-package-boundaries", "Layers import downward only", confidence="medium")
def test_the_theme_contracts_name_every_turned_on_theme():
    assert _themes_missing_from_the_theme_contracts(_config_text()) == []


@pytest.mark.spec("rp-package-boundaries", "Layers import downward only", confidence="medium")
@pytest.mark.parametrize("theme", THEMES)
def test_a_turned_on_theme_missing_from_the_containers_is_found(theme):
    text = _without_line(_config_text(), LAYERED, f"    rdf_persistence.{theme}\n")

    assert _themes_missing_from_the_theme_contracts(text) == [f"{LAYERED}: {theme}"]


@pytest.mark.spec("rp-package-boundaries", "Themes import in one order", confidence="medium")
@pytest.mark.parametrize("theme", THEMES)
def test_a_turned_on_theme_missing_from_the_ordered_layers_is_found(theme):
    text = _config_text()
    module = f"rdf_persistence.{theme}"
    start = text.index(f"[importlinter:contract:{ORDERED}]")
    block = text[start:]
    line = next(
        entry
        for entry in block.splitlines()
        if entry.startswith("    ") and module in (m.strip() for m in entry.split("|"))
    )
    kept = " | ".join(m.strip() for m in line.split("|") if m.strip() != module)
    text = text[:start] + block.replace(line + "\n", f"    {kept}\n" if kept else "", 1)

    assert _themes_missing_from_the_theme_contracts(text) == [f"{ORDERED}: {theme}"]


# --- the bus sits above collaboration; only the Redis adapter imports the event bus libraries (TC-60, TC-61) ---

STAGE_CONTRACTS = (ORDERED, EVENT_BUS_LIBRARIES)


@pytest.mark.spec("rp-package-boundaries", "Themes import in one order", confidence="medium")
def test_the_scratch_layout_itself_keeps_both_contracts(tmp_path):
    """The control: the Redis adapter at its theme path imports faststream, which ``ignore_imports`` allows."""
    code, broken = _lint(tmp_path, {}, STAGE_CONTRACTS)

    assert (code, broken) == (0, []), broken


@pytest.mark.spec(
    "rp-package-boundaries", "Themes import in one order", "a theme imports one above it"
)
def test_workflow_importing_the_message_bus_breaks_the_theme_order(tmp_path):
    """TC-60: the bus is in ``messaging``, above ``workflow``, which it runs."""
    planted = {"workflow/services/workflows.py": _importing("messaging.services.messagebus")}

    assert _breaks(tmp_path, ORDERED, planted)


@pytest.mark.spec("rp-package-boundaries", "Themes import in one order", "two themes of one rank")
def test_events_importing_collaboration_breaks_the_theme_order(tmp_path):
    """Same rank: ``events`` and ``collaboration`` are beside each other, so neither imports the other."""
    planted = {"events/services/relay.py": _importing("collaboration.services.write_guards")}

    assert _breaks(tmp_path, ORDERED, planted)


@pytest.mark.spec("rp-package-boundaries")
@pytest.mark.parametrize("module", ("aggregates", "components", "a_module_added_later"))
def test_an_api_services_module_importing_the_message_bus_breaks_its_contract(tmp_path, module):
    """The ``api`` services, any module of the package, stay off the bus, which the theme order cannot say."""
    planted = {f"api/services/{module}.py": _importing("messaging.services.messagebus")}

    assert _breaks(tmp_path, API_NO_BUS, planted)


@pytest.mark.spec("rp-package-boundaries")
def test_the_bus_contract_names_the_whole_api_services_package():
    assert _contracts()[API_NO_BUS]["source_modules"] == ["rdf_persistence.api.services"]


@pytest.mark.spec("rp-package-boundaries", confidence="medium")
def test_a_services_module_of_events_importing_faststream_breaks_the_one_module_rule(tmp_path):
    """TC-61: only the Redis adapter may import the event bus libraries."""
    planted = {"events/services/relay.py": f"import {FASTSTREAM}\n"}

    assert _breaks(tmp_path, EVENT_BUS_LIBRARIES, planted)


# --- module-size-and-layers: the layer order (D-8, D-9) and no waiting list (DEC-1) ---

LAYERED_ORDER = ["(entrypoints)", "(services)", "(adapters)", "(domain)"]


def _layered_problems(text: str) -> list[str]:
    """What differs in ``themes-layered`` from the order of D-8."""
    layered = _contracts(text)[LAYERED]
    problems = []
    if layered.get("layers") != LAYERED_ORDER:
        problems.append(f"layers are {layered.get('layers')}, not {LAYERED_ORDER}")
    if layered.get("exhaustive") != ["true"]:
        problems.append("the contract is not exhaustive")
    return problems


@pytest.mark.parametrize(
    ("old", "new", "named"),
    [
        pytest.param("", "", None, id="the real list"),
        pytest.param(
            "    (services)\n    (adapters)\n",
            "    (adapters)\n    (services)\n",
            "layers are",
            id="swapped",
        ),
    ],
)
def test_the_themes_layered_list_is_pinned(old, new, named):  # L1
    text = _config_text()
    if old:
        assert old in text, f"{old!r} is not in .importlinter"
        text = text.replace(old, new, 1)

    problems = _layered_problems(text)

    assert len(problems) == (named is not None), problems
    assert all(named in problem for problem in problems), problems


# --- split-the-session: the parts of the session import downwards only (D-7) ---

SESSION_PARTS = "session-parts"
SERVICES = "rdf_persistence.persistence.services"
SESSION_PARTS_ORDER = [
    f"{SERVICES}.session",
    f"{SERVICES}.transaction",
    f"{SERVICES}.session_parts",
    f"{SERVICES}.commit_request",
    f"{SERVICES}.commit_refusals",
    f"{SERVICES}.commit_state",
    f"{SERVICES}.ledger_guards",
    f"{SERVICES}.loaded_graphs",
    f"{SERVICES}.aggregate_reads | {SERVICES}.outbox",
    f"{SERVICES}.find_filters",
    f"{SERVICES}.write_request",
    f"{SERVICES}.stored_triples",
    f"{SERVICES}.session_scope",
    f"{SERVICES}.guard_port",
]


def _session_parts_problems(text: str) -> list[str]:
    """What differs in ``session-parts`` from the order of D-7."""
    contract = _contracts(text).get(SESSION_PARTS)
    if contract is None:
        return [f"no contract {SESSION_PARTS}"]
    if contract.get("layers") != SESSION_PARTS_ORDER:
        return [f"layers are {contract.get('layers')}, not {SESSION_PARTS_ORDER}"]
    return []


@pytest.mark.spec(
    "rp-package-boundaries", "A session's concerns live in their own modules behind one face"
)
@pytest.mark.parametrize(
    ("old", "new", "named"),
    [
        pytest.param("", "", None, id="the real list"),
        pytest.param(
            f"layers =\n    {SESSION_PARTS_ORDER[0]}\n    {SESSION_PARTS_ORDER[1]}\n",
            f"layers =\n    {SESSION_PARTS_ORDER[1]}\n    {SESSION_PARTS_ORDER[0]}\n",
            "layers are",
            id="swapped",
        ),
    ],
)
def test_the_session_parts_list_is_pinned(old, new, named):  # L1
    text = _config_text()
    if old:
        assert old in text, f"{old!r} is not in .importlinter"
        text = text.replace(old, new, 1)

    problems = _session_parts_problems(text)

    assert len(problems) == (named is not None), problems
    assert all(named in problem for problem in problems), problems


# --- split-the-themes stage 1: the parts of the testkit fakes import downwards only (D-2) ---

TESTKIT_FAKES_PARTS = "testkit-fakes-parts"
TESTKIT = "rdf_persistence.testkit"
TESTKIT_FAKES_ORDER = [
    f"{TESTKIT}.fakes",
    f"{TESTKIT}.fake_store | {TESTKIT}.fake_ports | {TESTKIT}.fake_reader"
    f" | {TESTKIT}.fake_event_bus",
    f"{TESTKIT}.fake_instruments",
]


def _testkit_fakes_problems(text: str) -> list[str]:
    """What differs in ``testkit-fakes-parts`` from the order of D-2."""
    contract = _contracts(text).get(TESTKIT_FAKES_PARTS)
    if contract is None:
        return [f"no contract {TESTKIT_FAKES_PARTS}"]
    if contract.get("layers") != TESTKIT_FAKES_ORDER:
        return [f"layers are {contract.get('layers')}, not {TESTKIT_FAKES_ORDER}"]
    return []


@pytest.mark.spec(
    "rp-package-boundaries", "A theme module's concerns live in parts behind its face"
)
@pytest.mark.parametrize(
    ("old", "new", "named"),
    [
        pytest.param("", "", None, id="the real list"),
        pytest.param(
            f"layers =\n    {TESTKIT_FAKES_ORDER[0]}\n    {TESTKIT_FAKES_ORDER[1]}\n",
            f"layers =\n    {TESTKIT_FAKES_ORDER[1]}\n    {TESTKIT_FAKES_ORDER[0]}\n",
            "layers are",
            id="swapped",
        ),
    ],
)
def test_the_testkit_fakes_parts_list_is_pinned(old, new, named):  # L1
    text = _config_text()
    if old:
        assert old in text, f"{old!r} is not in .importlinter"
        text = text.replace(old, new, 1)

    problems = _testkit_fakes_problems(text)

    assert len(problems) == (named is not None), problems
    assert all(named in problem for problem in problems), problems


# --- split-the-themes stage 1: the parts of the test control's three tools import downwards only (D-2) ---

TEST_CONTROL_PARTS = "test-control-parts"
TEST_CONTROL = "rdf_persistence_test_control"
TEST_CONTROL_ORDER = [
    f"{TEST_CONTROL}.run_queue | {TEST_CONTROL}.selection_data | {TEST_CONTROL}.changed_tests",
    f"{TEST_CONTROL}.queue_slots | {TEST_CONTROL}.seed_cache | {TEST_CONTROL}.changed_selection"
    f" | {TEST_CONTROL}.changed_git",
    f"{TEST_CONTROL}.queue_rule | {TEST_CONTROL}.selection_files",
]


def _test_control_problems(text: str) -> list[str]:
    """What differs in ``test-control-parts`` from the orders of D-2."""
    contract = _contracts(text).get(TEST_CONTROL_PARTS)
    if contract is None:
        return [f"no contract {TEST_CONTROL_PARTS}"]
    if contract.get("layers") != TEST_CONTROL_ORDER:
        return [f"layers are {contract.get('layers')}, not {TEST_CONTROL_ORDER}"]
    return []


@pytest.mark.spec(
    "rp-package-boundaries", "A theme module's concerns live in parts behind its face"
)
@pytest.mark.parametrize(
    ("old", "new", "named"),
    [
        pytest.param("", "", None, id="the real list"),
        pytest.param(
            f"layers =\n    {TEST_CONTROL_ORDER[0]}\n    {TEST_CONTROL_ORDER[1]}\n",
            f"layers =\n    {TEST_CONTROL_ORDER[1]}\n    {TEST_CONTROL_ORDER[0]}\n",
            "layers are",
            id="swapped",
        ),
    ],
)
def test_the_test_control_parts_list_is_pinned(old, new, named):  # L1
    text = _config_text()
    if old:
        assert old in text, f"{old!r} is not in .importlinter"
        text = text.replace(old, new, 1)

    problems = _test_control_problems(text)

    assert len(problems) == (named is not None), problems
    assert all(named in problem for problem in problems), problems


# --- split-the-themes stage 2: the parts of the tenancy import downwards only (D-3) ---

TENANCY_PARTS = "tenancy-parts"
TENANCY = "rdf_persistence.tenancy.services"
TENANCY_ORDER = [
    f"{TENANCY}.tenancy",
    f"{TENANCY}.tenancy_wiring",
    f"{TENANCY}.tenant_lifecycle | {TENANCY}.tenant_restore",
    f"{TENANCY}.tenant_resources",
    f"{TENANCY}.tenant_roots",
    f"{TENANCY}.access_records | {TENANCY}.application_database",
    f"{TENANCY}.tenant_routing | {TENANCY}.tenant_sessions",
]


def _tenancy_parts_problems(text: str) -> list[str]:
    """What differs in ``tenancy-parts`` from the order of D-3."""
    contract = _contracts(text).get(TENANCY_PARTS)
    if contract is None:
        return [f"no contract {TENANCY_PARTS}"]
    if contract.get("layers") != TENANCY_ORDER:
        return [f"layers are {contract.get('layers')}, not {TENANCY_ORDER}"]
    return []


@pytest.mark.spec(
    "rp-package-boundaries", "A theme module's concerns live in parts behind its face"
)
@pytest.mark.parametrize(
    ("old", "new", "named"),
    [
        pytest.param("", "", None, id="the real list"),
        pytest.param(
            f"layers =\n    {TENANCY_ORDER[0]}\n    {TENANCY_ORDER[1]}\n",
            f"layers =\n    {TENANCY_ORDER[1]}\n    {TENANCY_ORDER[0]}\n",
            "layers are",
            id="swapped",
        ),
    ],
)
def test_the_tenancy_parts_list_is_pinned(old, new, named):  # L1
    text = _config_text()
    if old:
        assert old in text, f"{old!r} is not in .importlinter"
        text = text.replace(old, new, 1)

    problems = _tenancy_parts_problems(text)

    assert len(problems) == (named is not None), problems
    assert all(named in problem for problem in problems), problems


WAITING_PAIR = "    rdf_persistence.core.adapters.x -> rdf_persistence.core.services.x\n"


@pytest.mark.parametrize("contract", [LAYERED, CONTRACT_ADAPTERS])
@pytest.mark.parametrize("planted", [False, True], ids=["the real config", "a pair added"])
def test_no_layer_contract_keeps_a_waiting_list(contract, planted):  # L6
    """Stage 3 removed every adapter-to-service import, so neither contract ignores one (DEC-1)."""
    text = _config_text()
    if planted:
        header = f"[importlinter:contract:{contract}]\n"
        text = text.replace(header, f"{header}ignore_imports =\n{WAITING_PAIR}", 1)

    ignored = "ignore_imports" in _contracts(text)[contract]

    assert ignored == planted, f"{contract} ignore_imports present: {ignored}"


TENANCY_SERVICES = "rdf_persistence.tenancy.services"
MIGRATIONS_SERVICES = "rdf_persistence.migrations.services"
IRIS_SERVICES = "rdf_persistence.iris.services"
SCHEMA_SERVICES = "rdf_persistence.schema.services"
COLLABORATION_SERVICES = "rdf_persistence.collaboration.services"
DISCUSSION_SERVICES = "rdf_persistence.discussion.services"
WORKFLOW_SERVICES = "rdf_persistence.workflow.services"
COLLECTIONS_SERVICES = "rdf_persistence.reference_collections.services"
TENANCY_PARTS_ORDERS = {
    "reference-collection-parts": [
        f"{COLLECTIONS_SERVICES}.reference_collections | {COLLECTIONS_SERVICES}.collection_guard",
        f"{COLLECTIONS_SERVICES}.collection_cascade | {COLLECTIONS_SERVICES}.nesting_walk"
        f" | {COLLECTIONS_SERVICES}.member_sources",
        f"{COLLECTIONS_SERVICES}.collection_reads",
        f"{COLLECTIONS_SERVICES}.collection_shape",
        f"{COLLECTIONS_SERVICES}.collection_check | {COLLECTIONS_SERVICES}.collection_rules",
    ],
    "workflow-parts": [
        f"{WORKFLOW_SERVICES}.transitions | {WORKFLOW_SERVICES}.assignments",
        f"{WORKFLOW_SERVICES}.assignee_release",
        f"{WORKFLOW_SERVICES}.workflows",
        f"{WORKFLOW_SERVICES}.workflow_guard | {WORKFLOW_SERVICES}.workflow_checks",
        f"{WORKFLOW_SERVICES}.workflow_states",
    ],
    "discussion-parts": [
        f"{DISCUSSION_SERVICES}.discussion",
        f"{DISCUSSION_SERVICES}.seen_comments",
        f"{DISCUSSION_SERVICES}.comment_fields",
        f"{DISCUSSION_SERVICES}.comment_visibility | {DISCUSSION_SERVICES}.comment_checks",
    ],
    "tenant-dump-parts": [
        f"{TENANCY_SERVICES}.tenant_dump",
        f"{TENANCY_SERVICES}.tenant_archive | {TENANCY_SERVICES}.dump_checks",
    ],
    "runner-parts": [
        f"{TENANCY_SERVICES}.migration_runner",
        f"{TENANCY_SERVICES}.database_migration",
    ],
    "migrations-parts": [
        f"{MIGRATIONS_SERVICES}.migrations",
        f"{MIGRATIONS_SERVICES}.step_operations | {MIGRATIONS_SERVICES}.migration_stamps",
        f"{MIGRATIONS_SERVICES}.grant_operations",
    ],
    "iris-parts": [
        f"{IRIS_SERVICES}.iris",
        f"{IRIS_SERVICES}.iri_checks",
        f"{IRIS_SERVICES}.iri_minter | {IRIS_SERVICES}.iri_reader",
        f"{IRIS_SERVICES}.iri_templates",
        f"{IRIS_SERVICES}.iri_policy",
    ],
    "schema-structure-parts": [
        f"{SCHEMA_SERVICES}.schema_structure",
        f"{SCHEMA_SERVICES}.schema_families",
        f"{SCHEMA_SERVICES}.schema_roots",
        f"{SCHEMA_SERVICES}.schema_slots",
        f"{SCHEMA_SERVICES}.schema_annotations",
        f"{SCHEMA_SERVICES}.schema",
    ],
    "collaboration-rule-parts": [
        f"{COLLABORATION_SERVICES}.write_guards",
        f"{COLLABORATION_SERVICES}.write_transformers | {COLLABORATION_SERVICES}.rule_runs"
        f" | {COLLABORATION_SERVICES}.aggregate_validators",
        f"{COLLABORATION_SERVICES}.rule_registry",
        f"{COLLABORATION_SERVICES}.aggregate_reader",
        f"{COLLABORATION_SERVICES}.rule_types",
    ],
    "schema-views-and-terms": [f"{SCHEMA_SERVICES}.service_views", f"{SCHEMA_SERVICES}.schema"],
    "vocabulary-terms": [f"{SCHEMA_SERVICES}.template_terms", f"{SCHEMA_SERVICES}.vocabulary"],
}


@pytest.mark.spec(
    "rp-package-boundaries", "A theme module's concerns live in parts behind its face"
)
@pytest.mark.parametrize("contract", list(TENANCY_PARTS_ORDERS))
@pytest.mark.parametrize("reversed_", [False, True], ids=["the real list", "reversed"])
def test_the_tenancy_and_migrations_parts_lists_are_pinned(contract, reversed_):  # L1
    text = _config_text()
    expected = TENANCY_PARTS_ORDERS[contract]
    if reversed_:
        old = "".join(f"    {layer}\n" for layer in expected)
        assert old in text, f"{old!r} is not in .importlinter"
        text = text.replace(old, "".join(f"    {layer}\n" for layer in reversed(expected)), 1)

    layers = _contracts(text).get(contract, {}).get("layers")

    assert (layers == expected) == (not reversed_), f"{contract}: layers are {layers}"


ROUTE_CONTRACT = "toolkit-route-modules"


@pytest.mark.spec("rp-package-boundaries", "Layers import downward only")
@pytest.mark.parametrize(
    ("module", "barred"),
    [
        ("persistence.services.toolkit_writes", True),
        ("persistence.services.typed_decoding", True),
        ("persistence.domain", False),
    ],
    ids=["toolkit-writes", "typed-decoding", "a domain import is the control"],
)
def test_a_route_module_stays_off_the_moved_write_helpers(tmp_path, module, barred):
    """themes-follow-features INV-3: the move keeps the helpers under the route modules' contract."""
    routes = _contracts()[ROUTE_CONTRACT]["source_modules"]
    planted = {
        f"{route.removeprefix('rdf_persistence.').replace('.', '/')}.py": "" for route in routes
    }
    planted["persistence/services/toolkit_writes.py"] = ""
    planted["persistence/services/typed_decoding.py"] = ""
    planted["api/entrypoints/thread_routes.py"] = _importing(module)

    assert _breaks(tmp_path, ROUTE_CONTRACT, planted) is barred
