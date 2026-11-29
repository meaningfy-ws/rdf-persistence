# Clarity gate: test-queue-core-slots

- EPIC readiness check (lightweight), 2026-11-29, planner: pass (appetite MEDIUM, no-gos, DEC-1
  to DEC-9, OPEN-1 to OPEN-5 each with a default).
- Self-attack, 2026-11-29, planner (no fresh reviewer: the planner ran as a subagent). Four
  counterexamples, all folded in: (1) the spec let an elastic run start whenever it held "every
  slot no other run holds", which is always true, so it never waited; now "4 slots and their
  memory, or no other run holds a slot", as PD-4; (2) a folder waiter read an empty record while
  the folder holder waited for slots; PD-2 now writes the folder and gate records at once; (3) the
  `TEST_QUEUE_MB` usage line said "positive" for a value that may be 0; (4) the brief's two-way
  claims checked against the code (`inputs/qa.md`): slots alone would let two runs of one worktree
  overlap (DEC-5 added), `flock` promises no FIFO (DEC-2, RISK-2).
- run 1, 2026-11-29, 9.1/10, pass (planner's own score, not yet a fresh reviewer's).
  Actionability 9.5, specificity 9.5, consistency 9, structure 9, disambiguation 8.5, reference
  clarity 9. Minimums for MEDIUM met: 6 anti-pattern rows, 9 error-matrix rows, 3 worked examples.

Gaps that keep the score from higher, for the fresh reviewer the lead dispatches before delivery
(P-0006):

1. TC-10 is a manual check not written as a `@manual` Gherkin feature (checklist item 10).
2. RISK-3 (memory overestimated in the seconds before a lane's workers allocate) is accepted, not
   measured; a reviewer may want a number.
3. The PLAN was not attacked by a second agent; the planner's own score is the house's "planner's
   score", not "gated" (`openspec/changes/README.md`).
4. (Closed by run 2.) OPEN-1 to OPEN-5 awaited the developer.

- Developer's answers, 2026-11-29: OPEN-1 to OPEN-5 answered (`inputs/qa.md#answers`); OPEN-1
  changed the PLAN (two slots a wide run always leaves free), OPEN-2 to OPEN-5 kept the defaults.
- run 2, 2026-11-29, 9.2/10, pass (planner's own score, after folding the answers). OPEN-1's
  reading and its overlap with `CORE_RESERVE` stated once (DEC-3) and costed (RISK-6); `wide_max`
  defined with values for 20, 8, 4, 2 and 1 cores (PD-1); TC-2a added; every 17 and 15 in the
  examples and scenarios rechecked. Actionability 9.5, specificity 9.5, consistency 9,
  structure 9, disambiguation 9, reference clarity 9. Gaps 1 to 3 above still stand, and one is
  new: 5. whether to fold the two reserves into one is left to the developer (DEC-3);
  6. `design.md` is 12.7 KB, over the MEDIUM budget of 12 KB by 0.4 KB.

- run 3, 2026-11-29, **8.4/10, fail** (fresh reviewer, the house's first real gate; every line
  reference verified, nothing contradicts agent-test-control). Findings: (1) HIGH, PD-4 kept the
  gate while an elastic run slept short of its floor, so a fitting container run waited and the
  OPEN-1 consequence and RISK-5 were false; (2) HIGH, PD-7 told hosts apart by host name only, so
  a `--network host` container would reap live stacks; (3) MEDIUM, the worker count could reach 0
  or below; (4) MEDIUM, a stack's memory counted twice once up, the double count DEC-4 rejects;
  (5) MEDIUM, TC-2, TC-2a, TC-3 depended on the real `os.cpu_count()`; (6) LOW, the reaper left
  `CreatedAt` parsing, project age, volume removal without the compose file and timeouts unsaid;
  (7) LOW, no test that a grandchild holds no slot; (8) LOW, TC-10 not a `@manual` feature and
  `design.md` over its budget.
- Fold, 2026-11-29, planner: (1) PD-4 is one attempt under the gate; refused, the run lets go of
  the gate and every slot and sleeps outside; DEC-2 re-worded (logged in
  `inputs/qa.md#re-wordings`), RISK-2 says what is left of anti-starvation; TC-2b added.
  (2) PD-7 and DEC-6: `rp-test-<boot>-<ns>-<pid>-<hex4>`, exact match of boot id and PID-namespace
  inode; RISK-4 narrowed to reuse within one boot. (3) `max(1, …)` on admission, an error row, in
  TC-1. (4) PD-9: deliberate headroom, at most 3072 MB per live container run, against about
  23 GB for the rejected option. (5) `TEST_QUEUE_CORES` seam, figures in `S`. (6) PD-7 and the
  rp-testkit delta: parsing, oldest container, removal by label after `down`, `timeout=30`, skip
  on failure; the `down -v` behaviour is an assumption task 1.4 verifies. (7) `O_CLOEXEC` on every
  queue file, inheritable set only on the kept ones before exec; TC-6 and an error row for a
  `close_fds=False` grandchild. (8) `features/test_queue_core_slots.feature`; worked examples
  moved to `evidence/worked-examples.md`; `design.md` 11.0 KB, within 12 KB. Figures expressed in
  `S` throughout for DEC-3's pending `CORE_RESERVE`.
- run 4, 2026-11-29, **9.0/10, pass on the planner's own reading**, not yet the fresh reviewer's
  (the reviewer's second run reads only the eight findings). Actionability 9, specificity 9.5,
  consistency 9, structure 9, disambiguation 8.5, reference clarity 9. Gaps left: the
  `down -v` behaviour is verified in delivery, not now; RISK-2 (a wide run starved by narrow
  ones) is argued, not measured; DEC-3's `CORE_RESERVE` 3 or 1 is with the developer (every
  figure is in `S`, so the answer changes numbers only).

- run 5, 2026-11-29, **9.2/10, pass** (fresh reviewer, its second run, reading the eight
  findings of run 3: all closed). Actionability 9.5, specificity 9.0, consistency 9.0, structure
  9.5, disambiguation 9.0, reference clarity 9.0. Four low findings, folded the same day:
  (1) RISK-2's starvation figure was 7 container runs; it is `⌈(S − 5) / 2⌉`, 6 on 20 cores;
  (2) without `/proc` our `boot` and `ns` are `0` and would match other `0` stacks, so `dead()`
  returns no new-style project then (PD-7, a TC-7 case); (3) PD-4 said "nothing is held while
  waiting": the folder lock and the shared hold on the old lock stay, only the gate and slots go;
  (4) `TEST_QUEUE_CORES` listed among the new knobs, and DEC-9 says it replaces the core count
  for `--workers` and `TEST_QUEUE=off` too.

DEC-3: the developer kept `CORE_RESERVE` at 3 (2026-11-29); every figure is in `S`.

Scenario sign-off: signed off by the developer, 2026-11-29; the open questions are answered.
