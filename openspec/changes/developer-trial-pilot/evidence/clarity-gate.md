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

## The larger task (DEC-11, DEC-12)

Only the changed part was attacked and scored, by new independent readers on Opus 5.6: D-31 to D-37, the error rows and
risks that came with them, Q-2, stage 4, tasks 3.2 to 3.4, and the new scenarios. Pass is 8.7 (the planning brief).

### Attack, 2027-01-02

Twelve counterexamples, each folded into the PLAN before the gate:

1. A renamed step, or another limit per trial, makes the ledger refuse its old lines → error row 22; Q-2, option B.
2. A real "no" vanished when a repair made all three tasks run again → D-35 reads every rehearsal that speaks.
3. Somebody without a role was tried on apiaries only → D-34, `stranger is refused` tries all three classes and comments.
4. A command that only names the toolkit's folder would repeat all small tasks → D-35: the owner sees each marked command and may say otherwise.
5. A reading without a mark was left out of the decision → the same; the table can say "source opened" (3.4).
6. Somebody could give themselves a role, or a role could count in every association → two new steps in D-34.
7. A repair during the small rehearsals voids all three → error row 21; the 9 USD of D-29; the figures of D-37.
8. Nothing in the code stops counted trials after a rehearsal that hit the limit → error row 19 says the lead holds this rule.
9. The text did not say where the `If-Match` value comes from → D-33.
10. Requests without a token were checked but not named → D-33, D-34.
11. Task 4.3 could not show its scenario for task 4 → finished in 4.4.
12. Three helpers of `check.py` do less than the new check needs → named in 4.2.

Surplus cut: refusing a doubled or falling list of tasks. Kept: option B of Q-2, because the owner must see what it costs.

### Gate

run 1, 2027-01-02, 8.9/10, pass
The reader named seven gaps, none needed for the pass:
(1) the leak search missed the decisions log; (2) whether the lead waits for the owner; (3) the 9 USD used up after
"struggles"; (4) an empty list of comments; (5) the step `only ada gives roles` could pass for another reason; (6) no
task named the scenarios its tests carry; (7) older numbers of trials without a note.
All seven are closed: (1) the command in `tasks.md`, D-35; (2) D-35, task 3.2; (3) error row 21; (4) and (5) D-34, tried
without cost; (6) tasks 4.2 to 4.4; (7) D-37, `inputs/qa.md`. The planner checked these lines inline; no second run
was made, and the independent reader has not read them again.

run 1, 2027-01-02, gap check of 8.9/10: 7 of 7 gaps closed, pass
