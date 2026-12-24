"""Importing the domain, or a consumer's generated module, loads no adapter, service or HTTP client (PD-8c)."""

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-package-boundaries", confidence="medium")

ROOT = Path(__file__).parents[3]
HEAVY = (
    "httpx",
    "anyio",
    "fastapi",
    "rdf_persistence.api",
    "rdf_persistence.persistence.adapters",
    # `access` and `reference_collections` hold generated domain packages now (domain-model-per-theme), which the
    # eager imports of `rdf_persistence` load; only their services and adapters are heavy.
    "rdf_persistence.access.services",
    "rdf_persistence.access.adapters",
    "rdf_persistence.tenancy",
    "rdf_persistence.events",
    "rdf_persistence.collaboration.services",
    "rdf_persistence.prefixes.services",
    "rdf_persistence.discussion.services",
    "rdf_persistence.workflow.services",
    "rdf_persistence.reference_collections.services",
    "rdf_persistence.messaging",
    "rdf_persistence.migrations.services.migrations",
    "rdf_persistence.migrations.services.migration_stamps",
    "rdf_persistence.migrations.services.grant_operations",
    "rdf_persistence.migrations.services.step_operations",
    "rdf_persistence.persistence.services.session",
    "rdf_persistence.persistence.services.session_open",
    "rdf_persistence.persistence.services.write_request",
    "rdf_persistence.persistence.services.stored_triples",
    "rdf_persistence.persistence.services.session_scope",
    "rdf_persistence.persistence.services.guard_port",
    "rdf_persistence.persistence.services.find_filters",
    "rdf_persistence.persistence.services.aggregate_reads",
    "rdf_persistence.persistence.services.outbox",
    "rdf_persistence.persistence.services.loaded_graphs",
    "rdf_persistence.persistence.services.commit_state",
    "rdf_persistence.persistence.services.commit_refusals",
    "rdf_persistence.persistence.services.commit_request",
    "rdf_persistence.persistence.services.transaction",
    "rdf_persistence.persistence.services.unit_of_work",
    "rdf_persistence.persistence.services.list_request",
    "rdf_persistence.persistence.services.listing_query",
)
PROBE = """
import sys
import {module}
loaded = sorted(
    name for name in sys.modules
    if any(name == heavy or name.startswith(heavy + ".") for heavy in {heavy!r})
)
print(",".join(loaded))
"""


@pytest.mark.parametrize(
    "module",
    [
        "rdf_persistence.core.domain",
        "rdf_persistence",
        "tests.fixtures.library.domain.generated.books",
    ],
)
def test_importing_the_domain_or_a_generated_module_loads_nothing_heavy(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-c", PROBE.format(module=module, heavy=HEAVY)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "", f"importing {module} also loaded: {result.stdout.strip()}"


@pytest.mark.spec("rp-package-boundaries", "The service kit has its own face", "the library alone")
def test_importing_the_service_face_loads_no_fastapi() -> None:
    probe = "import sys, rdf_persistence.api; print('fastapi' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "False"


def test_a_lazy_name_is_loaded_on_first_use_and_then_kept() -> None:
    probe = (
        "import sys, rdf_persistence;"
        "assert 'rdf_persistence.persistence.services.mapper' not in sys.modules;"
        "rdf_persistence.Mapper;"
        "assert 'rdf_persistence.persistence.services.mapper' in sys.modules;"
        "assert 'Mapper' in vars(rdf_persistence), 'kept after the first use'"
    )
    subprocess.run([sys.executable, "-c", probe], cwd=ROOT, check=True)


@pytest.mark.spec(
    "rp-service-api",
    "A consumer builds a workflow state IRI through the public API",
    "the top-level import",
)
def test_state_iri_is_exported_from_the_top_level() -> None:
    import rdf_persistence
    from rdf_persistence import state_iri
    from rdf_persistence.workflow.services import workflow_states

    assert "state_iri" in rdf_persistence.__all__, "state_iri is listed in __all__"
    assert state_iri is workflow_states.state_iri, "the top-level name is the states function"


@pytest.mark.parametrize(
    ("module", "heavy"),
    [
        ("rdf_persistence.workflow.services.workflows", True),
        ("rdf_persistence.discussion.services.discussion", True),
        ("rdf_persistence.prefixes.services.prefixes", True),
        ("rdf_persistence.workflow.domain.generated", False),  # control: loaded eagerly
    ],
)
def test_the_heavy_list_covers_the_services_moved_out_of_collaboration(
    module: str, heavy: bool
) -> None:
    """themes-follow-features INV-3: a moved module stays under the guard that covered it."""
    covered = any(module == name or module.startswith(f"{name}.") for name in HEAVY)

    assert covered is heavy, f"{module}: covered by HEAVY is {covered}"


def test_an_unknown_top_level_name_is_an_attribute_error() -> None:
    import rdf_persistence

    with pytest.raises(AttributeError, match="NoSuchName"):
        rdf_persistence.NoSuchName  # noqa: B018
