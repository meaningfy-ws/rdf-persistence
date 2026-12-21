"""The writing steps: where a target's Python, TypeScript, diagrams and docs go, and what is staged there."""

import os
from pathlib import Path, PurePosixPath

from rdf_persistence_generation.config import WORKFLOWS_FOLDER
from rdf_persistence_generation.extensions import mermaid
from rdf_persistence_generation.extensions.typescript.files import (
    REACT_MODULE,
    SERVICE_MODULE,
    client_file,
    fake_file,
    react_files,
)
from rdf_persistence_generation.extensions.typescript.render import render as typescript_render
from rdf_persistence_generation.pipeline import Run, render_step, schema_faults, stage


def python_folder(run: Run) -> Path:
    return run.python_dir


def components_folder(run: Run) -> Path | None:
    return run.python_dir if run.target.openapi else None


def _typescript_folder(run: Run) -> Path | None:
    return Path(run.target.typescript) if run.target.typescript else None


def _typescript_owners(run: Run) -> dict[str, Path]:
    """The folder of each other target of the project that writes TypeScript, by its package (PD-1).

    The owners are the other targets of this run, so a run made from flags alone has none: every
    module is copied.
    """
    return {
        target.package: Path(target.typescript)
        for target in run.targets
        if target.typescript and target.package != run.target.package
    }


def _toolkit_folder(run: Run) -> Path | None:
    """The folder of the project's one owner of the toolkit's TypeScript modules (PD-4).

    ``None`` when fewer than two targets write TypeScript, and when a ``Run`` built by hand holds
    no owner or several: then every target copies the modules. The configuration reader refuses
    such a table before any step runs, so a step never raises here.
    """
    writers = [target for target in run.targets if target.typescript]
    owners = [target for target in writers if target.toolkit_typescript]
    if len(writers) == 1 or len(owners) != 1:  # no writer: no owner either
        return None
    return Path(str(owners[0].typescript))


def _client_folder(run: Run, typescript: Path) -> Path:
    """The folder ``typescript-client`` names, else the TypeScript folder (client-for-servers D-3)."""
    key = run.target.typescript_client
    return Path(key) if isinstance(key, str) else typescript


def _service_path(typescript: Path, importer: Path) -> str:
    """The import path of ``rp_service`` from the folder ``importer``: ``./rp_service`` when it is the same."""
    relative = PurePosixPath(os.path.relpath(typescript, importer)) / SERVICE_MODULE
    return relative.as_posix() if relative.parts[0] == os.pardir else f"./{relative.as_posix()}"


def write_typescript(run: Run) -> None:
    """Stage the TypeScript types, importing the modules another target of the project writes (PD-2)."""
    folder = _typescript_folder(run)
    if folder is None:
        return
    with schema_faults():
        files = typescript_render(
            run.schema_path,
            folder=folder,
            owners=_typescript_owners(run),
            toolkit=_toolkit_folder(run),
            owns_toolkit=bool(run.target.toolkit_typescript),
        )
    stage(run, folder, files)
    if run.target.typescript_client:
        client = _client_folder(run, folder)
        stage(run, client, [client_file(_service_path(folder, client)), fake_file()])
        if run.target.react_layer:
            layer = client / REACT_MODULE
            stage(run, layer, react_files(_service_path(folder, layer)))


def diagrams_folder(run: Run) -> Path | None:
    return Path(run.target.diagrams) if run.target.diagrams else None


def docs_folder(run: Run) -> Path | None:
    return Path(run.target.docs) if run.target.docs else None


_MODULE_DIAGRAMS = render_step("diagrams", mermaid.render, diagrams_folder)


def write_diagrams(run: Run) -> None:
    """The module diagrams, then the workflow state diagrams under ``workflows/`` beside them (D-7)."""
    _MODULE_DIAGRAMS.run(run)
    folder = diagrams_folder(run)
    if folder is not None:
        stage(run, folder / WORKFLOWS_FOLDER, mermaid.workflow_files(run.view))
