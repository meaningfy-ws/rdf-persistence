# How the line counts were measured

Read on `origin/develop` at `17cbe10a5` (2026-12-22). A stage re-measures with the same method on its
day (D-8).

**Method.** Parse the module with `ast`; for each function or class docstring of more than one
line, count the lines it holds beyond the cut point; subtract that from the file's line count.

- **Floor:** the cut point is the docstring's first line. It is the least a docstring trim alone can
  reach, and it overstates the saving, because a first line is often half a sentence.
- **First sentence:** the cut point is the first line that ends in a full stop. This is the measure
  D-4 and D-5 use for their estimates.

| Module | Lines | Floor | First-sentence trim | After the stage's own move |
|---|---|---|---|---|
| `session.py` | 698 | 396 | 259 lines trimmed | 698 − 69 (`open_session`) − 259 = about 370; the outbox break takes about 45 more: about 325 |
| `kit.py` | 658 | 443 | about 443 to 447 | listed at its measured count (DEC-10) |
| `aggregates.py` | 548 | 440 | not measured: the move decides | about 250 (D-3) |
| `problems.py` | 408 | 376 | not measured: the move decides | about 285 (D-2) |
| `documents.py` | 315 | 197 | not measured | about 230 (task 1.4) |
| `kit_wiring.py` | 308 | 304 | none | about 235 (D-2) |

The break's callers were found by grepping the eight outbox delegate names over `rdf_persistence/`,
`tests/` and `docs/` (29 files, 88 hits at planning). The scripts were scratch, kept out of the
repository; the method above reproduces them in a few lines.
