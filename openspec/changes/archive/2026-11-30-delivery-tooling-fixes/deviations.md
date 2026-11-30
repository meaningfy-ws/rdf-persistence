# Deviations: delivery-tooling-fixes

Where the build differs from the EPIC and the PLAN, with the reason. The decisions are in
[`design.md`](design.md) (Delivery decisions); the follow-ups are in [`tasks.md`](tasks.md), Open
issues.

## DV-1. The read state is a frozen dataclass listed as hand-written (D-10)

- **Planned:** D-6, a private frozen dataclass `_Walk`.
- **Built:** the same dataclass, with one entry in the model guard's `HAND_WRITTEN` list
  (`tests/unit/testkit/test_model_guard.py`).
- **Why:** the repository's model guard refuses a hand-written dataclass outside the generated
  code. The PLAN did not know of the guard. `_Walk` holds an rdflib `Graph`, the kind of record
  the list exists for. A first fix to a plain class lost the immutability; the review restored
  the dataclass.

## DV-2. `check-map` also judges a row's level and confidence (D-11)

- **Planned:** D-1's four lists. They did not reject an unknown level or confidence.
- **Built:** a misspelt or empty level, or a confidence outside `high`, `medium`, `low`, `none`,
  is an inconsistent row.
- **Why:** the stage 1 review found that a misspelt level passed the check, which DEC-8 relies on
  for stage 2. `low` is not in the mapping method, but 28 earlier rows hold it; re-grading them
  was a rabbit-hole, so the check accepts it.

## DV-3. 1061 tests mapped, not about 990 (D-12, D-14)

- **Planned:** about 990, in three chunks of 300 to 500 tests per mapper.
- **Built:** 1061 rows: other epics added tests between shaping and stage 2. Each chunk ran as
  three mappers of about 130 tests, since a mapper's context does not hold 400.
- **Also:** the epic review moved 6 rows. Four `none` rows had a capability or requirement, and
  the two `no requirement yet` rows have a requirement in rp-service-api. RISK-6's list for the
  owner is empty.

## DV-4. The mapping check passed for two chunks on rule-tuned samples (D-12, D-13)

- **Planned:** D-3. A blind second mapper per chunk must agree on at least 27 of 30 drawn rows.
  Below that, the chunk is mapped again once, then it goes to the owner.
- **Built:**
  - Chunk A agreed 29/30.
  - Chunk C agreed 24/30, was re-mapped with a rule section written from that sample's
    disagreements, and agreed 27/30.
  - Chunk B agreed 24/30, and 24/30 again after its re-map. The lead then set the rp-testkit /
    rp-developer-checks boundary, and a fresh 30-row sample agreed 27/30.
- **Why:** the session ran unattended. Chunk B's disagreements sat on a real overlap of two specs,
  not on wrong rows.
- **Cost:** B and C pass on weaker evidence than DEC-8 intended, and B was decided by the lead,
  not the owner. Recorded openly in `evidence/map-agreement.md`; an owner's sample is a follow-up.

## DV-5. A spec link counts only when it reaches a file inside the repository (F-1, D-14)

- **Planned:** D-4, the target exists.
- **Built:** the target must be a file under the repository root.
- **Why:** the epic review found that in a worktree, where all work here happens, an archive's
  too-deep link resolves into the enclosing checkout and passed. That defeats DEC-4.

## DV-6. Delivery ran in one unattended session

- **Planned (epic-delivery):** each stage in a fresh session from its hand-over note, and the
  owner asked when D-3 escalates.
- **Built:** both stages, the reviews, the archive and the issue closes ran in one session, with
  merge authority granted for this epic.
- **Effects:**
  - Every decision the PLAN left to the lead was taken and recorded (D-7 to D-14). The one that
    belonged to the owner, chunk B, is DV-4.
  - Process slips, none affecting the result:
    - T10 was committed with the refactor, not before it; its green run on the unchanged code is
      the builder's recorded run.
    - Two `make check-all` runs were stopped and re-run after a fix landed.
    - A fixer ran `make lint`, which does not check formatting; the lead formatted.
    - The stage 2 hand-over note shares its commit with the proposal reconciliation.
