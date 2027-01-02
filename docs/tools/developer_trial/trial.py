"""The developer trial (EPIC developer-trial-pilot).

Usage: python3 -I docs/tools/developer_trial/trial.py prepare <release>

`prepare` builds the image `rp-developer-trial:<release>` from the GitHub release: its wheel, and
the pages built from its tag. It needs git, make, npm, Docker and the network.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

REPOSITORY = "https://github.com/meaningfy-ws/rdf-persistence"
IMAGE = "rp-developer-trial"
DOCKERFILE = Path(__file__).resolve().with_name("Dockerfile")
PILOT = Path.home() / ".cache" / "agent-tmp" / "developer-trial"
RELEASE = re.compile(r"\d+\.\d+\.\d+")
USAGE = "usage: trial.py prepare <release>"


def docker(*args: str, **options: Any) -> subprocess.CompletedProcess[str]:
    """Every Docker call of the trial goes through here, so that a test can replace it."""
    return subprocess.run(["docker", *args], check=True, text=True, **options)


def prepare(release: str) -> None:
    # Fails at once when Docker is not running, before anything is downloaded.
    docker("version", capture_output=True)
    PILOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="build-", dir=PILOT) as folder:
        clone, context = Path(folder, "clone"), Path(folder, "context")
        tag = f"v{release}"
        subprocess.run(
            ["git", "clone", "--quiet", "--depth=1", f"--branch={tag}", REPOSITORY, str(clone)],
            check=True,
        )
        subprocess.run(["npm", "--prefix", str(clone / "docs"), "ci"], check=True)
        subprocess.run(["make", "-C", str(clone), "build-docs"], check=True)
        shutil.copytree(clone / "docs" / "build" / "site", context / "site")
        wheel = f"rdf_persistence-{release}-py3-none-any.whl"
        (context / "wheel").mkdir()
        urllib.request.urlretrieve(
            f"{REPOSITORY}/releases/download/{tag}/{wheel}", context / "wheel" / wheel
        )
        docker("build", f"--file={DOCKERFILE}", f"--tag={IMAGE}:{release}", str(context))


def main(argv: list[str]) -> None:
    try:
        match argv:
            case ["prepare", release] if RELEASE.fullmatch(release):
                prepare(release)
            case _:
                sys.exit(USAGE)
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"trial: {error}")


if __name__ == "__main__":
    main(sys.argv[1:])
