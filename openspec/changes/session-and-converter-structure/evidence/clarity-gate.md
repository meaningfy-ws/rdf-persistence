# Clarity gate: session-and-converter-structure PLAN

run 0 (planner self-check), 2026-11-28, 8.9/10 (actionability 9, specificity 9, consistency 8.5,
structure 9, disambiguation 9, reference clarity 9)

- Minimums for MEDIUM met: 6 anti-pattern rows (4 needed), 12 error-matrix rows (4), 3 worked
  examples (2). Every task cites a `design.md#pd-n` anchor and a test id; `tasks.md` cites its EPIC
  on line 1.
- Gaps left for the lead's gate (small, R-0005):
  - `design.md` is about 17 KB, over the 12 KB MEDIUM budget; the PD-1 table and the error matrix
    carry most of it.
  - S6's six drawings and PD-9's drawing are named by what they contain, not given as rows; the
    builder writes them with `tests/generator/uml_model.py`.
  - PD-6's argument that `cycle_through`'s first cycle is unchanged is a sketch; S7's property
    test is the proof, with DEC-5's fallback if it fails.
  - Consistency: a few PD-n restate the DEC-n they cite in more detail (PD-3 for DEC-4, PD-4 for
    DEC-10); no contradiction found.
