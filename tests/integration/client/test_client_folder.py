"""The client in a folder of its own compiles with ``openapi-fetch`` (client-for-servers D-3, TC-1.2g).

Needs Node 20 and ``make client-deps``; ``make test-client`` runs this folder.
"""

import json
import subprocess
from pathlib import Path

import pytest

from tests.generator.integration.generated_project import EXAMPLE_1_CLIENT, example_1_project

CLIENT = Path(__file__).parents[3] / "tests" / "client"
TIMEOUT = 110  # seconds, one tsc call, under the 120 s test timeout


@pytest.mark.spec(
    "rp-typescript-client",
    "The client is written to the folder its entry names",
    "the client in its folder compiles",
)
def test_the_client_in_its_folder_compiles_strictly(tmp_path: Path) -> None:  # TC-1.2g
    project = example_1_project(tmp_path / "library")
    config = tmp_path / "tsconfig.json"
    config.write_text(
        json.dumps(
            {
                "compilerOptions": {
                    "strict": True,
                    "noEmit": True,
                    "target": "ES2022",
                    "module": "ES2022",
                    "moduleResolution": "Bundler",
                    "lib": ["ES2022", "DOM"],
                    "types": [],
                    "paths": {"openapi-fetch": [str(CLIENT / "node_modules" / "openapi-fetch")]},
                },
                "files": [
                    str(project / EXAMPLE_1_CLIENT / name)
                    for name in ("rp_client.ts", "rp_client_fake.ts")  # TC-2.1g
                ],
            }
        ),
        encoding="utf-8",
    )
    try:
        done = subprocess.run(
            ["npx", "--prefix", str(CLIENT), "tsc", "-p", str(config)],
            capture_output=True,
            text=True,
            check=False,
            timeout=TIMEOUT,
        )
    except FileNotFoundError:
        pytest.fail("npx is not on PATH: install Node 20 or later to run the client tests")
    assert done.returncode == 0, f"tsc failed:\n{done.stdout}{done.stderr}"
