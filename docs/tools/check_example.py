"""Run the toy-library example as its tutorial shows it (run by `make check-example`).

Usage: python3 -I docs/tools/check_example.py examples/toy-library

Six steps, each in the example's own environment (toy-library-example D-2): sync, generate and
check, the story compared with `try_it.expected` (UUIDs masked), a token signed in one process,
and the token accepted by the service in another. The first failing step prints
`check-example: <step>: <reason>` and the last lines of its stderr, and the run exits 1.
"""

import re
import subprocess
import sys
from pathlib import Path

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
UUID_MASK = "<uuid>"
KEY_FILE = "toy-key.pem"
EXPECTED_FILE = "try_it.expected"
STDERR_LINES = 20
CREATED = "201"
ARGV_LENGTH = 2  # the script and the example folder

# Run on stdin of `python - <token>` in the example; assumes `app.py` exposes `app`, the ASGI
# application with the service installed, and that `POST /libraries` takes the tutorial's body.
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
                "/libraries",
                json={"label": "Ghent", "root": {"description": "Books for all.", "city": "Ghent"}},
                headers={"Authorization": f"Bearer {sys.argv[1]}"},
            )
    print(response.status_code)


asyncio.run(main())
"""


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


def execute(example: Path, *cmd: str, stdin: str | None = None):
    return subprocess.run(
        list(cmd), cwd=example, input=stdin, capture_output=True, text=True, check=False
    )


def require(step: str, result, reason: str) -> None:
    if result.returncode != 0:
        raise StepError(step, reason, result.stderr)


def run_steps(example: Path) -> None:
    key = example / KEY_FILE
    uv = ("uv", "run", "--locked")

    result = execute(example, "uv", "sync", "--locked")
    require("uv sync", result, "the lock is stale or missing; run make lock")

    key.unlink(missing_ok=True)

    for args in ((), ("--check",)):
        result = execute(example, *uv, "rp-generate", *args)
        require("rp-generate " + " ".join(args), result, f"exit {result.returncode}")

    result = execute(example, *uv, "python", "try_it.py")
    difference = first_difference((example / EXPECTED_FILE).read_text(), result.stdout)
    if difference:
        raise StepError("try_it.py", difference, result.stderr)
    require("try_it.py", result, f"exit {result.returncode}")

    key.unlink(missing_ok=True)
    result = execute(example, *uv, "python", "sign_token.py", "ada")
    token = result.stdout.strip()
    require("sign_token.py", result, f"exit {result.returncode}")
    if not token:
        raise StepError("sign_token.py", "printed no token", result.stderr)

    result = execute(example, *uv, "python", "-", token, stdin=ACCEPTS_TOKEN)
    status = result.stdout.strip()
    if result.returncode != 0 or status != CREATED:
        reason = (
            f"POST /libraries with the signed token answered {status or 'nothing'}, not {CREATED}"
        )
        raise StepError("app.py", reason, result.stderr)


def main(argv: list[str]) -> int:
    if len(argv) != ARGV_LENGTH:
        print("usage: check_example.py <example folder>")
        return 2
    try:
        run_steps(Path(argv[1]))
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
