"""The container fixtures need the extra ``rdf-persistence[testkit]``; the testkit root does not (PD-16)."""

import importlib
import subprocess
import sys

import pytest

pytestmark = pytest.mark.spec("rp-testkit", confidence="medium")

CONTAINERS = "rdf_persistence.testkit.containers"


@pytest.mark.spec("rp-testkit", "Adapters are tested against real containers")
def test_testkit_root_does_not_import_testcontainers() -> None:
    code = "import sys, rdf_persistence.testkit; sys.exit('testcontainers' in sys.modules)"
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "importing the testkit root does not import testcontainers"
    )


@pytest.mark.parametrize(
    "module",
    [
        "rdf_persistence.testkit.streams",
        "rdf_persistence.api.entrypoints.service",
        "rdf_persistence_test_control.run_queue",
        "rdf_persistence_test_control.selection_data",
        "rdf_persistence_test_control.changed_tests",
        "rdf_persistence_test_control.wide_run",
    ],
)
def test_testkit_root_does_not_load_the_module(module: str) -> None:
    code = f"import sys, rdf_persistence.testkit; sys.exit({module!r} in sys.modules)"
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        f"importing the testkit root does not load {module}"
    )


@pytest.mark.spec("rp-testkit", "Adapters are tested against real containers")
def test_missing_extra_names_the_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "testcontainers", None)  # X5
    for name in [m for m in sys.modules if m.startswith(CONTAINERS)]:
        monkeypatch.delitem(sys.modules, name)  # X5
    with pytest.raises(ImportError, match=r"rdf-persistence\[testkit\]"):
        importlib.import_module(CONTAINERS)


def test_testkit_root_does_not_import_the_token_or_provisioning_libraries() -> None:
    code = "import sys, rdf_persistence.testkit; sys.exit('jwt' in sys.modules or 'cryptography' in sys.modules)"
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "importing the testkit root does not import the token or provisioning libraries"
    )


@pytest.mark.parametrize(
    "name",
    [
        "TokenSigner",
        "new_key",
        "shared_key",
        "file_key",
        "access_token",
        "create_machine_user",
        "provision_project",
    ],
)
def test_the_token_and_provisioning_names_load_on_first_use(name: str) -> None:
    import rdf_persistence.testkit as testkit

    assert callable(getattr(testkit, name)), (
        "each token or provisioning name is callable once loaded"
    )


@pytest.mark.spec(
    "rp-testkit", "The generator's test helpers live with the generator", "the testkit alone"
)
def test_assert_isomorphic_loads_without_a_warning_or_the_generator() -> None:
    """D-10: the graph comparison lives in the library, so a consumer of it never meets the generator."""
    code = (
        "import sys, warnings; warnings.simplefilter('error'); "
        "from rdf_persistence.testkit import assert_isomorphic; "
        "sys.exit(any(m.startswith('rdf_persistence_generation') for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "the name loads with no DeprecationWarning and no generator module"
    )


def test_assert_isomorphic_is_a_public_testkit_name() -> None:
    import rdf_persistence.testkit as testkit

    assert "assert_isomorphic" in testkit.__all__, "a consumer test may use only public names"
    assert callable(testkit.assert_isomorphic), "the name loads on first use"


@pytest.mark.spec(
    "rp-testkit", "A test prohibits one aggregate for one principal", confidence="medium"
)
def test_prohibit_is_a_public_lazily_loaded_testkit_name() -> None:
    code = (
        "import sys, rdf_persistence.testkit as t; "
        "assert 'prohibit' in t.__all__ and "
        "'rdf_persistence.testkit.access' not in sys.modules; "
        "assert callable(t.prohibit)"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "prohibit is in __all__, not loaded with the root, and callable on first use"
    )


@pytest.mark.spec(
    "rp-testkit",
    "The testkit serves an application on a loopback port",
    "the testkit loads without the server",
)
def test_the_loopback_names_are_public_and_load_without_uvicorn() -> None:
    code = (
        "import sys, rdf_persistence.testkit as t; "
        "assert 'uvicorn' not in sys.modules; "
        "assert 'serve_on_loopback' in t.__all__ and 'LoopbackError' in t.__all__ "
        "and 'Loopback' in t.__all__; "
        "assert callable(t.serve_on_loopback)"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "the names are public and importing the root does not import uvicorn"
    )


@pytest.mark.spec("rp-testkit", "A test signer's key can be kept in a file", confidence="medium")
def test_file_key_is_a_public_lazily_loaded_testkit_name() -> None:
    code = (
        "import sys, rdf_persistence.testkit as t; "
        "assert 'file_key' in t.__all__ and "
        "'rdf_persistence.testkit.tokens' not in sys.modules; "
        "assert callable(t.file_key)"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "file_key is in __all__, not loaded with the root, and callable on first use"
    )


def test_issuer_is_the_public_issuer_the_signer_signs_for() -> None:
    import rdf_persistence.testkit as testkit

    assert "ISSUER" in testkit.__all__, "a consumer test may use only public names"
    assert testkit.ISSUER == "https://idp.test", "the name is the issuer TokenSigner signs for"


def test_an_unknown_testkit_name_is_an_attribute_error() -> None:
    import rdf_persistence.testkit as testkit

    with pytest.raises(AttributeError, match="no_such_helper"):
        testkit.no_such_helper  # noqa: B018


@pytest.mark.filterwarnings("ignore:.*moved to rdf_persistence_generation:DeprecationWarning")
def test_every_name_of_all_resolves() -> None:
    import rdf_persistence.testkit as testkit

    assert [name for name in testkit.__all__ if not hasattr(testkit, name)] == [], (
        "every name in __all__ resolves"
    )


@pytest.mark.spec(
    "rp-testkit",
    "The model guards are public names of the testkit",
    "importing the testkit stays light",
)
@pytest.mark.parametrize("heavy", ["hypothesis", "pyshacl"])
def test_testkit_root_does_not_import_the_heavy_libraries(heavy: str) -> None:
    code = f"import sys, rdf_persistence.testkit; sys.exit({heavy!r} in sys.modules)"
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "the import ran clean in a fresh interpreter"
    )


@pytest.mark.spec("rp-testkit", "The model guards are public names of the testkit")
@pytest.mark.parametrize(
    "name",
    [
        "assert_models_generated",
        "model_shape_diff",
        "model_schema_diff",
        "class_shapes",
        "read_snapshot",
        "write_snapshot",
        "snapshot_diff",
        "assert_isomorphic",
    ],
)
def test_the_guard_api_is_in_all(name: str) -> None:
    import rdf_persistence.testkit as testkit

    assert name in testkit.__all__, "the name is exported"


@pytest.mark.spec("rp-events", confidence="medium")
def test_the_package_and_the_testkit_do_not_import_the_event_bus_libraries() -> None:
    """TC-31: faststream and redis load only with `rdf_persistence.events.adapters.redis_events`."""
    code = (
        "import rdf_persistence, rdf_persistence.testkit, sys; "
        "assert 'faststream' not in sys.modules and 'redis' not in sys.modules"
    )
    assert subprocess.run([sys.executable, "-I", "-c", code], check=False).returncode == 0, (
        "importing the package and the testkit does not import the event bus libraries"
    )
