"""The shared scratch import-linter helper reads a broken contract however its name wraps (D-25, 8.1)."""

import pytest

from tests.import_contracts import broken_in, run_contracts, scratch_config

pytestmark = pytest.mark.spec("rp-package-boundaries", confidence="medium")

KEYS = ("domain-pure", "adapters-of-themes-import-no-services-or-entrypoints")


def test_a_broken_contract_is_found_by_its_key():
    report = "domain-pure BROKEN\nadapters-of-themes-import-no-services-or-entrypoints KEPT\n"

    assert broken_in(report, KEYS) == ["domain-pure"]


@pytest.mark.parametrize(
    "report",
    [
        "adapters-of-themes-import-no-services-or-\nentrypoints BROKEN\n",
        "adapters-of-themes-import-no-services-\n  or-entrypoints\n  BROKEN\n",
        "adapters-of-themes-import-no-services-or-entrypoints\nBROKEN\n",
    ],
)
def test_a_name_wrapped_over_lines_is_still_found(report):
    assert broken_in(report, KEYS) == [KEYS[1]]


@pytest.mark.parametrize(
    "report",
    [
        "other-domain-pure BROKEN\n",
        "domain-pure-extra BROKEN\n",
        "Analyzed 3 files, 2 dependencies.\n----\nmy-domain-pure BROKEN\n",
    ],
)
def test_a_key_is_matched_exactly_and_not_as_part_of_another_contract_name(report):
    assert broken_in(report, KEYS) == []


def test_the_first_contract_after_the_header_is_found_by_its_exact_key():
    report = "Analyzed 3 files, 2 dependencies.\n-----\ndomain-pure BROKEN\nother KEPT\n"

    assert broken_in(report, KEYS) == ["domain-pure"]


def test_a_contract_that_is_kept_or_not_asked_for_is_not_reported():
    report = "domain-pure KEPT\nsome-other-contract BROKEN\n"

    assert broken_in(report, KEYS) == []


def test_the_scratch_config_names_each_contract_by_its_key():
    config = scratch_config(KEYS)

    assert [config[f"importlinter:contract:{key}"]["name"] for key in KEYS] == list(KEYS)


def test_a_contract_gone_from_the_source_is_named():
    with pytest.raises(AssertionError, match="no-such-contract is gone"):
        scratch_config(("no-such-contract",))


PYLD_CONTRACT = "pyld-only-through-the-jsonld-module"
PYLD_IMPORTS = "from pyld import jsonld\nfrom pyld.jsonld import JsonLdProcessor\n"


@pytest.mark.spec(
    "rp-service-api",
    "Concurrent requests never fail on the JSON-LD processor",
    "a module that imports the processor itself",
)
@pytest.mark.parametrize(
    ("module", "source", "broken"),
    [
        ("persistence/services/jsonld.py", PYLD_IMPORTS, []),
        ("api/services/framing.py", "import pyld\n", [PYLD_CONTRACT]),
        ("api/services/framing.py", PYLD_IMPORTS, [PYLD_CONTRACT]),
        ("persistence/services/other.py", PYLD_IMPORTS, [PYLD_CONTRACT]),
    ],
    ids=["the jsonld module", "api, plain import", "api, from import", "a sibling module"],
)
def test_pyld_is_imported_only_by_the_jsonld_module(tmp_path, module, source, broken):
    layout = {
        "__init__.py": "",
        "persistence/__init__.py": "",
        "persistence/services/__init__.py": "",
    }
    layout |= {"api/__init__.py": "", "api/services/__init__.py": "", module: source}

    # the scratch may lack the jsonld module, so its ignore may match nothing without that being an error
    quiet = {
        PYLD_CONTRACT: {
            "unmatched_ignore_imports_alerting": "none",
            # the contract's own allowance, which the scratch config empties (D-8)
            "ignore_imports": "\nrdf_persistence.persistence.services.jsonld -> pyld",
        }
    }
    code, found = run_contracts(tmp_path, layout, (PYLD_CONTRACT,), quiet)

    assert found == broken, (
        f"{module} importing pyld: the contract breaks exactly when it is not the jsonld module"
    )
    assert (code == 0) == (not broken), "the exit code follows the verdict"


def test_a_planted_import_breaks_the_contract_and_the_control_keeps_it(tmp_path):
    layout = {
        "__init__.py": "",
        "core/__init__.py": "",
        "core/domain/__init__.py": "",
        "core/services/__init__.py": "",
        "core/domain/x.py": "",
    }
    control = run_contracts(tmp_path / "control", layout, ("domain-pure",))
    planted = run_contracts(
        tmp_path / "planted", {**layout, "core/domain/x.py": "import httpx\n"}, ("domain-pure",)
    )

    assert control == (0, []), "the layout alone keeps the contract"
    assert planted[0] != 0, "a domain importing httpx is not kept"
    assert planted[1] == ["domain-pure"], "and the helper names it"
