"""The typed client against the toy's served document and generated types (typed-ts-client D-5, D-7).

Needs Node 20 and ``make client-deps``; ``make test-client`` runs this folder.
"""

import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
CLIENT = ROOT / "tests" / "client"
GOLDEN = ROOT / "tests" / "fixtures" / "library" / "golden" / "openapi" / "openapi.json"
GENERATED = ROOT / "tests" / "fixtures" / "library" / "web" / "src" / "domain" / "generated"
PATHS = CLIENT / "paths.ts"
CONFORMANCE = CLIENT / "types" / "conformance.gen.ts"
TIMEOUT = 110  # seconds, under the 120 s test timeout

# Names whose component and generated types differ, each with its reason; a new entry is a decision.
KNOWN_DIFFERENCES = {
    "Page": "items Any[] and an optional type in the component; unknown[] and no type in rp_service.ts"
}

COMPONENT_LINE = re.compile(r"^const _(?P<name>\w+): Same<", re.MULTILINE)
EXPORTED = re.compile(r"^export (?:interface|type) (?P<name>\w+)", re.MULTILINE)
REEXPORTED = re.compile(r'^export \* from "\./(?P<module>\w+)";', re.MULTILINE)
ERROR_LINE = re.compile(r"conformance\.gen\.ts\((?P<line>\d+),")


def run_node(command: list[str], path: str | None = None) -> str:
    """Run ``npx --prefix tests/client <command>`` from the root; fail without Node or on an error exit."""
    env = None if path is None else {"PATH": path}
    try:
        done = subprocess.run(
            ["npx", "--prefix", str(CLIENT), *command],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=TIMEOUT,
        )
    except FileNotFoundError:
        pytest.fail("npx is not on PATH: install Node 20 or later to run the client tests")
    output = done.stdout + done.stderr
    if done.returncode != 0:
        print(output)
    assert done.returncode == 0, f"{' '.join(command)} failed:\n{output}"
    return output


def write_paths() -> None:
    run_node(["openapi-typescript", str(GOLDEN), "-o", str(PATHS)])


def tsc(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["npx", "--prefix", str(CLIENT), "tsc", *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=TIMEOUT,
    )


@pytest.mark.spec(
    "rp-typescript-client", "A typed client calls every JSON operation the service serves"
)
def test_a_missing_node_is_a_failure_that_says_to_install_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(pytest.fail.Exception, match="install Node 20"):
        run_node(["tsc", "--version"], path=str(tmp_path))


@pytest.mark.spec(
    "rp-typescript-client",
    "A typed client calls every JSON operation the service serves",
    "the toy's client compiles",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A typed client calls every JSON operation the service serves",
    "misuse does not compile",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "Listings are read page by page",
    "an offset-paged listing does not compile in `pages`",
)
def test_the_toy_client_compiles() -> None:
    write_paths()
    run_node(["tsc", "-p", str(CLIENT / "tsconfig.json"), "--noEmit"])


def reexported_names() -> set[str]:
    index = (GENERATED / "index.ts").read_text(encoding="utf-8")
    names: set[str] = set()
    for module in REEXPORTED.findall(index):
        names |= set(EXPORTED.findall((GENERATED / f"{module}.ts").read_text(encoding="utf-8")))
    return names


def conformance_source(shared: list[str]) -> str:
    header = (
        'import type { components } from "../paths.js";\n'
        'import type * as G from "../../fixtures/library/web/src/domain/generated/index.js";\n'
        "type Same<A, B> = [A] extends [B] ? ([B] extends [A] ? true : false) : false;\n"
    )
    lines = [
        f'const _{name}: Same<components["schemas"]["{name}"], G.{name}> = true;' for name in shared
    ]
    return header + "\n".join(lines) + "\n"


@pytest.mark.spec(
    "rp-typescript-client",
    "The client's types and the generated types agree",
    "the toy's types agree",
)
def test_each_component_is_the_linkml_type_of_its_name() -> None:
    write_paths()
    components = set(json.loads(GOLDEN.read_text(encoding="utf-8"))["components"]["schemas"])
    shared = sorted(components & reexported_names())
    assert shared, "the document and the re-exported files share no name"
    source = conformance_source(shared)
    CONFORMANCE.write_text(source, encoding="utf-8")
    done = tsc(
        "--noEmit", "--strict", "--target", "ES2022", "--module", "ES2022",
        "--moduleResolution", "Bundler", "--pretty", "false", str(CONFORMANCE),
    )  # fmt: skip
    source_lines = source.splitlines()
    differing = {
        COMPONENT_LINE.match(source_lines[int(m["line"]) - 1])["name"]
        for m in ERROR_LINE.finditer(done.stdout)
        if COMPONENT_LINE.match(source_lines[int(m["line"]) - 1])
    }
    assert done.returncode == 0 or differing, f"tsc failed without naming a type:\n{done.stdout}"
    stale = sorted(set(KNOWN_DIFFERENCES) - differing)
    unexpected = sorted(differing - set(KNOWN_DIFFERENCES))
    checked = len(shared) - len(KNOWN_DIFFERENCES)
    print(
        f"conformance: {checked} shared names equal, known differences: {sorted(KNOWN_DIFFERENCES)}"
    )
    assert not stale, f"a known difference is now equal, remove it: {stale}"
    assert not unexpected, f"the component and the generated type differ for: {unexpected}"
