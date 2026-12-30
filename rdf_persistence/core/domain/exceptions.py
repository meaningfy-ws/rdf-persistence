"""The errors the toolkit raises; entrypoints map them to problems."""

# ruff: noqa: N818 -- the names are the public vocabulary of the spec: DatabaseGone, Conflict, ...


class PersistenceError(Exception):
    """Base of every error this toolkit raises on purpose."""


class StoreUnavailable(PersistenceError):
    """The triple store or the file store cannot be reached, or answered with a server error."""


class CommitUnconfirmed(StoreUnavailable):
    """The update request of a commit was sent and the store did not confirm it, so the change may be stored."""


class DatabaseGone(PersistenceError):
    """The dataset a request names does not exist (it was dropped, or never created)."""


class TenantGone(PersistenceError):
    """The bucket a file operation names does not exist: the tenant was deleted, or never created."""


class NotFound(PersistenceError):
    """The named thing does not exist."""


class Forbidden(PersistenceError):
    """The caller may see the thing but is not allowed the action (403)."""


class Conflict(PersistenceError):
    """The write lost a race, or the thing to create already exists, or the changes of one commit
    contradict each other (nothing is sent; a retry of the same commit fails the same way).

    ``iris`` are the root IRIs found conflicting, sorted; empty when the writer lost a race with no
    culprit left to name. A diagnosis read after the refusal, so it can itself race (PD-7).
    """

    def __init__(self, *args: object, iris: tuple[str, ...] = ()) -> None:
        super().__init__(*args)
        self.iris = tuple(iris)


class KeyConflict(Conflict):
    """A commit claims a value of a unique key that another aggregate of the tenant holds.

    ``iris`` are the roots of the commit whose claim clashed and ``keys`` the names of the keys,
    both sorted; never the holder's IRI, which the caller may not see. When it comes from the
    store it is a diagnosis, as ``Conflict.iris`` is: read after the refusal, it can race, so it
    says what another aggregate held at the read, not why the commit was refused. A clash between
    two changes of one commit is exact. A subclass, so code that catches ``Conflict`` catches it.
    """

    def __init__(
        self, *args: object, iris: tuple[str, ...] = (), keys: tuple[str, ...] = ()
    ) -> None:
        super().__init__(*args, iris=iris)
        self.keys = tuple(keys)


class PrefixTaken(KeyConflict):
    """A tenant already declares the prefix name that a declaration sends (tenant-prefix-registry D-4).

    The prefix registry's service raises it when a second declaration claims a ``prefix_name`` the
    tenant holds. ``prefix_name`` is the value sent and ``field`` is always ``"prefix_name"``; never
    the holder's IRI, which the caller may not see. A ``KeyConflict``, so code that catches it or
    ``Conflict`` catches this.
    """

    def __init__(
        self, prefix_name: str, *, iris: tuple[str, ...] = (), keys: tuple[str, ...] = ()
    ) -> None:
        super().__init__(
            f"the tenant already declares the prefix '{prefix_name}'", iris=iris, keys=keys
        )
        self.prefix_name = prefix_name
        self.field = "prefix_name"


class Refused(Conflict):
    """A delete rule of the application refuses the removal of a root (aggregate-guards D-12).

    Its message is the rule author's own text, so the generic route sends it as the problem's
    ``detail``, unlike the text of any other ``Conflict``. A subclass, so code that catches
    ``Conflict`` catches it; it must not be retried as one: the same removal fails until the
    rule's condition changes.
    """


class RuleRefusal(PersistenceError):
    """A write rule of the application refuses a write with a problem of its own (consumer-write-rules PD-5).

    ``problem`` is the problem the rule built, an instance of a class the service registered as a
    refusal; the domain does not import ``Problem``, so the entrypoint checks it. The text is the
    problem's ``detail``, else its ``title``, else its class name. Not a ``Conflict``: code that
    retries on a ``Conflict`` would retry a 422.
    """

    def __init__(self, problem: object) -> None:
        text = getattr(problem, "detail", None) or getattr(problem, "title", None)
        super().__init__(text if isinstance(text, str) and text else type(problem).__name__)
        self.problem = problem


class InUse(Conflict):
    """A removal is refused because an aggregate of the tenant still refers to a root it removes.

    ``iris`` are the refused roots found referenced, sorted. ``referrers`` are the
    ``(referrer IRI, class name, slot name)`` triples of the first refused root, sorted: the same
    strings as the generated ``Referrer``, held as tuples because ``domain`` cannot import a
    services model. ``more_count`` is the number of readable referrer aggregates the cap left out
    and ``hidden_count`` the number of referrer aggregates the caller may not read, never named.
    Except for the exact case of a referrer added in the same commit (PD-5), it is a diagnosis
    read after the refusal, so it can race: it says what referred to the root at the read, not
    why the removal was refused. A ``Conflict`` subclass, so code that catches ``Conflict`` catches
    it, but it must not be retried as one: the same removal fails until the referrers are gone
    (error matrix, row 15).

    ``filtered`` is true when a ``readable`` callable judged the referrers, so the named ones are
    those the caller may read. An unfiltered error names every referrer, which suits an in-process
    caller but must not reach a caller by name: the HTTP handler answers it with counts only.
    """

    def __init__(
        self,
        *args: object,
        iris: tuple[str, ...] = (),
        referrers: tuple[tuple[str, str, str], ...] = (),
        more_count: int = 0,
        hidden_count: int = 0,
        filtered: bool = False,
    ) -> None:
        super().__init__(*args, iris=tuple(sorted(iris)))
        self.referrers = tuple(sorted(referrers))
        self.more_count = more_count
        self.hidden_count = hidden_count
        self.filtered = filtered


