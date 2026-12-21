# Decisions log

## Delivery decisions

- **D-14: DEC-7 message shortened.** Task 1.8's builder cut the refusal text to `declined_routes is the string 'x', not names` so `route_assembly.py` stays at its 300-line ceiling; D-8's longer hint (`give ('x',)`) is dropped. The `a-bare-string` test row still matches `is the string`. Undo: restore D-8's full text and move one comment elsewhere in the file.
- **D-15: task 1.13 needed no edit.** The `find_checks` re-exports were already gone from `aggregate_validators.py` (landed upstream); the builder found no importer of the removed names. Task ticked, no commit.
- **D-16: session.py ceiling.** The real ceiling in `test_module_size.py` is 698 lines, not the 680 that `tasks.md` names; `session.py` stays at 698.
