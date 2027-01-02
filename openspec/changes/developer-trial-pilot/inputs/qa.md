<!-- SECONDARY INPUT: the shaping session of 2027-01-02. Never groomed. The EPIC (../proposal.md) is
     the shaped truth. -->

# Q&A record for developer-trial-pilot, session 2027-01-02

fit: 3 · development · consulted: `docs-first-hour` (cold reads), the draft EPIC `easy-install`, Skillery's scenario runner; no architecture driver names developer experience, so the parent is issue 1402

need: yes · the owner said on 2027-01-02 to shape it now, as a plan only · extends the cold read of `docs-first-hour` · smallest: three tasks, three checks, one script, one table; left out: everything in the proposal's No-gos

## Inputs read

- Seeds: `seeds/issue-1402.md` (whole, without its footer) and the coordinator's brief: a pilot of
  tasks 1 to 3 only, appetite small, nothing built and no trial run; settle or ask what the
  developer gets, how success is judged, how many repeats, the spending limit, human testers, the
  order against easy install, and whether Skillery's runner can be reused.
- Issue 1401 and the easy-install proposal (draft pull request 1409).
- The cold reads of `docs-first-hour`, the first tutorial, and the how-to pages on access, the
  model and the HTTP reference.
- Skillery's `tools/scenario_run.py` and its modules.
- Anthropic's public price list. `recheck.md` holds what was found.

Not read: the text of the other open changes, searched by title and roadmap row only.

## Round 1, for the owner (answered 2027-01-02)

The answers stand in the owner's words. A line "Our reading" is ours, not the owner's.

## Q: How much may the pilot spend on model runs?
- Options: 3 USD per trial and 30 USD in all (recommended: the estimate is about 17 USD and partly assumed) · 20 USD in all: may stop before the last trials · the rehearsal round only, at most 9 USD, then decide
- Asked because: only the owner sets the limit, and no trial runs before it
- Answer, 2027-01-02: "30 USD in all, at most 3 USD per trial"
- Our reading: the rehearsal counts in the 30 USD
- → DEC-1

## Q: Which model plays the fresh developer?
- Options: Sonnet 5.6 (recommended: about 17 USD, and most of our cost figures come from that family) · Opus 5.6: about 63 USD, above the proposed limit
- Asked because: it decides the cost and how much the developer can guess
- Answer, 2027-01-02: "Sonnet 5.6"
- → DEC-2

## Q: How many times is each task repeated?
- Options: 5 (recommended: finds a difficulty that hits half the developers with a chance of 97 %) · 3: about 11 USD, 88 % · 10: about 31 USD, 99.9 %, needs a higher limit
- Asked because: a figure from too few trials can be luck
- Answer, 2027-01-02: "5 times"
- → DEC-3

## Q: Do people take part in the pilot, or later?
- Options: later, after the pilot and easy install (recommended: their time is spent once, on tasks that are sound) · now, one or two people once each
- Asked because: issue 1402 wants two or three, and only the owner can name them
- Answer, 2027-01-02, to "Do people take part in the pilot too?": "Nope"
- Our reading: no people in the pilot. The owner did not say whether people follow later, so nothing is promised
- → DEC-4

## Q: Does the pilot wait for easy install?
- Options: no, run it on the current release (recommended: the toolkit is installed beforehand, so nothing measured changes) · yes, after it
- Asked because: both are being planned now and compete for the same attention
- Answer, 2027-01-02, to "Should the pilot wait for easy install?": "Any time"
- Our reading: no fixed order. So the recommendation holds: the release current that day, without waiting
- → DEC-5

## Q: What else must the pilot prove?
- Asked because: the list under "What the EPIC must prove" is ours
- Answer: none given on 2027-01-02. Our list is taken as it stands, **not confirmed by the owner**

## Q: What else must stay true in every trial?
- Asked because: the table under "Invariants" is ours
- Answer: none given on 2027-01-02. Our table is taken as it stands, **not confirmed by the owner**

## Q: What else could go wrong, and how bad would it be?
- Asked because: the table under "Risks" is ours
- Answer: none given on 2027-01-02. Our table is taken as it stands, **not confirmed by the owner**

## Round 2, for the owner (answered 2027-01-02)

## Q: May I build stages 1 and 2 of the pilot now?
- Asked because: the plan is gated at 8.8, and seven later corrections were checked only by their author
- Answer, 2027-01-02: "Yes, build both now"
- Our reading: the plan is accepted as it stands. Stage 3, the paid part, needs a word of its own

## Q: Which account pays for the trials in stage 3?
- Options: the four of `design.md`, Q-1 (recommended: a new Console workspace with a monthly limit)
- Asked because: only the owner can choose who pays
- Answer, 2027-01-02: "A new Console workspace, limited to 30 USD a month"
- → Q-1 of `design.md`, option A. The owner creates it. Replaced in round 4

