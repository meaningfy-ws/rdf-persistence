"""A test worker releases memory between test modules (PD-9): the caches, the hook's decision, the effect."""

import gc
import tracemalloc
from pathlib import Path
from types import SimpleNamespace

import pytest
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.service_views import service_view
from rdf_persistence.testkit import clear_caches, release_memory
from rdf_persistence.testkit.memory import CacheCounts, after_test
from tests.toy import TOY_SCHEMA
from tests.toy_service import ToyService

pytestmark = pytest.mark.spec(
    "rp-testkit", "A test worker releases memory between test modules", confidence="medium"
)


def live_kits() -> int:
    gc.collect()
    return sum(isinstance(o, ServiceKit) for o in gc.get_objects())


@pytest.mark.spec(
    "rp-testkit", "A test worker releases memory between test modules", "a library drops its caches"
)
def test_clear_caches_finds_a_cache_in_each_library() -> None:
    counts = clear_caches()
    assert counts["linkml_runtime"] >= 1, (
        "no lru_cache found on SchemaView: linkml-runtime renamed them"
    )
    assert counts["fastapi"] >= 1, (
        "no lru_cache found in fastapi.dependencies.models: FastAPI renamed them"
    )
    assert counts["typing"] >= 1, "no cache cleanup found in typing: CPython renamed _cleanups"


def test_clear_caches_can_leave_typing_alone() -> None:
    counts = clear_caches(include_typing=False)
    assert counts["typing"] == 0, "include_typing=False clears no typing cache"
    assert counts["linkml_runtime"] >= 1, "SchemaView caches are still cleared"
    assert counts["fastapi"] >= 1, "FastAPI caches are still cleared"


def test_release_reports_the_caches_it_cleared() -> None:
    counts: CacheCounts = release_memory()
    assert counts["linkml_runtime"] >= 1, "release clears linkml-runtime"
    assert counts["fastapi"] >= 1, "release clears FastAPI"


def test_release_empties_the_store_of_service_views_and_reports_their_count() -> None:
    loads: list[object] = []

    def counting(path: str | Path) -> SchemaView:
        loads.append(path)
        return load_schema(path)

    ToyService()  # a kit puts its schema's view in the store
    counts = release_memory()
    assert counts["service_views"] >= 1, "the kit's view was in the store and is counted"

    service_view(TOY_SCHEMA, load=counting)
    assert len(loads) == 1, "after the release the next call loads again"
    assert release_memory()["service_views"] == 1, "only the view loaded since is counted"


@pytest.mark.spec(
    "rp-testkit", "A test worker releases memory between test modules", "apps no test holds"
)
def test_release_leaves_no_service_kit_of_dropped_services() -> None:
    release_memory()  # a kit an earlier test left in a cache is not this test's
    before = live_kits()
    services = [ToyService() for _ in range(3)]
    assert live_kits() >= before + 3, "the three services are alive"
    del services
    release_memory()
    assert live_kits() == before, "no ServiceKit outlives its dropped service after release"


KITS = 4
KEPT_PER_KIT = 1 * 2**20  # bytes; a kit kept about 18 MB before #719


@pytest.mark.timeout(300)  # tracemalloc records each allocation: over 120 s on a slow runner
def test_a_dropped_kit_keeps_no_memory_once_fastapi_caches_are_cleared() -> None:
    """FastAPI's bounded caches hold a kit until cleared (the plugin does it after each test); nothing else may (#719)."""
    ToyService()  # warm-up: imports, the shared view and first-call caches are not a kit's
    clear_fastapi_caches()
    gc.collect()
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        for _ in range(KITS):
            ToyService()
            clear_fastapi_caches()
            gc.collect()
        kept = tracemalloc.get_traced_memory()[0] - before
    finally:
        tracemalloc.stop()
    assert kept < KITS * KEPT_PER_KIT, (
        f"{KITS} dropped kits keep {kept / 2**20:.1f} MB: something outside FastAPI's caches holds them"
    )


def clear_fastapi_caches() -> None:
    from fastapi.dependencies import models

    for value in vars(models).values():
        if callable(getattr(value, "cache_clear", None)):
            value.cache_clear()


def _item(module: object) -> SimpleNamespace:
    return SimpleNamespace(module=module)


A, B = object(), object()


@pytest.mark.spec("rp-testkit", "A test worker releases memory between test modules")
@pytest.mark.parametrize(
    ("nextitem", "environ", "expected"),
    [
        (_item(A), {}, ["clear"]),
        (_item(B), {}, ["clear", "release"]),
        (None, {}, ["clear", "release"]),
        (_item(A), {"TEST_RELEASE": "off"}, []),
        (_item(B), {"TEST_RELEASE": "off"}, []),
        (None, {"TEST_RELEASE": "off"}, []),
        (_item(B), {"TEST_RELEASE": "on"}, ["clear", "release"]),
    ],
    ids=["same-module", "next-module", "last", "off-same", "off-next", "off-last", "on"],
)
def test_after_test_decides_what_to_run(
    nextitem: SimpleNamespace | None, environ: dict[str, str], expected: list[str]
) -> None:
    calls: list[str] = []
    after_test(
        _item(A),
        nextitem,
        clear=lambda: calls.append("clear"),
        release=lambda: calls.append("release"),
        environ=environ,
    )
    assert calls == expected, "the calls made after a test"


def test_after_test_never_fails_a_test() -> None:
    def broken() -> None:
        raise RuntimeError("cache gone")

    after_test(_item(A), None, clear=broken, release=broken, environ={})


@pytest.mark.spec(
    "rp-testkit", "A test worker releases memory between test modules", "apps no test holds"
)
def test_module_scoped_service_is_gone_after_the_modules_last_test(
    pytester: pytest.Pytester, tmp_path
) -> None:
    pytester.makeconftest('pytest_plugins = ["rdf_persistence.testkit.memory_plugin"]\n')
    report = tmp_path / "kits.txt"
    pytester.makepyfile(
        test_a="""
        import pytest
        from tests.toy_service import ToyService

        @pytest.fixture(scope="module")
        def service():
            return ToyService()

        def test_uses_it(service):
            assert service.kit
        """,
        test_b=f"""
        import gc
        from rdf_persistence.api.entrypoints.kit import ServiceKit

        def test_none_alive():
            gc.collect()
            n = sum(isinstance(o, ServiceKit) for o in gc.get_objects())
            open({str(report)!r}, "w").write(str(n))
        """,
    )
    release_memory()
    before = live_kits()
    result = pytester.runpytest_inprocess(
        "-p", "no:randomly", "-n", "0", "--no-cov", "-p", "no:cacheprovider"
    )
    result.assert_outcomes(passed=2)
    assert int(report.read_text()) <= before, "no kit of the first module is alive in the second"
