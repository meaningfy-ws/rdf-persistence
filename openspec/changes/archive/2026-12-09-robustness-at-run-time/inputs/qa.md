<!-- SECONDARY INPUT: preserved, never groomed. -->

# Question round of robustness-at-run-time (2026-12-05)

One round, sent to the developer through the lead. The developer's answers, relayed by the lead on
2026-12-05, are below each question.

## Q-18: the test-control tooling in the wheel

About 1,600 lines (run queue, selection data, changed tests, reaper, wide run, memory plugin) ship
in the runtime wheel. They import the standard library, `pytest` (plugins only) and the package;
no third-party runtime dependency. P8 offered "(b) an optional extra", but an extra only adds
dependencies: it cannot leave modules out of the wheel.

- (a) Keep them in the wheel, as a documented consumer feature. **Recommended**: they cost a
  consumer nothing at run time (loaded only when called), and (b) or (c) costs more than it saves.
- (b) A second distribution (`rdf-persistence-testkit-control`, built from this repository).
- (c) Leave them out of the wheel (the documented feature is lost to consumers).

Answer (developer, 2026-12-05): **(b)**, a second distribution, against the recommendation: "the
test-control tooling (run queue, selection, reaper) moves out of the runtime wheel into its own
distribution". The lead asked the planner to name the package and its import path, where it lives
(a second pyproject in the same repository is the simplest), how the Makefile and CI keep using
it, how a consumer installs it, the deprecation path (one release with a warning, unless a reason
says otherwise), the release and versioning with the main package, and the tests. Folded in as
DEC-9, design D-7 and stage 3. The planner keeps the reaper in the wheel (the library's container
fixtures import it), a leader's choice inside the answer, reported to the lead for confirmation.

## Q-19: same-id restore or tenant move between stores

A restore makes a new tenant id, so the tenant's IRIs change and links held outside break; a
tenant never moves between stores (a copy is a dump and a restore with `store=`). Both are already
documented (`howto/dump-restore.adoc`, `howto/tenant-stores.adoc`).

- (a) Build a same-id restore. (b) Build a store move. (c) Both.
- (d) Neither; keep the documented behaviour. **Recommended**: whether the consumer holds tenant
  IRIs in links is unverified (Q-25), and (a) to (c) change tenant identity, the row's medium risk.

Answer (developer, 2026-12-05): **(d)** (DEC-7).

## Q-B14-1: live events across several processes

The hub and the relay serve one process; with two processes of one deployment each relays and a
browser sees only its own process's events. Documented as "One instance" in
`howto/event-driven.adoc`.

- (a) Keep one process per deployment, as documented. **Recommended**: no consumer runs two
  (MWBv2 one, unverified); (b) is a MEDIUM change of its own.
- (b) Build it: a relay lease in the store and every process's hub fed from the bus.

Answer (developer, 2026-12-05): **(a)** (DEC-5).

## Q-B14-2: durable observers

Observers of the in-process message bus run at most once: if the process stops after the commit,
they never run. Documented in `howto/event-driven.adoc` § Limits.

- (a) Keep at most once, as documented; durable work goes through the relay to another deployment.
  **Recommended**: no consumer has asked; (b) adds a second dispatch path and needs idempotent
  observers.
- (b) Observers marked durable, called by the relay at least once (appetite back to MEDIUM).

Answer (developer, 2026-12-05): **(a)** (DEC-6).

## Q-B14-3: what the HTTP adapters retry

The store, identity and JWKS clients never retry; one refused connection is a 503.

- (a) Retry the connection only, `max_attempts` times in all (httpx's transport retries; a request
  that reached the server is never sent again). **Recommended**: safe for every method, no new
  dependency, one line.
- (b) Also retry reads on a read timeout or a 502, 503 or 504, with back-off (a per-method rule; a
  timed-out query may still run on the store).

Answer (developer, 2026-12-05): **(a)** (DEC-2).