## Round 3, for the owner (answered 2027-01-02)

The owner found the three tasks too simple.

## Q: Shall we rehearse first, and spend the rest on one realistic task if the small ones are easy?
- Proposed: run the rehearsal first, one try per task and at most 9 USD; if the agent struggles, repeat
  the small tasks as planned; if it passes all three easily, stop there and spend the rest on one
  realistic task. The proposal named, for that task, a change of the model after data is stored
- Asked because: fifteen counted trials of easy tasks would use most of the limit and say little
- Answer, 2027-01-02: "Yes please, and then extended three test to cover a bit more complex task with a simple app api with roles and comments"
- Our reading: a fourth, larger task is added in any case, the API of a simple application with roles and
  comments. It asks for no change of the model after data is stored, because the owner named other
  things. The limits of round 1 stand. Stages 1 and 2 do not wait for it
- → DEC-11, DEC-12; what "struggles" means: `design.md`, D-35

## Round 4, from the owner (2027-01-02)

- The owner's words, 2027-01-02: "Use Claude cli, no need for API"
- Our reading: the trials run on the owner's own Claude login and not on an API key. This replaces the answer of
  round 2 on the account. 3 and 30 USD stay as a calculated measure
- → Q-1 of `design.md`, option C; D-44 to D-50

## Q: May the trial run on your Claude login, with its limits?
- Told beforehand: the login stands for the whole plan until it is revoked; there is no second limit at Anthropic;
  the allowance is shared with the owner's other work; our reading of the rules of Anthropic
- Asked because: only the owner can lend their own login
- Answer, 2027-01-02: "Yes, on my login"
- Our reading: this is not yet the word to start. The first real session starts only after the owner has said that
  their steps of task 3.1 are done. It is task 1 alone; tasks 2 and 3 follow only if it goes well; the rehearsal stays
  within a calculated 9 USD
- → D-52

## Assumed, for the owner to correct

- Tasks 2 and 3 cost about three times a tutorial run, task 1 twice.
- The larger task costs about four times a tutorial run. Its subject is beekeeping associations, with the
  classes apiary, hive and treatment.
- The subject of the small tasks is hiring out tools, with the classes tool and depot.
- The runs are measured at list prices. They use the allowance of the owner's Claude plan; how much of it is not known.
- A maintainer reads each counted record once (5, or 20 if the agent struggled); no second person checks that reading.

## What the EPIC must prove (proposed, not confirmed by the owner)

- Each check passes on our solution and fails on the starting point, without a model run.
- The check for task 3 accepts any refusal that stores nothing, and refuses a solution that also
  blocks the other class.
- A trial cannot open our checkout, the hidden checks or GitHub.
- A trial that opened the toolkit's installed code is marked as such.
- Without an approval row, in CI, or with too little left of the limit, no trial starts.
- A trial that reaches its cap or its time limit is recorded as not done, with its cost.
- By hand (`@manual`): the owner reads the table and the list of difficulties and can say which
  page to improve first.

## Invariants (proposed, not confirmed by the owner)

| Id | Stays true | Holds | Breaks |
|---|---|---|---|
| I-1 | The sum spent never passes the owner's limit by more than one model answer | 28 of 30 USD spent, a 3 USD trial is refused | the trial starts and ends at 31 USD |
| I-2 | All counted trials of a task have the same text, start, check, release and model | five trials on 0.44.0 | a clearer text from the third trial on |
| I-3 | Every trial that started is in the record | a trial that ended at its cap has a row | a bad trial is left out |
| I-4 | The hidden check never lies where the developer can read | it is run from outside after the session | it is copied in before the session |
| I-5 | No credential and no private path reaches the repository | only the table is committed | a full session record is committed |

## Risks (proposed, not confirmed by the owner)

| Id | What could go wrong | Likely, how bad | Our answer |
|---|---|---|---|
| RISK-1 | A check refuses a right solution, so the documentation is blamed for our fault | medium, high | checks look only at HTTP results; the rehearsal; a person reads every "no" |
| RISK-2 | The task text is unclear, and we measure the text | medium, medium | the rehearsal; the text is fixed before the counted trials |
| RISK-3 | The cost is higher than assumed | medium, low | cap per trial, limit in all, real cost shown after the rehearsal |
| RISK-4 | The model knows the toolkit from its training, because the repository is public | low today, medium | a subject the examples do not use; the record shows whether the pages were read |
| RISK-5 | An agent's difficulties are not a person's | medium, medium | accepted: the pilot has no people (DEC-4) |
| RISK-6 | The model's command line does not run well in a closed container | low, medium | the PLAN tries it first, without a paid run where possible |
| RISK-7 | Task 3 fails every time, because no page answers it directly | medium, low | it is a finding, not a fault; the task stays |
| RISK-8 | The pilot grows into a framework | medium, medium | the No-gos; one script, three tasks |
