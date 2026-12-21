# Decisions log

## Delivery decisions

- **D-14: DEC-7 message shortened.** Task 1.8's builder cut the refusal text to `declined_routes is the string 'x', not names` so `route_assembly.py` stays at its 300-line ceiling; D-8's longer hint (`give ('x',)`) is dropped. The `a-bare-string` test row still matches `is the string`. Undo: restore D-8's full text and move one comment elsewhere in the file.
- **D-15: task 1.13 needed no edit.** The `find_checks` re-exports were already gone from `aggregate_validators.py` (landed upstream); the builder found no importer of the removed names. Task ticked, no commit.
- **D-17: review of PR #1166, 0 Critical.** Accepted the comment rewrites and line collapses in `aggregate_openapi.py` and `route_assembly.py` that fit the 300-line ceilings (no behaviour change); under the floor, listed in the EPIC's follow-up lines: the `ALLOWED` rows of `test_removed_keywords_adversarial.py` that may be stale, and the loose substring asserts in the release test. Undo: none needed.
- **D-18: CHANGELOG line for DEC-7.** Design open question 4 took its recommendation: one *Changed* line under *Unreleased*. Undo: delete the line.
- **D-16: session.py ceiling.** The real ceiling in `test_module_size.py` is 698 lines, not the 680 that `tasks.md` names; `session.py` stays at 698.
