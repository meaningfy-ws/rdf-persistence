"""In-memory fakes of the file store and the identity provider, with failure injection."""

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import BinaryIO

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import AccountSummary
from rdf_persistence.core.domain.exceptions import Conflict, NotFound, TenantGone
from rdf_persistence.files.domain.blob_keys import checked_blob_key
from rdf_persistence.files.domain.generated.rp_files import BlobEntry
from rdf_persistence.persistence.services.session_scope import Clock, utc_now
from rdf_persistence.testkit.fake_instruments import Instrumented


class FakeFileStore(Instrumented):
    """A ``FileStore`` in memory, with the same failure injection as ``FakeStore``."""

    OPERATIONS = frozenset(
        {
            "create_bucket",
            "delete_bucket",
            "list_buckets",
            "put",
            "get",
            "write_from",
            "read_into",
            "delete",
            "list_blobs",
        }
    )

    def __init__(self, clock: Clock = utc_now) -> None:
        super().__init__()
        self._clock = clock
        self._buckets: dict[str, dict[str, bytes]] = {}
        self._modified: dict[tuple[str, str], datetime] = {}

    def _bucket(self, name: str) -> dict[str, bytes]:
        if name not in self._buckets:
            raise TenantGone(f"no bucket {name}")
        return self._buckets[name]

    async def create_bucket(self, name: str) -> None:
        self._enter("create_bucket", name)
        if name in self._buckets:
            raise Conflict(f"bucket {name} exists")
        self._buckets[name] = {}

    async def delete_bucket(self, name: str) -> None:
        self._enter("delete_bucket", name)
        if name not in self._buckets:
            raise NotFound(f"no bucket {name}")
        del self._buckets[name]

    async def list_buckets(self, prefix: str) -> list[str]:
        self._enter("list_buckets", prefix)
        return sorted(name for name in self._buckets if name.startswith(prefix))

    async def put(self, bucket: str, key: str, data: bytes) -> None:
        self._enter("put", f"{bucket}/{key}")
        checked_blob_key(key)  # refuses as the S3 adapter does
        self._bucket(bucket)[key] = data
        self._modified[bucket, key] = self._clock()

    async def list_blobs(self, bucket: str) -> list[BlobEntry]:
        self._enter("list_blobs", bucket)
        return [
            BlobEntry(file_key=key, modified=self._modified[bucket, key])
            for key in sorted(self._bucket(bucket))
        ]

    async def get(self, bucket: str, key: str) -> bytes:
        self._enter("get", f"{bucket}/{key}")
        blobs = self._bucket(bucket)
        if key not in blobs:
            raise NotFound(f"no blob {key} in {bucket}")
        return blobs[key]

    async def write_from(self, bucket: str, key: str, source: BinaryIO) -> None:
        self._enter("write_from", f"{bucket}/{key}")
        checked_blob_key(key)
        self._bucket(bucket)[key] = source.read()
        self._modified[bucket, key] = self._clock()

    async def read_into(self, bucket: str, key: str, sink: BinaryIO) -> None:
        self._enter("read_into", f"{bucket}/{key}")
        blobs = self._bucket(bucket)
        if key not in blobs:
            raise NotFound(f"no blob {key} in {bucket}")
        sink.write(blobs[key])

    async def delete(self, bucket: str, key: str) -> None:
        self._enter("delete", f"{bucket}/{key}")
        self._bucket(bucket).pop(key, None)


class FakeIdentity(Instrumented):
    """An ``Identity`` over accounts in memory, with the same failure injection as ``FakeStore``.

    It keeps its own copy of each account, and hands out copies. Its accounts are those of one
    organisation: any other id is ``NotFound``, as Zitadel answers for an account of another
    organisation. Given ``roles``, it knows only those, as a project does: granting another is
    ``NotFound``. Without them, it accepts any role. An account whose last role is removed has none
    (``None``), as Zitadel reports it. The ``identity_conformance`` suite pins this.
    """

    OPERATIONS = frozenset(
        {
            "display_names",
            "find_by_email",
            "list_accounts",
            "disable",
            "enable",
            "grant_global_role",
            "remove_global_role",
        }
    )

    def __init__(
        self,
        accounts: Iterable[AccountSummary] = (),
        *,
        roles: Iterable[str] | None = None,
        names: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__()
        self._roles = None if roles is None else frozenset(roles)
        self._names = dict(names or {})
        self._accounts = {a.account_id: a.model_copy(deep=True) for a in accounts}

    def _account(self, account_id: str) -> AccountSummary:
        if account_id not in self._accounts:
            raise NotFound("no such account")
        return self._accounts[account_id]

    async def display_names(self, account_ids: Sequence[str]) -> dict[str, str]:
        self._enter("display_names", ",".join(account_ids))
        known = self._accounts.keys() & self._names.keys()
        return {a: self._names[a] for a in account_ids if a in known}

    async def find_by_email(self, email: str) -> AccountSummary:
        self._enter("find_by_email", email)
        for account in self._accounts.values():
            if account.email == email:
                return account.model_copy(deep=True)
        raise NotFound("no account with that email")

    async def list_accounts(self) -> list[AccountSummary]:
        self._enter("list_accounts", "")
        return [a.model_copy(deep=True) for a in self._accounts.values()]

    async def disable(self, account_id: str) -> None:
        self._enter("disable", account_id)
        self._account(account_id).active = False

    async def enable(self, account_id: str) -> None:
        self._enter("enable", account_id)
        self._account(account_id).active = True

    async def grant_global_role(self, account_id: str, role: str) -> None:
        self._enter("grant_global_role", f"{account_id} {role}")
        account = self._account(account_id)
        if self._roles is not None and role not in self._roles:
            raise NotFound("the project has no such role")
        roles = account.global_roles or []
        if role not in roles:
            account.global_roles = [*roles, role]

    async def remove_global_role(self, account_id: str, role: str) -> None:
        self._enter("remove_global_role", f"{account_id} {role}")
        account = self._account(account_id)
        if account.global_roles:
            account.global_roles = [r for r in account.global_roles if r != role] or None
