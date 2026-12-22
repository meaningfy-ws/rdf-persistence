"""``testkit.assert_public_imports``: a test file may use ``rdf_persistence`` and its ``testkit`` only (PD-20)."""

import subprocess
import sys
from pathlib import Path

import pytest

from rdf_persistence.testkit import assert_public_imports

pytestmark = pytest.mark.spec("rp-package-boundaries", "Consumers use the public API only")

ALLOWED = [
    "from rdf_persistence import FusekiStore",
    "from rdf_persistence.api import install_service",
    "import rdf_persistence.api",
    "import rdf_persistence",
    "from rdf_persistence.testkit import access_token",
    "from rdf_persistence.testkit import TokenRefusedError",
    "from rdf_persistence.testkit import wait_until, wait_until_async",
    "from rdf_persistence.testkit.containers.fixtures import fuseki_url",
    "from rdf_persistence.testkit.containers import fixtures",
    "import rdf_persistence.testkit",
    "from tests.toy import TOY_SCHEMA",
    "import httpx",
    "from rdf_persistencex import thing",
    "from rdf_persistence_generation.testkit import Conformance",
    "import rdf_persistence_generation.testkit",
    'pytest_plugins = ["rdf_persistence_generation.testkit.freshness"]',
    "import rdf_persistence_generation.testkit.freshness",
    "import rdf_persistence_test_control.run_queue",
    "from rdf_persistence_test_control.run_queue import workers",
    "from rdf_persistence_test_control import selection_data",
    "from rdf_persistence_test_control.selection_data import seed",
    "import rdf_persistence_test_control.changed_tests",
]
REFUSED = [
    "from rdf_persistence.access.services.access import AccessRules",
    "import rdf_persistence.persistence.adapters.fuseki",
    "from rdf_persistence.iris.services import iris",
    "from rdf_persistence.api.entrypoints.service import install_service",
    "from rdf_persistence.api import entrypoints",
    "from rdf_persistence.api.services import thing",
    "from rdf_persistence.testkit.exceptions import TokenRefusedError",
    "from rdf_persistence.testkit import exceptions",
    "import rdf_persistence.testkit.zitadel",
    "from rdf_persistence.testkit.fakes import FakeStore",
    "if True:\n    from rdf_persistence.persistence.services import store",
]
# The generator package is guarded by the same rule: its testkit and the freshness plugin are public.
GENERATOR_REFUSED = [
    "from rdf_persistence_generation.testkit.conformance import Conformance",
    "from rdf_persistence_generation.testkit import conformance",
    "from rdf_persistence_generation.config import GenerationTarget",
    "import rdf_persistence_generation.config",
    "from rdf_persistence_generation import config",
]


def module(tmp_path: Path, source: str) -> Path:
    path = tmp_path / "test_consumer.py"
    path.write_text(source + "\n")
    return path


@pytest.mark.parametrize("source", ALLOWED)
def test_a_public_import_is_accepted(tmp_path, source):
    assert_public_imports(module(tmp_path, source))


@pytest.mark.spec(
    "rp-testkit",
    "Tests wait on a condition with a deadline through the public test module",
    "the import an application test makes",
)
def test_the_waiting_helpers_are_exported_from_the_public_module():
    import rdf_persistence.testkit as testkit

    assert {"wait_until", "wait_until_async"} <= set(testkit.__all__), (
        "both waiting helpers are in the public list"
    )
    assert callable(testkit.wait_until), "the sync waiting helper is callable"
    assert callable(testkit.wait_until_async), "the async waiting helper is callable"


@pytest.mark.parametrize("source", REFUSED)
def test_an_import_of_a_toolkit_layer_is_refused_and_named(tmp_path, source):
    with pytest.raises(AssertionError, match="rdf_persistence"):
        assert_public_imports(module(tmp_path, source))


@pytest.mark.parametrize("source", GENERATOR_REFUSED)
def test_an_import_of_a_generator_module_is_refused_and_named(tmp_path, source):
    with pytest.raises(AssertionError, match="rdf_persistence_generation"):
        assert_public_imports(module(tmp_path, source))


def test_a_deep_generator_testkit_import_is_named_in_full(tmp_path):
    source = "from rdf_persistence_generation.testkit.conformance import Conformance"
    with pytest.raises(
        AssertionError,
        match=r"test_consumer\.py:1 imports rdf_persistence_generation\.testkit\.conformance",
    ):
        assert_public_imports(module(tmp_path, source))


@pytest.mark.spec("rp-package-boundaries", "Consumers use the public API only", confidence="medium")
def test_guarding_the_generator_imports_never_imports_the_generator(tmp_path):
    """#200: the guard reads the generator's folder; the library never imports the generator."""
    path = module(tmp_path, "from rdf_persistence_generation.testkit import Conformance")
    code = (
        "import sys; from rdf_persistence.testkit import assert_public_imports; "
        f"assert_public_imports({str(path)!r}); "
        "print(any(m.startswith('rdf_persistence_generation') for m in sys.modules))"
    )
    ran = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert ran.stdout.strip() == "False", "no module of the generator was imported"


@pytest.mark.spec(
    "rp-testkit",
    "The model guards are public names of the testkit",
    "an undocumented testkit module is still refused",
)
def test_a_testkit_module_is_refused_by_name(tmp_path):
    with pytest.raises(AssertionError, match=r"rdf_persistence\.testkit\.exceptions"):
        assert_public_imports(module(tmp_path, "from rdf_persistence.testkit.exceptions import X"))


def test_every_offending_import_is_listed_with_its_line(tmp_path):
    path = module(
        tmp_path,
        "from rdf_persistence import Store\nimport rdf_persistence.files.adapters.s3\nfrom rdf_persistence.files.services import files",
    )
    with pytest.raises(AssertionError) as caught:
        assert_public_imports(path)
    assert "test_consumer.py:2" in str(caught.value), "the adapter import is named with its line"
    assert "test_consumer.py:3" in str(caught.value), "and so is the services import"


@pytest.mark.spec("rp-testkit", confidence="medium")
def test_the_refusal_of_a_token_is_named_by_the_testkit_itself():
    from rdf_persistence.testkit import TokenRefusedError

    assert TokenRefusedError(401).status_code == 401, "the error a consumer's test expects"
