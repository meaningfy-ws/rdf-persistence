"""The changed-tests classifier keeps its own copy of the manifest file name (test-time-cuts PD-1).

It lives in the generator's pyramid because the library's tests do not import the generator
(``TOOL_USERS`` of ``tests/unit/tooling/test_library_tests_stay_apart.py``).
"""

import pytest

from rdf_persistence_generation.manifest import MANIFEST_NAME
from tests import changed

pytestmark = pytest.mark.spec(none="tooling")


def test_the_manifest_name_of_the_classifier_is_the_generators():
    assert changed.MANIFEST_NAME == MANIFEST_NAME, "one file name, two modules"
