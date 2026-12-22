"""Fixtures of the tenancy tests: Fuseki, a file store from a parametrised fixture, and a prefix per test.

The file store is the fake or Garage; the tests that read or write files run against both unchanged, the others
carry ``FAKE_FILES_ONLY`` (``file_stores.py``). Each test gets its own prefix, so the system database and the tenant databases
of one test never meet another's, and everything it made is dropped afterwards.
"""

from collections.abc import AsyncIterator

import pytest

from rdf_persistence.api import ToolkitSettings
from rdf_persistence.files.adapters.s3 import S3FileStore
from rdf_persistence.files.services.files import FileStore
from rdf_persistence.iris.services.generated.rp_iris_services import ServiceSettings
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.testkit import FakeFileStore
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.integration.tenancy.file_stores import FILE_STORES, GARAGE
from tests.toy import SETTINGS, toy_mapper, toy_rules
from tests.toy_service import drop_buckets, drop_databases, unique_prefix


@pytest.fixture(params=FILE_STORES)
def files(request: pytest.FixtureRequest, toolkit: ToolkitSettings) -> FileStore:
    if request.param == GARAGE:
        server = request.getfixturevalue("garage")
        return S3FileStore(
            server.endpoint, server.key_id, server.secret, server.region, http=toolkit.http
        )
    return FakeFileStore()


@pytest.fixture
def settings() -> ServiceSettings:
    return SETTINGS.model_copy(update={"prefix": unique_prefix()})


@pytest.fixture
async def tenancy(store, files, settings) -> AsyncIterator[Tenancy]:
    made = Tenancy(
        store,
        files,
        settings,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
    )
    await made.ensure_system_database()
    yield made
    await drop_databases(store, settings.prefix)
    await drop_buckets(files, settings.prefix)
