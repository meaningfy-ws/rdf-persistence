"""Run an example as its tutorial shows it (run by `make check-example`).

Usage: python3 -I docs/tools/check_example.py <example folder> [--against=tree|release]

Six steps, each in the example's own environment (toy-library-example D-2, docs-first-hour D-2):
sync, generate and check, the story compared with `try_it.expected` (UUIDs masked), a token signed
in one process, and the token accepted by the service in another. The first failing step prints
`check-example: <step>: <reason>` and the last lines of its stderr, and the run exits 1.

An example holding `web/package.json` gets a seventh step, `web`, after generate and check:
`npm ci`, `npm run gen` and `npm run typecheck` in `web/`; `npm` must be on the PATH.

Two modes, by the example's `rdf-persistence` source in `[tool.uv.sources]`:

- a path source (toy-library) runs in place with `--locked`; `--against=release` refuses it;
- a git-tag source (first-api) runs in a temporary copy without `--locked`: `--against=tree`
  (the default) rewrites the source to this checkout, `--against=release` keeps the tag.

`[tool.check-example]` in the example's pyproject names the `key_file` to delete and the
`token_check = { path, body, status }` request (a POST) that must answer `status`; without it,
`toy-key.pem` and `POST /libraries` with the toy's body, answering 201.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SOURCE_LINE = re.compile(r"^rdf-persistence\s*=\s*\{.*\}.*$", re.MULTILINE)
UUID_MASK = "<uuid>"
EXPECTED_FILE = "try_it.expected"
STDERR_LINES = 20
REPO_ROOT = Path(__file__).resolve().parents[2]
TREE = "tree"
RELEASE = "release"
MODES = (TREE, RELEASE)
GIT = "git"
NPM = "npm"
WEB_DIR = "web"
PACKAGE_JSON = "package.json"
WEB_COMMANDS = (("ci",), ("run", "gen"), ("run", "typecheck"))
USAGE = "usage: check_example.py <example folder> [--against=tree|release]"
AGAINST = "--against="
TOY_BODY = {"label": "Ghent", "root": {"description": "Books for all.", "city": "Ghent"}}


@dataclass(frozen=True)
class TokenCheck:
    """The POST that must accept the signed token."""

    path: str = "/libraries"
    body: dict | None = None
    status: int = 201


@dataclass(frozen=True)
class Example:
    key_file: str = "toy-key.pem"
    token_check: TokenCheck = TokenCheck()
    git_source: bool = False


# Run on stdin of `python - <token>` in the example; assumes `app.py` exposes `app`, the ASGI
# application with the service installed. `{path}` and `{body}` are filled from the request.
ACCEPTS_TOKEN = """\
import asyncio
import sys

import httpx
from app import app


async def main() -> None:
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://toy") as client:
            response = await client.post(
                {path},
                json={body},
                headers={{"Authorization": f"Bearer {{sys.argv[1]}}"}},
            )
    print(response.status_code)