class CommitTooLarge(PersistenceError):
    """A unit of work holds more roots than its ``max_roots``; commit fewer, or in batches."""


class BadQuery(PersistenceError):
    """The store refused the SPARQL text as malformed."""


class QueryRefused(BadQuery):
    """A client's SPARQL query is outside what the service runs, or passed a limit; the message says which."""


class InvalidGraph(PersistenceError):
    """A file of RDF does not parse; the message is the parser's."""


class InvalidIri(PersistenceError, ValueError):
    """A value breaks an IRI, path-segment or resource-name rule of the toolkit (``domain.layout``, ``services.iris``)."""


class IriPolicyChanged(PersistenceError):
    """The configured IRI policy differs from the one the deployment's data follows; the service does not start."""


class SparqlError(PersistenceError, ValueError):
    """A value cannot become a SPARQL term, or a template and its terms do not match."""


class InvalidToken(PersistenceError):
    """An access token is missing, expired, malformed, signed by an unknown key, or for another issuer or audience."""


class IdentityUnavailable(PersistenceError):
    """The identity provider's keys or management API cannot be reached, or answered with a server error."""


class IdentityNotWired(PersistenceError):
    """An identity method was called on a kit built without an identity: a fault of the service's wiring, never of the request.
    The message names the method."""


class InvalidRoleDefinition(PersistenceError, ValueError):
    """A file of role definitions cannot be read or holds an entry that is not a role definition."""


class InvalidWorkflow(PersistenceError, ValueError):
    """A workflow file cannot be read, is not a workflow, or contradicts itself, the role definitions or the schema."""


class InvalidMigration(PersistenceError, ValueError):
    """A migration file cannot be read, is not a migration, or holds a step that is a draft or fails the checks."""


class MigrationFailed(PersistenceError):
    """The system or application database could not be migrated at start-up: the store refused or
    timed out, the stamp read back is behind, or the stamp is unknown to the chain (PD-11).
    The message names the database, the migration and the cause; ``schema`` (the schema id),
    ``migration`` (a migration's name, or empty) and ``cause`` hold the rest apart, for the log."""

    def __init__(
        self, *args: object, schema: str = "", migration: str = "", cause: str = ""
    ) -> None:
        super().__init__(*args)
        self.schema = schema
        self.migration = migration
        self.cause = cause


class TenantBehind(PersistenceError):
    """A request reached a tenant whose migration failed at start-up and that is set aside (PD-11).
    The message names the tenant, for the log; the caller is told only that the tenant is behind."""


class StoreNotWired(PersistenceError, ValueError):
    """A tenant's record names a store that the service does not wire."""


class UnknownRole(PersistenceError, ValueError):
    """A grant names a role that no tenant-level or aggregate-level role definition defines."""


class InvalidGrant(PersistenceError, ValueError):
    """A grant or prohibition targets something that is not the tenant or the graph of one of its aggregates, or names an assignee that is not an IRI."""


class InvalidBody(PersistenceError):
    """A request body is not a valid representation for its route: it fails the shape, names an IRI the
    client may not choose, or describes another aggregate than the one in the path."""


class InvalidPrefixDeclaration(InvalidBody):
    """A prefix declaration fails its rules (tenant-prefix-registry D-4).

    The prefix registry's service raises it for a ``prefix_name`` or a ``namespace_iri`` that breaks
    a rule of the declaration. The message is the ``detail``; ``field`` names the offender,
    ``"prefix_name"`` or ``"namespace_iri"``.
    """

    def __init__(self, detail: str, *, field: str) -> None:
        super().__init__(detail)
        self.field = field


class NotAcceptable(PersistenceError):
    """The request's ``Accept`` names no representation the service produces."""


class UnsupportedMediaType(PersistenceError):
    """The request's ``Content-Type`` is not one the route accepts."""


class PreconditionRequired(PersistenceError):
    """An update or a delete came without the ``If-Match`` header that names the version it expects."""


class PayloadTooLarge(PersistenceError):
    """A request body is larger than the service takes: too many bytes, or too many nodes."""


class StoredDataInvalid(PersistenceError):
    """What the store holds cannot be decoded: a fault of the service or its data, never of the request."""


class MessageLimitExceeded(PersistenceError):
    """A message bus started or published more messages in one chain than its ``limit`` allows.

    ``command`` names the message that went over (its class and id) where the bus knows it; the
    message then ends ``by <command>``. The bus raises without logging: the handler of the error logs.
    """

    def __init__(self, limit: int, command: str | None = None) -> None:
        super().__init__(
            f"message limit {limit} reached" + (f" by {command}" if command is not None else "")
        )
        self.limit = limit
        self.command = command
