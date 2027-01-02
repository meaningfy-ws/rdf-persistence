# Clarity gate of developer-trial-pilot

The attack and the gate reading were made by independent readers (`plan-attacker`, `gate-runner`) on
Opus 5.6. For this change the owner accepts a score of 8.7 or more (the planning brief of 2027-01-02,
given through the coordinating session). The scenarios got no separate sign-off (rule R-0033).

## Attack, 2027-01-02

Fifteen counterexamples, each folded into the PLAN before run 1:

1. A session stopped by time in the middle of an answer counted as broken, so a bad trial was dropped → D-8, order and wording of the rules; task 2.3.
2. The agent could make its own trial broken with one refused request → D-8: only a refusal that ended the session counts.
3. The 30 USD held per evidence folder, not for the pilot → D-6: one fixed ledger outside every checkout, compared with its copy; the options for folders are gone.
4. Counted trials could carry two setup marks → D-8: only the current mark counts, older ones are set aside; INV-2 reworded; error row 17.
5. The check of task 3 refused a right solution → D-3: steps per task, roles first.
6. Nobody generated the code of our layers → D-1.
7. The task text left out what the check relies on → D-2: nothing else is needed, a tool may have no depot, `PUT` and the grants.
8. Fields that were not refused could pass the limit or fetch a page → D-5: a list of what is allowed, from a free check of what the command line sends.
9. A line break in the key file could print the key → D-5, error row 16, task 2.1.
10. Task 1.1 needed a file of task 1.2 → stage 1 in a new order, the checks first.
11. The name `sign_token.py` led to the tutorial's page → D-2: `print_token.py`.
12. The source could be opened without a mark → D-8: more patterns, and the reader looks in every record (3.4).
13. The leak search came after three commits and gave false alarms → before each commit of stage 3.
14. Layers tested in one process could hide each other → each layer is proven in a container of its own.
15. `docs/tools/check_example.py` was not named → D-1, "Reuses".

Surplus cut: the test file for the layers, the options `--evidence` and `--records`, the cost forecast
in `run`. Kept: a mark per task, because one hash for all would pay for three rehearsals after a change
to one text; the capability `rp-developer-trial`, because the proposal names it.

## Gate

run 1, 2027-01-02, 8.3/10, fail
gaps: (1) invariant rows without all six write paths; (2) the scenario "blocks too much" could not
end at its step, and the wrong caller was not named; (3) "ended normally" was not defined, nor the
status of a refusal; (4) `prove` and `run` did not know their release; (5) the reserve does not hold
for images and documents; (6) two scenarios without a marked test; (7) headers and query string not
ruled; (8) task 1.5 could be read as impossible; (9) a check out of time reported no step.
fixes: (1) Invariants; (2) D-3, the scenario, task 1.2; (3) D-8, D-5, task 2.3, measured at no cost;
(4) D-10, error row 2, tasks 1.4, 2.5 and 3.1; (5) D-5 refuses both, the built pages hold no image;
(6) tasks 1.4 and 2.4, `make check-map`; (7) D-5, measured; (8) task 1.5; (9) D-3, error row 10.
The leak search also covers `inputs/qa.md`.

run 1, 2027-01-02, gap check of 8.3/10: 9 of 9 gaps closed, pass
The same independent reader made the gap check, scored the revised PLAN 8.8/10 and named seven further
points. The reader's own verdict was "fail" until the first three were corrected, and said that an
inline check of the changed lines is then enough, without a second run:
N1 hand edits missing in two rows of Invariants; N2 error row 7 against `prove` step 4; N3 no meter line
for a refusal; N4 images inside a `tool_result`; N5 the release missing in task 3.2; N6 error row 14 too
narrow; N7 an example that used no real step name.
All seven are corrected in `design.md` and `tasks.md`. The planner checked those lines inline; the
independent reader has not read them again. 8.8 is above the 8.7 the owner accepts for this change
(rule R-0005 names 8.8), so the PLAN is not scored again. "Pass" above is the planner's record on that
ground.
