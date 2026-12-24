"""The queue's admission rule: what a run asks (``Demand``) and the slots it keeps at one attempt.

Pure: no file, no lock, no clock. ``run_queue`` is the tool that runs it, ``queue_slots`` takes the
slots it admits.
"""

from dataclasses import dataclass

RESERVED_SLOTS = 2  # slots a wide run always leaves free
ELASTIC_FLOOR = 4  # slots a wide run needs before it starts, unless alone


@dataclass(frozen=True)
class Demand:
    """What a run asks of the queue: any number of slots (elastic), a fixed number, or a range.

    A ranged run (``minimum`` > 0) takes up to ``slots`` and starts from ``minimum``.
    """

    elastic: bool = False
    slots: int = 1
    reserve_mb: int = 0
    minimum: int = 0


def _wide_max(slots: int) -> int:
    return max(1, slots - RESERVED_SLOTS)


def admit(  # noqa: PLR0913 -- the pure rule's inputs, named by design.md PD-4
    free: int,
    others: bool,
    budget: int | None,
    demand: Demand,
    per_worker_mb: int,
    slots: int,
) -> int | None:
    """The slots (and workers) a run keeps at one attempt; None: it is refused and waits."""
    if demand.elastic:
        return _admit_elastic(free, others, budget, per_worker_mb, slots)
    if demand.minimum:
        return _admit_ranged(free, others, budget, demand, per_worker_mb)
    fits = free >= demand.slots and (budget is None or budget >= demand.reserve_mb)
    if fits or not others:
        return min(demand.slots, free)
    return None


def _admit_elastic(
    free: int, others: bool, budget: int | None, per_worker_mb: int, slots: int
) -> int | None:
    wide = _wide_max(slots)
    keep = min(wide, free - RESERVED_SLOTS) if others else wide
    count = keep if budget is None else min(keep, budget // per_worker_mb)
    if count >= min(ELASTIC_FLOOR, wide) or not others:
        return max(1, count)
    return None


def _admit_ranged(
    free: int, others: bool, budget: int | None, demand: Demand, per_worker_mb: int
) -> int | None:
    count = min(demand.slots, free)
    if budget is not None:
        count = min(count, budget // per_worker_mb)
    return max(1, count) if count >= demand.minimum or not others else None


def mem_available_mb(meminfo: str | None) -> int | None:
    """MemAvailable of a /proc/meminfo text in MB; None when absent."""
    for line in (meminfo or "").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return None
