"""What the events adapters need of the rest of the toolkit, as a port (D-12)."""

from collections.abc import Awaitable, Callable

from rdf_persistence.events.adapters.generated.rp_events_adapters import EventEnvelope

Receive = Callable[[EventEnvelope, bytes], Awaitable[None]]
"""What a bus calls with each message: the envelope and the activity's JSON."""