asyncio.run(main())
"""


def accepts_token_program(check: TokenCheck) -> str:
    body = TOY_BODY if check.body is None else check.body
    return ACCEPTS_TOKEN.format(path=json.dumps(check.path), body=json.dumps(body))


class StepError(Exception):
    def __init__(self, step: str, reason: str, stderr: str = ""):
        super().__init__(reason)
        self.step = step
        self.reason = reason
        self.stderr = stderr


def masked(text: str) -> str:
    return UUID.sub(UUID_MASK, text)


def first_difference(expected: str, actual: str) -> str | None:
    want, got = masked(expected).splitlines(), masked(actual).splitlines()
    for number in range(1, max(len(want), len(got)) + 1):
        left = want[number - 1] if number <= len(want) else None
        right = got[number - 1] if number <= len(got) else None
        if left != right:
            wanted = "nothing" if left is None else repr(left)
            found = "nothing" if right is None else repr(right)
            return f"line {number}: expected {wanted}, got {found}"
    return None


def execute(workdir: Path, *cmd: str, stdin: str | None = None):
    return subprocess.run(
        list(cmd), cwd=workdir, input=stdin, capture_output=True, text=True, check=False
    )


def require(step: str, result, reason: str, *, with_stdout: bool = False) -> None:
    if result.returncode != 0:
        output = result.stdout + "\n" + result.stderr if with_stdout else result.stderr
        raise StepError(step, reason, output)


def load_example(folder: Path) -> Example:
    """Read the example's pyproject (a TOML boundary); none means the toy's defaults."""
    pyproject = folder / "pyproject.toml"
    if not pyproject.exists():
        return Example()
    tool = tomllib.loads(pyproject.read_text()).get("tool", {})
    source = tool.get("uv", {}).get("sources", {}).get("rdf-persistence", {})
    configured = tool.get("check-example", {})
    return Example(
        key_file=configured.get("key_file", Example.key_file),
        token_check=TokenCheck(**configured.get("token_check", {})),
        git_source=GIT in source,
    )


def point_source_at_checkout(workdir: Path) -> None:
    pyproject = workdir / "pyproject.toml"
    local = f'rdf-persistence = {{ path = "{REPO_ROOT}", editable = true }}'
    text, replaced = SOURCE_LINE.subn(lambda _: local, pyproject.read_text())
    if replaced != 1:
        raise StepError(
            "tree mode",
            "needs a single-line `rdf-persistence = { ... }` source in [tool.uv.sources]"
            f" (found {replaced})",
        )
    pyproject.write_text(text)


def run_steps(workdir: Path, example: Example) -> None:
    key = workdir / example.key_file
    locked = () if example.git_source else ("--locked",)

    result = execute(workdir, "uv", "sync", *locked)
    require("uv sync", result, "the lock is stale or missing; run make lock")

    key.unlink(missing_ok=True)

    uv = ("uv", "run", *locked)
    for args in ((), ("--check",)):
        result = execute(workdir, *uv, "rp-generate", *args)
        require("rp-generate " + " ".join(args), result, f"exit {result.returncode}")

    if (workdir / WEB_DIR / PACKAGE_JSON).exists():
        for npm_args in WEB_COMMANDS:
            result = execute(workdir / WEB_DIR, NPM, *npm_args)
            reason = f"npm {' '.join(npm_args)}: exit {result.returncode}"
            require("web", result, reason, with_stdout=True)

    result = execute(workdir, *uv, "python", "try_it.py")
    difference = first_difference((workdir / EXPECTED_FILE).read_text(), result.stdout)
    if difference:
        raise StepError("try_it.py", difference, result.stderr)
    require("try_it.py", result, f"exit {result.returncode}")

    key.unlink(missing_ok=True)
    result = execute(workdir, *uv, "python", "sign_token.py", "ada")
    token = result.stdout.strip()
    require("sign_token.py", result, f"exit {result.returncode}")
    if not token:
        raise StepError("sign_token.py", "printed no token", result.stderr)

    check = example.token_check
    result = execute(workdir, *uv, "python", "-", token, stdin=accepts_token_program(check))
    status = result.stdout.strip()
    if result.returncode != 0 or status != str(check.status):
        reason = (
            f"POST {check.path} with the signed token answered {status or 'nothing'}, "
            f"not {check.status}"
        )
        raise StepError("app.py", reason, result.stderr)


def run_example(folder: Path, mode: str) -> None:
    example = load_example(folder)
    if (folder / WEB_DIR / PACKAGE_JSON).exists() and shutil.which(NPM) is None:
        raise StepError("web", "npm not found")
    if not example.git_source:
        if mode == RELEASE:
            raise StepError(AGAINST + mode, "release mode needs a git-tag source")
        run_steps(folder, example)
        return
    with tempfile.TemporaryDirectory() as temporary:
        workdir = Path(temporary) / folder.resolve().name
        shutil.copytree(folder, workdir, ignore=shutil.ignore_patterns(".venv", "node_modules"))
        if mode == TREE:
            point_source_at_checkout(workdir)
        run_steps(workdir, example)


def parse(argv: list[str]) -> tuple[Path, str] | None:
    folders = [arg for arg in argv[1:] if not arg.startswith("--")]
    flags = [arg for arg in argv[1:] if arg.startswith("--")]
    modes = [flag.removeprefix(AGAINST) for flag in flags if flag.startswith(AGAINST)]
    if len(folders) != 1 or len(modes) != len(flags) or len(modes) > 1:
        return None
    mode = modes[0] if modes else TREE
    return (Path(folders[0]), mode) if mode in MODES else None


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None:
        print(USAGE)
        return 2
    try:
        run_example(*parsed)
    except StepError as failure:
        print(f"check-example: {failure.step}: {failure.reason}")
        tail = failure.stderr.splitlines()[-STDERR_LINES:]
        if tail:
            print("\n".join(tail))
        return 1
    print("check-example: passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
