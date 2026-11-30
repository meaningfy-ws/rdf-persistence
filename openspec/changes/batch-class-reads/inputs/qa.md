# Q&A record of batch-class-reads (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question holds the options read
from the code, the recommended answer and its evidence; every answer is a `DEC-` of
`proposal.md`. A different answer from the owner re-opens the PLAN, not the EPIC. Code read on
`develop` at `b69e6a228`.

## Round 1 (2026-11-30, answered by the planner's recommendation)

**Q-1 What does a planning session cost?**
Read, not asked: `open_session` yields a `Session` object and sends nothing; `tenant_session`
finds the store through `store_name_of`, cached per tenant after the first call. So the "N
sessions" of #594 cost N `READ_GRAPH` queries (one `get_graph` each), not N connections. The
batch's commit pass (`_apply`) already sends one `READ_GRAPH` per replace. A batch of N replaces
on a family route therefore sends about 2N graph reads, against N on a route without descendants
(hypothesis H-1, confirmed or corrected by task 1.1).

**Q-2 What to do about the N class reads?** → DEC-1
- a. Nothing: close #594, keep the measurement as a guard.
- b. One query up front: `write_all` reads the stored classes of every family replace without a
  transformer in one `VALUES` query, in one session, before its planning loop.
- c. One session across the whole plan.
**Recommended: b, built only when the measurement exceeds DEC-2's threshold; otherwise a.**
(c) saves no query (a session costs none, Q-1) and would nest the transformer's own session
(generic-write-contract PD-7 step 4) or hold one session across every operation's validation.

**Q-3 What threshold decides?** → DEC-2
- a. A query count (for example, more than N + 1 graph reads).
- b. A relative wall-clock ratio on Fuseki: a family batch against a no-descendant batch of the
  same size.
- c. An absolute wall-clock budget.
**Recommended: b, ratio > 1.25 at N = 100 (median of 5 rounds).** The count is known in advance
(2N), so it cannot decide whether the reads matter; a ratio on a real store answers the issue's
question and holds on a slower or faster machine. The count becomes the unit guard.

**Q-4 Which batch sizes?**
Read, not asked: the limit is `mapper.max_roots` (`LimitSettings.max_roots`, default 500;
`TenantApi.transactions` refuses more). Unit guard at N = 1 and 10 (cost linear, unit lane kept
fast); Fuseki at N = 1, 10, 100.

## The owner's answers (2026-11-30, through the coordinator)

- **Q-2 → DEC-1: accepted as recommended.** Measure first; build (b) only above the threshold,
  otherwise (a).
- **Q-3 → DEC-2: accepted as recommended.** Ratio 1.25 on Fuseki, median of 5 rounds; a ratio
  between 1.25 and 1.35 is run once more, then the owner decides.
- **DEC-3: accepted as recommended.** Aggregates with a write transformer keep today's path.

No gate re-run: the PLAN already defaulted to these answers.
