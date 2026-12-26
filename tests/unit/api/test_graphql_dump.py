"""``rp-graphql-schema`` prints the schema a service serves without serving it (graphql-read-write D-16)."""

import importlib
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from graphql import build_client_schema, build_schema, get_introspection_query, print_schema

from rdf_persistence.api.entrypoints.graphql_dump import main
from tests.scene import Scene
from tests.toy_service import ADA

MODULE = "graphql_dump_target"
UNREACHABLE = "graphql_dump_unreachable"
NAMES = "graphql_dump_names"
COMMAND = "A command prints the GraphQL schema"
# GraphQL off: the command prints the kit's schema all the same
SOURCE = """
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from tests.toy_service import ToyService

read_only = ToyService().kit
served = ToyService(
    toolkit=ToolkitSettings(
        graphql=GraphqlSettings(enabled=True, allow_writes=True, max_query_bytes=100_000)
    )
)
writing = served.kit
value = 3
"""
# a real kit's class over the parts ``build_schema`` reads: two classes that would share one name
NAMES_SOURCE = """
from rdf_persistence.api import ServiceKit
from tests.unit.api.graphql_kit import named_kit

kit = ServiceKit.__new__(ServiceKit)
kit.__dict__.update(vars(named_kit("classes: {Web-Site: {}, Web_Site: {}}")))
"""


@pytest.fixture
def module_in_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Modules in the working folder, which ``main`` puts first on ``sys.path`` itself."""
    (tmp_path / f"{MODULE}.py").write_text(SOURCE)
    (tmp_path / f"{NAMES}.py").write_text(NAMES_SOURCE)
    (tmp_path / f"{UNREACHABLE}.py").write_text(
        'raise ConnectionError("store unreachable\\nat start-up")\n'
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    yield tmp_path
    for name in (MODULE, NAMES, UNREACHABLE):
        sys.modules.pop(name, None)


def printed(capsys: pytest.CaptureFixture[str], attribute: str) -> str:
    capsys.readouterr()
    assert main([f"{MODULE}:{attribute}"]) == 0, "a kit exits 0"
    return capsys.readouterr().out


@pytest.mark.spec("rp-graphql-surface", COMMAND, "the printed schema is the served one")
async def test_the_printed_text_is_the_schema_the_endpoint_answers_to_introspection(
    module_in_cwd: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = printed(capsys, "writing")

    toy = importlib.import_module(MODULE).served
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        answer = await http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": get_introspection_query(one_of=True)},  # else ``@oneOf`` is not told
            headers=scene.headers(ADA),
        )

    served = print_schema(build_client_schema(answer.json()["data"]))
    assert text == served + "\n", "the served schema and one newline"
    assert print_schema(build_schema(text)) + "\n" == text, "graphql-core builds the text"


@pytest.mark.spec("rp-graphql-surface", COMMAND, "the printed schema is the served one")
@pytest.mark.parametrize(("attribute", "writes"), [("writing", True), ("read_only", False)])
def test_mutations_are_printed_only_with_writes_on(
    module_in_cwd: Path, capsys: pytest.CaptureFixture[str], attribute: str, writes: bool
) -> None:
    schema = build_schema(printed(capsys, attribute))

    assert (schema.mutation_type is not None) is writes, "Mutation follows the settings"
    assert schema.subscription_type is not None, "Subscription is always there"


@pytest.mark.spec("rp-graphql-surface", COMMAND)
def test_the_out_file_holds_the_same_bytes_as_stdout(
    module_in_cwd: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = module_in_cwd / "schema.graphql"
    text = printed(capsys, "writing")

    code = main([f"{MODULE}:writing", "--out", str(out)])

    assert code == 0, "a kit exits 0"
    assert out.read_bytes() == text.encode(), "two runs give the same bytes, to the file too"
    assert capsys.readouterr().out == "", "nothing on stdout with --out"


@pytest.mark.spec("rp-graphql-surface", COMMAND, "a service that does not import")
@pytest.mark.parametrize(
    ("target", "line_part", "installed"),
    [
        ("nomodule:kit", "cannot import nomodule: ", True),
        (f"{UNREACHABLE}:kit", "store unreachable at start-up", True),
        (f"{MODULE}:missing", "has no attribute missing", True),
        (f"{MODULE}:value", "is not a service kit", True),
        (f"{MODULE}:read_only", "rdf-persistence[graphql]", False),
        (f"{NAMES}:kit", "set `rp_graphql_name` on it", True),
    ],
    ids=["no-module", "raises-at-import", "no-attribute", "not-a-kit", "no-extra", "bad-names"],
)
def test_a_failure_exits_1_with_one_line_and_writes_no_file(
    module_in_cwd: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    target: str,
    line_part: str,
    installed: bool,
) -> None:
    if not installed:
        monkeypatch.setitem(sys.modules, "graphql", None)  # ``import graphql`` now fails
    out = module_in_cwd / "schema.graphql"

    code = main([target, "--out", str(out)])

    captured = capsys.readouterr()
    assert code == 1, "a failure exits 1"
    assert captured.out == "", "nothing is written to stdout"
    assert captured.err.startswith("rp-graphql-schema: "), "the line is prefixed with the tool name"
    assert line_part in captured.err, "the line names the cause"
    assert len(captured.err.splitlines()) == 1, "one line"
    assert not out.exists(), "no file is written"


@pytest.mark.spec("rp-graphql-surface", COMMAND)
@pytest.mark.parametrize("argv", [["mod"], []], ids=["no-colon", "no-target"])
def test_a_usage_error_exits_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        main(argv)

    assert raised.value.code == 2, "a usage error exits 2"
