"""A client's read on ``pyoxigraph``: its dataset, size and time, and the library's errors."""

import threading
import time
from collections.abc import Buffer, Callable, Iterator, Sequence
from contextlib import contextmanager
from functools import partial
from io import BytesIO

import anyio
import anyio.to_thread
import pyoxigraph

from rdf_persistence.core.domain.exceptions import BadQuery, QueryRefused, StoreUnavailable

SLOT_RETRY_SECONDS = 0.05
# pyoxigraph recurses on the text's nesting and overflows the thread's stack, which kills the process
# (D-14). Nested braces need most, about 1 900 stack bytes per text byte (pyoxigraph 0.5.13, x86-64);
# twice that and more is reserved, and only the pages a query touches are committed.
STACK_BASE_BYTES = 8 * 1024 * 1024
STACK_BYTES_PER_TEXT_BYTE = 4096
# shortcut: a longer text is refused, whatever ``max_query_bytes`` says (its largest, 1 MiB, would
# reserve 4 GiB of stack a query); raise it when a client needs longer texts.
MAX_TEXT_BYTES = 128 * 1024
_stack_size = threading.Lock()  # ``threading.stack_size`` is the process's, not a thread's


def _on_stack_for(text_bytes: int, call: Callable[[], None]) -> None:
    """Run ``call`` to its end on a thread whose stack fits a text of ``text_bytes``."""
    raised: list[BaseException] = []

    def target() -> None:
        try:
            call()
        except BaseException as error:  # noqa: BLE001 -- raised again in the caller's thread
            raised.append(error)

    thread = threading.Thread(target=target, name="oxigraph-query")
    with _stack_size:
        previous = threading.stack_size(STACK_BASE_BYTES + STACK_BYTES_PER_TEXT_BYTE * text_bytes)
        try:
            thread.start()
        finally:
            threading.stack_size(previous)
    thread.join()
    if raised:
        raise raised.pop()


@contextmanager
def toolkit_errors() -> Iterator[None]:
    """Map what the library and the disk raise to the toolkit's errors."""
    try:
        yield
    except SyntaxError as error:
        raise BadQuery("Oxigraph refused the text as malformed") from error
    except (OSError, RuntimeError) as error:
        raise StoreUnavailable(f"Oxigraph failed: {type(error).__name__}") from error


class _BoundedAnswer(BytesIO):
    """A writer that stops the serialisation past the answer's size or the query's time."""

    def __init__(self, max_bytes: int, deadline: float, ran_past: str) -> None:
        super().__init__()
        self._max_bytes = max_bytes
        self._deadline = deadline
        self._ran_past = ran_past

    def write(self, data: Buffer) -> int:
        if time.monotonic() >= self._deadline:
            raise QueryRefused(self._ran_past)
        written = super().write(data)
        if self.tell() > self._max_bytes:
            raise QueryRefused(f"the answer passed {self._max_bytes} bytes")
        return written


def _run(
    store: pyoxigraph.Store,
    sparql: str,
    graphs: Sequence[str],
    form: pyoxigraph.QueryResultsFormat | pyoxigraph.RdfFormat,
    writer: BytesIO,
) -> None:
    # Two lists, not one: the library types each argument with its own union, and lists are invariant.
    default: list[pyoxigraph.NamedNode | pyoxigraph.BlankNode | pyoxigraph.DefaultGraph] = [
        pyoxigraph.NamedNode(graph) for graph in graphs
    ]
    named: list[pyoxigraph.NamedNode | pyoxigraph.BlankNode] = [
        pyoxigraph.NamedNode(graph) for graph in graphs
    ]
    with toolkit_errors():
        answer = store.query(sparql, default_graph=default, named_graphs=named)
        try:
            if isinstance(answer, pyoxigraph.QueryTriples):
                if not isinstance(form, pyoxigraph.RdfFormat):
                    raise BadQuery("a construction does not fit the media type asked")
                answer.serialize(writer, format=form)
            else:
                if not isinstance(form, pyoxigraph.QueryResultsFormat):
                    raise BadQuery("rows do not fit the media type asked")
                answer.serialize(writer, format=form)
        finally:
            del answer  # bound to this thread: an error's traceback must not carry it out


async def answer_within(  # noqa: PLR0913 -- the port's arguments, the slots and the way to the store
    slots: threading.BoundedSemaphore,
    open_store: Callable[[], pyoxigraph.Store],
    sparql: str,
    *,
    graphs: Sequence[str],
    accept: str,
    timeout_seconds: int,
    max_bytes: int,
) -> tuple[bytes, str]:
    """``Store.query_within`` on the store ``open_store`` answers, in one of ``slots`` (D-5).

    A query that produces rows stops at its next write past the time; one that produces nothing
    until its end cannot be stopped: it is refused at the time, runs on and keeps its slot.
    """
    if not graphs:
        raise ValueError("graphs is empty: an empty dataset would mean the whole database")
    form = pyoxigraph.QueryResultsFormat.from_media_type(
        accept
    ) or pyoxigraph.RdfFormat.from_media_type(accept)
    if form is None:
        raise ValueError(f"Oxigraph writes no {accept}")
    text_bytes = len(sparql.encode())
    if text_bytes > MAX_TEXT_BYTES:
        raise QueryRefused(f"the query text passed {MAX_TEXT_BYTES} bytes")
    ran_past = f"the query ran past {timeout_seconds} s"
    deadline = time.monotonic() + timeout_seconds
    # Tried on the event loop, so a waiting query holds no thread.
    while not slots.acquire(blocking=False):
        if time.monotonic() >= deadline:
            raise QueryRefused(ran_past)
        await anyio.sleep(SLOT_RETRY_SECONDS)
    answer = _BoundedAnswer(max_bytes, deadline, ran_past)
    # Whoever takes this first owns the slot: the thread, or the caller whose thread never ran.
    owner = threading.Lock()

    def run() -> None:
        if not owner.acquire(blocking=False):
            return
        try:
            store = open_store()
            with toolkit_errors():  # a stack the machine will not give is a RuntimeError
                _on_stack_for(text_bytes, partial(_run, store, sparql, graphs, form, answer))
        finally:
            slots.release()

    try:
        with anyio.fail_after(deadline - time.monotonic()):
            await anyio.to_thread.run_sync(run, abandon_on_cancel=True)
    except TimeoutError as error:
        raise QueryRefused(ran_past) from error
    finally:
        if owner.acquire(blocking=False):
            slots.release()
    return answer.getvalue(), accept
