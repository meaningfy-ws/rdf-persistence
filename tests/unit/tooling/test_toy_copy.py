"""A test's copy of the toy library leaves out the web folder's ``node_modules`` (react-layer DD-4).

``make typecheck-web`` installs about 150 MB there; a copy per test filled ``/tmp``.
"""

import shutil
from pathlib import Path

import pytest

from tests.toy_copy import toy_ignore

pytestmark = pytest.mark.spec("rp-developer-checks", confidence="medium")


def test_a_copy_of_the_toy_drops_node_modules_and_keeps_the_rest_of_web(tmp_path: Path) -> None:
    source = tmp_path / "toy"
    (source / "web" / "node_modules").mkdir(parents=True)
    (source / "web" / "node_modules" / "x").write_text("installed")
    (source / "web" / "package.json").write_text("{}")
    (source / "generated").mkdir()

    shutil.copytree(source, tmp_path / "copy", ignore=toy_ignore("generated"))

    copy = tmp_path / "copy"
    assert not (copy / "web" / "node_modules").exists(), "node_modules is not copied"
    assert (copy / "web" / "package.json").is_file(), "the rest of web is kept"
    assert not (copy / "generated").exists(), "the caller's own names are still ignored"
