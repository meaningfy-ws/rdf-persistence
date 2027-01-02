"""The developer trial (EPIC developer-trial-pilot).

Usage: python3 -I docs/tools/developer_trial/trial.py prepare|prove <release>

`prepare` builds the image `rp-developer-trial:<release>` from the GitHub release: its wheel, and
the pages built from its tag. It needs git, make, npm, Docker and the network.

`prove` shows with that image, at no cost, that the hidden checks decide rightly.
"""

import contextlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import uuid
from pathlib import Path
from typing import Any

REPOSITORY = "https://github.com/meaningfy-ws/rdf-persistence"
IMAGE = "rp-developer-trial"
DOCKERFILE = Path(__file__).resolve().with_name("Dockerfile")
PILOT = Path.home() / ".cache" / "agent-tmp" / "developer-trial"
RELEASE = re.compile(r"\d+\.\d+\.\d+")
USAGE = "usage: trial.py prepare|prove <release>"
APPS = DOCKERFILE.with_name("apps")
CHECK = DOCKERFILE.with_name("check.py")
START_FAILS_AT = {
    "1": "application starts",
    "2": "depot is stored",
    "3": "wrong caller's create is refused",
}
# Runs as the image's ordinary user, who must own the files. One `cp` per layer, because a single one
# refuses to replace a file it has just copied.
FILL = """
for layer in "$@"; do cp -r "/apps/$layer/." .; done
if [ -d models ]; then uv run rp-generate; fi
"""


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


def prove(release: str) -> None:
    """Each check passes on our solution, and fails on the start at the step that its task adds."""
    docker("version", capture_output=True)
    image = f"{IMAGE}:{release}"
    try:
        docker("image", "inspect", image, capture_output=True)
    except subprocess.CalledProcessError:
        sys.exit(f"trial: the image {image} is missing; `trial.py prepare {release}` builds it")
    for task, step in START_FAILS_AT.items():
        *start, _ = solution = [str(layer) for layer in range(int(task) + 1)]
        failed = failed_step(image, task, solution)
        if failed is not None:
            sys.exit(f"trial: task {task} fails on our solution at {failed}")
        print(f"task {task} passes on our solution", flush=True)
        # Layer 3 is layer 1's app.py with the rule added, so the start of task 3 lacks the rule only.
        failed = failed_step(image, task, start)
        if failed != step:
            found = "passes on the start" if failed is None else f"fails on the start at {failed}"
            sys.exit(f"trial: task {task} {found}, and should fail at {step}")
        print(f"task {task} fails on the start at {step}", flush=True)


def failed_step(image: str, task: str, layers: list[str]) -> str | None:
    """Check these layers in a new work volume: the step that failed, or ``None`` for done."""
    for layer in layers:
        if not (APPS / layer).is_dir():
            sys.exit(f"trial: the layer {APPS / layer} is missing")
    name = f"{IMAGE}-{uuid.uuid4().hex}"  # of the volume, and of the one container that runs on it
    run = ("run", "--rm", f"--name={name}", "--network=none", f"--mount=source={name},target=/work")
    docker("volume", "create", name, stdout=subprocess.DEVNULL)
    try:
        apps = f"--mount=type=bind,source={APPS},target=/apps,readonly"
        docker(*run, apps, image, "sh", "-ec", FILL, "fill", *layers, stdout=subprocess.DEVNULL)
        return verdict(
            task, (*run, f"--mount=type=bind,source={CHECK},target=/check.py,readonly", image)
        )
    finally:
        docker("rm", "--force", name, capture_output=True)
        docker("volume", "rm", "--force", name, stdout=subprocess.DEVNULL)


def verdict(task: str, run: tuple[str, ...]) -> str | None:
    """What the check says. An error of the check stops the proof: it is never a "no"."""
    check = ("timeout", "--signal=KILL", "5m", "python3", "/check.py", task)
    try:
        line = docker(*run, *check, stdout=subprocess.PIPE).stdout
    except subprocess.CalledProcessError as error:
        sys.exit(f"trial: the check of task {task} gave no verdict: exit code {error.returncode}")
    with contextlib.suppress(ValueError):
        match json.loads(line):
            case {"done": True, "failed_step": None}:
                return None
            case {"done": False, "failed_step": str(step)}:
                return step
    sys.exit(f"trial: the check of task {task} gave no verdict: {line!r}")


def main(argv: list[str]) -> None:
    try:
        match argv:
            case ["prepare", release] if RELEASE.fullmatch(release):
                prepare(release)
            case ["prove", release] if RELEASE.fullmatch(release):
                prove(release)
            case _:
                sys.exit(USAGE)
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"trial: {error}")


if __name__ == "__main__":
    main(sys.argv[1:])
