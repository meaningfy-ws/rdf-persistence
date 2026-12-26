"""The typed client against the toy's served document and generated types (typed-ts-client D-5, D-7).

Needs Node 20 and ``make client-deps``; ``make test-client`` runs this folder.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.integration.client.loopback import RunningToy

ROOT = Path(__file__).parents[3]
CLIENT = ROOT / "tests" / "client"
OUT = CLIENT / "out"
RUN_TIMEOUT = (
    60  # seconds, the one `node --test` call (D-7); under the test's 120 s limit (pytest.ini)
)
GOLDEN = ROOT / "tests" / "fixtures" / "library" / "golden" / "openapi" / "openapi.json"
GENERATED = ROOT / "tests" / "fixtures" / "library" / "web" / "src" / "domain" / "generated"
PATHS = CLIENT / "paths.ts"
CONFORMANCE = CLIENT / "types" / "conformance.gen.ts"
TIMEOUT = 110  # seconds, one npx or tsc call, under the 120 s test timeout

# Names whose component and generated types differ, each with its reason; a new entry is a decision.
KNOWN_DIFFERENCES: dict[str, str] = {}

# Names checked one way, the LinkML type assignable to the component (DD-9, #1058): the model's value
# is a valid body. An entry that is equal both ways is stale. Grant and GrantSet are equal both ways
# since #1261: each oneOf branch of the component types the slot it names and bars the other.
ONE_WAY: dict[str, str] = {}

# One field per name left out of the comparison: the served OpenAPI narrows it to the schema's
# extension component (rp-discussion), which the toolkit's own LinkML type cannot name (Any).
NARROWED = {"CommentRequest": "fields"}

# The lines of conformance.gen.ts: a name checked both ways, one way, and a one-way name that must
# still differ (its line fails when the two are equal).
COMPONENT_LINE = re.compile(
    r"^const _(?P<name>\w+?)(?P<kind>_one_way|_still_differs)?: (?:Same|OneWay)<", re.MULTILINE
)
EXPORTED = re.compile(r"^export (?:interface|type) (?P<name>\w+)", re.MULTILINE)
REEXPORTED = re.compile(r'^export \* from "\./(?P<module>\w+)";', re.MULTILINE)
ERROR_LINE = re.compile(r"conformance\.gen\.ts\((?P<line>\d+),")


def run(
    command: list[str], env: dict[str, str] | None = None, timeout: int = TIMEOUT
) -> subprocess.CompletedProcess[str]:
    """Run ``command`` from the root; fail without its program (Node) or when it overruns ``timeout``."""
    try:
        return subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=timeout,
        )
    except FileNotFoundError:
        pytest.fail(
            f"{command[0]} is not on PATH: install Node 20 or later to run the client tests"
        )
    except subprocess.TimeoutExpired as expired:
        print(
            "".join(
                part.decode(errors="replace") if isinstance(part, bytes) else part or ""
                for part in (expired.stdout, expired.stderr)
            )
        )
        pytest.fail(f"{command[0]} timed out after {timeout} s; its partial output is above")


def succeeded(done: subprocess.CompletedProcess[str], what: str) -> str:
    """The output of ``done``; an error exit prints it and fails naming ``what``."""
    output = done.stdout + done.stderr
    if done.returncode != 0:
        print(output)
    assert done.returncode == 0, f"{what} failed:\n{output}"
    return output


def run_node(command: list[str], path: str | None = None) -> str:
    """Run ``npx --prefix tests/client <command>`` from the root; fail without Node or on an error exit."""
    env = None if path is None else {"PATH": path}
    return succeeded(run(["npx", "--prefix", str(CLIENT), *command], env), " ".join(command))


def write_paths() -> None:
    run_node(["openapi-typescript", str(GOLDEN), "-o", str(PATHS)])


def tsc(*arguments: str) -> subprocess.CompletedProcess[str]:
    return run(["npx", "--prefix", str(CLIENT), "tsc", *arguments])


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
    "A raw body may be streamed",
    "a stream without its length does not compile",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A consumer fakes the service with a fake typed by its paths",
    "an answer the document does not allow does not compile",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "Listings are read page by page",
    "an offset-paged listing does not compile in `pages`",
)
def test_the_toy_client_compiles() -> None:
    write_paths()
    run_node(["tsc", "-p", str(CLIENT / "tsconfig.json"), "--noEmit"])


@pytest.mark.spec("rp-typescript-client", "The client keeps the service's version rules")
@pytest.mark.spec(
    "rp-typescript-client",
    "The client keeps the service's version rules",
    "a stale write through the client",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "Refusals reach the caller as typed errors",
    "Outline of the toy's refusals",
)
@pytest.mark.spec(
    "rp-typescript-client", "Listings are read page by page", "five books in pages of two"
)
@pytest.mark.spec(
    "rp-typescript-client",
    "Files, threads, assignees and dumps are reached through the client",
    "assignees set through the client",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "Files, threads, assignees and dumps are reached through the client",
    "a comment through the client",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "Files, threads, assignees and dumps are reached through the client",
    "a file round trip",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "Files, threads, assignees and dumps are reached through the client",
    "a dump restored",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A raw body may be streamed",
    "a dump restored from a stream",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A server may ask the client for a refusal instead of a network error or a call without a token",
    "a network failure becomes a refusal",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A server may ask the client for a refusal instead of a network error or a call without a token",
    "a network failure stays an error by default",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A server may ask the client for a refusal instead of a network error or a call without a token",
    "an aborted call stays an abort",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A server may ask the client for a refusal instead of a network error or a call without a token",
    "no token, no call",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A server may ask the client for a refusal instead of a network error or a call without a token",
    "a token given, the call sent",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "The client keeps the service's version rules",
    "an answer without a version",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A raw body may be streamed",
    "a browser's multipart upload passed on as a stream",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A consumer fakes the service with a fake typed by its paths",
    "a documented answer through the client",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A consumer fakes the service with a fake typed by its paths",
    "a create answers its member id",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A consumer fakes the service with a fake typed by its paths",
    "a problem answer",
)
@pytest.mark.spec(
    "rp-typescript-client",
    "A consumer fakes the service with a fake typed by its paths",
    "a call without an answer",
)
def test_the_client_runs_against_the_toy(toy_server: RunningToy) -> None:
    write_paths()
    # a file removed from run/ must not run from a stale build
    shutil.rmtree(OUT, ignore_errors=True)
    run_node(["tsc", "-p", str(CLIENT / "tsconfig.json")])
    files = sorted(str(file) for file in (OUT / "client" / "run").glob("*.test.js"))
    assert files, f"tsc wrote no run test under {OUT / 'client' / 'run'}"
    env = {
        **os.environ,
        "RP_BASE_URL": toy_server.base_url,
        "RP_TOKENS": json.dumps(toy_server.tokens),
        "RP_PRINCIPALS": json.dumps(toy_server.principals),
    }
    succeeded(run(["node", "--test", *files], env, RUN_TIMEOUT), "node --test")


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
        "type OneWay<A, B> = [A] extends [B] ? true : false;\n"
        "type Same<A, B> = OneWay<A, B> extends true ? OneWay<B, A> : false;\n"
    )
    lines = []
    for name in shared:
        pair = f'components["schemas"]["{name}"], G.{name}'
        if name in NARROWED:
            field = NARROWED[name]
            pair = f'Omit<components["schemas"]["{name}"], "{field}">, Omit<G.{name}, "{field}">'
        if name in ONE_WAY:
            lines.append(
                f'const _{name}_one_way: OneWay<G.{name}, components["schemas"]["{name}"]> = true;'
            )
            lines.append(f"const _{name}_still_differs: Same<{pair}> = false;")
        else:
            lines.append(f"const _{name}: Same<{pair}> = true;")
    if "Grant" in shared:  # #1058: a grant naming neither role nor action is refused
        lines.append("// @ts-expect-error neither role nor action")
        lines.append('const _grant_neither: G.Grant = { assignee: "a", target: "t" };')
    lines.append('const _any_is_unknown: Same<components["schemas"]["Any"], unknown> = true;')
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
    failed = [
        COMPONENT_LINE.match(source_lines[int(m["line"]) - 1])
        for m in ERROR_LINE.finditer(done.stdout)
        if COMPONENT_LINE.match(source_lines[int(m["line"]) - 1])
    ]
    assert done.returncode == 0 or failed, f"tsc failed without naming a type:\n{done.stdout}"
    differing = {m["name"] for m in failed if not m["kind"]}
    not_assignable = sorted(m["name"] for m in failed if m["kind"] == "_one_way")
    now_equal = sorted(m["name"] for m in failed if m["kind"] == "_still_differs")
    stale = sorted(set(KNOWN_DIFFERENCES) - differing)
    unexpected = sorted(differing - set(KNOWN_DIFFERENCES))
    print(
        f"conformance: {len(shared) - len(KNOWN_DIFFERENCES) - len(ONE_WAY)} equal both ways, "
        f"{len(ONE_WAY)} one way {sorted(ONE_WAY)}, known differences: {sorted(KNOWN_DIFFERENCES)}"
    )
    assert not stale, f"a known difference is now equal, remove it: {stale}"
    assert not now_equal, f"a one-way name is equal both ways, remove it from ONE_WAY: {now_equal}"
    assert not not_assignable, f"the type is not assignable to the component of: {not_assignable}"
    assert not unexpected, f"the component and the generated type differ for: {unexpected}"
