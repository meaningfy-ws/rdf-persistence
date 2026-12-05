"""What the shims at the old test-control paths share (robustness-at-run-time D-7, DD-9).

``run_queue``, ``selection_data``, ``changed_tests`` and ``wide_run`` moved to the
``rdf_persistence_test_control`` package. Each old module is a shim that goes in the next minor release:
it enters ``moved(name)`` around its import of the new module, and calls ``run_as_main(name)`` when run
by name. No import of the new package is here: each shim names its own edge, which ``.importlinter`` ignores.
"""

import runpy
import sys
import warnings
from types import TracebackType

from rdf_persistence import __version__

DISTRIBUTION = "rdf-persistence-test-control"
PACKAGE = "rdf_persistence_test_control"
INSTALL_LINE = (
    f'uv add --dev "{DISTRIBUTION} @ '
    f'git+https://github.com/meaningfy-ws/rdf-persistence@v{__version__}#subdirectory=test-control"'
)


class moved:  # noqa: N801 - read as a keyword at the shim: ``with moved("run_queue"):``
    """Warn that the old path moved; turn a missing new distribution into an error that says how to install it."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __enter__(self) -> None:
        warnings.warn(
            f"rdf_persistence.testkit.{self.name} moved to {PACKAGE}.{self.name} "
            f"(distribution {DISTRIBUTION}); this path goes in the next minor release",
            FutureWarning,
            stacklevel=3,  # this frame, the shim, then whoever imports it
        )

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        if isinstance(error, ModuleNotFoundError) and (error.name or "").split(".")[0] == PACKAGE:
            message = (
                f"rdf_persistence.testkit.{self.name} needs the distribution {DISTRIBUTION}, which is not "
                f"installed. Install it with: {INSTALL_LINE}"
            )
            raise ModuleNotFoundError(message, name=PACKAGE) from error


def run_as_main(name: str) -> None:
    """Run the new module as ``__main__`` (its exit code is the shim's); it was imported once, so drop that entry."""
    module = f"{PACKAGE}.{name}"
    sys.modules.pop(module, None)
    runpy.run_module(module, run_name="__main__")
