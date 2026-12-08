"""The toy with the built web project beside its routes (react-layer D-10).

``/app/assets`` serves ``web/dist/assets``; every other path below ``/app/`` answers the page, so the
router of the app decides what a deep path shows. A test that needs another page serves it for its
own duration (``UiApp.serving``).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from tests.toy_service import ToyService

WEB_DIR = Path(__file__).parents[2] / "fixtures" / "library" / "web"
DIST = WEB_DIR / "dist"


@dataclass
class UiApp:
    """The running toy: its base URL, the service behind it and the page it answers below ``/app/``."""

    service: ToyService
    page: Path
    base_url: str = ""

    @contextmanager
    def serving(self, page: Path) -> Iterator[None]:
        """Answer ``page`` below ``/app/`` inside the block, the built page again after it."""
        built, self.page = self.page, page
        try:
            yield
        finally:
            self.page = built


def build_ui_app(holder: list[UiApp]) -> ToyService:
    """The toy with its page routes; run in the server's thread, it leaves the ``UiApp`` in ``holder``."""
    toy = ToyService()
    ui = UiApp(service=toy, page=DIST / "index.html")
    holder.append(ui)
    toy.app.mount("/app/assets", StaticFiles(directory=DIST / "assets", check_dir=False))

    @toy.app.get("/app/{rest:path}", include_in_schema=False)
    def page(rest: str) -> FileResponse:
        return FileResponse(ui.page)

    return toy
