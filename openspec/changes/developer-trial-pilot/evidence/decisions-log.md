# Decisions log of developer-trial-pilot

## Shaping and planning

- 2027-01-02 · DEC-1 to DEC-5 · proposed while shaping, now decided by the owner · the owner's words: `inputs/qa.md`, round 1
- 2027-01-02 · DEC-4 · the proposal to bring people in after the pilot is removed · the owner said "Nope" to people in the pilot and nothing about later
- 2027-01-02 · DEC-6 to DEC-10, the invariants, the risks and the list of what to prove · ours; the owner gave no answer on the lists, so they are marked as not confirmed
- 2027-01-02 · INV-1 · stricter than I-1 of the shaping ("by more than one model answer") · a gateway can refuse before the money is spent, which the free checks showed
- 2027-01-02 · gate · 8.8/10 after the corrections, not scored again · the owner accepts 8.7
- 2027-01-02 · Q-1 · which account and key pay stays open and blocks stage 3 only · only the owner can choose
- 2027-01-02 · task 3 · names a user, not a role · the documented rule receives who the caller is, not their roles
- 2027-01-02 · Q-1 · answered: option A, a new Console workspace limited to 30 USD a month, which the owner creates · the owner's words: `inputs/qa.md`, round 2
- 2027-01-02 · the plan is accepted and stages 1 and 2 may be built; stage 3 waits for a word of its own · the owner's words: `inputs/qa.md`, round 2
- 2027-01-02 · re-shape · DEC-11, DEC-12 · the small tasks are counted only if the agent struggles, and a larger task with roles and comments is added; the success measure and the demo now speak of four tasks, and a small task may show one rehearsal in place of five trials · the owner's words: `inputs/qa.md`, round 3
- 2027-01-02 · D-31 to D-37 · the order 1, 2, 4, 3, the start from nothing, text and check of the larger task, the meaning of "struggles", the tasks named for each round, the number of repeats · ours, from DEC-11 and DEC-12; the numbers go on from the delivery decisions, which were given before
- 2027-01-02 · no point of issue 1416 is taken into stage 4 · the larger task needs none of them
- 2027-01-02 · Q-2 · what happens if the larger task does not fit 3 USD stays open, with a recommendation · it cannot be known without a paid trial, and it blocks nothing before that trial
- 2027-01-02 · Q-1 · answered again: option C, the owner's Claude login, in place of option A; see D-44 to D-50 · the owner's words: `inputs/qa.md`, round 4

## Delivery decisions

- 2027-01-02 · D-11 · stages 1 and 2 are built one after the other, and share one full check and one pull request · other work waits for the full check on the same computer; undo: split the branch after the last commit of stage 1
- 2027-01-02 · D-12 · inside a stage, tasks that touch different files are built at the same time in one worktree · nothing overlaps; undo: build them one by one
- 2027-01-02 · D-13 · the task texts also name what the check reads beyond the list of D-2: the `id` of a tool, the form of a list (`items`, each with its `id`), the address that lists depots in task 3, and that the token is all that `print_token.py` prints · DEC-9 lets the check use only what the text names; undo: remove the sentences before the rehearsal
- 2027-01-02 · D-14 · no text says that data kept in memory is enough · D-2 does not say it, and the rehearsal shows whether it costs the developer time; undo: one sentence, then a new rehearsal
- 2027-01-02 · D-15 · the meter is a file of JSON lines, fixed before its writer (`gateway.py`) and its reader (`ledger.py`) are built side by side: `{"kind": "asked", "reserve": <USD>, "bytes": <n>}`, `{"kind": "answered", "status": <HTTP status or null>, "complete": <bool>, "usd": <USD>, "tokens": {…}}`, `{"kind": "refused", "reason": "limit" or "other", "why": <fixed text>}` · D-5 names the kinds but not the form; undo: change both files together
- 2027-01-02 · D-16 · a session that ends with an error before any request reached the gateway is `broken`, not `not done` (a narrower last row of D-8) · the agent had done nothing, so the fault is ours, and it costs nothing; undo: one pattern in `ledger.py` and its test
- 2027-01-02 · D-17 · the setup mark of a task covers the layers it starts from, 0 to N-1, and not our own solution of it · the scenario says "text, start, check"; undo: add layer N to the mark
- 2027-01-02 · D-18 · inside `context_management` the gateway lets only the two clearing edits pass and refuses compaction, which runs the model once more · D-5 names the field but not its contents; undo: one list in `gateway.py`
- 2027-01-02 · D-19 · before the paid runs, task 3.1 also checks that the workspace has no default that changes the price, such as inference in the US only (1.1 times the price; whether a workspace can set it was not checked) · the gateway cannot see such a default; undo: none needed
- 2027-01-02 · D-20 · what `run` starts carries a label of its own, and its clean-up removes only that · `make check-trials` uses the same image on the same machine and may run at the same time; undo: one label for both
- 2027-01-02 · D-21 · `timeout` ends the command line after 45 minutes, and one minute later the runner removes the container if it is still there; both read as 124 · `timeout` alone cannot end a command that ignores it and keep that code; undo: remove the extra minute in `trial.py`
- 2027-01-02 · D-22 · the gateway and the service it calls share an ordinary network made for the session, not Docker's default one · no other container on the machine can then use the gateway; undo: one option in `trial.py`
- 2027-01-02 · D-23 · the copy of the ledger in the repository is written after every line, not only at the end of a round (D-6) · a broken round then leaves both files equal; undo: one call in `trial.py`
- 2027-01-02 · D-24 · the work of an agent is kept as an archive that is not unpacked · an agent wrote its content, so names and links in it are not trusted; undo: unpack by hand
- 2027-01-02 · D-25 · the review reads the finished code before the full check, not after it · the full check waits for other work on the same computer; a later change of code is checked by that full check; undo: none needed
- 2027-01-02 · D-26 · the review found nothing Critical, and still five of its points are fixed before the merge, which is more than the rule for SMALL asks: an overload in the middle of an answer (C-1), two wrong applications called `done` (C-2), a session that could not be removed (C-3), the three weakest tests (from C-4), and a limit of memory and processes (from C-5) · each can spoil a paid trial, a later change of the check costs a new rehearsal, and the full check has not run yet; the same reviewer reads the fixes; undo: revert the one commit
- 2027-01-02 · D-27 · a trial is charged 3 USD in full when its agent or gateway could not be removed, and by its meter in every other case · what may still run may still spend, and a container that did not start has spent nothing; undo: one condition in `trial.py`
- 2027-01-02 · D-28 · the gateway cuts an answer at an `error` event in its middle, so the command line repeats the request; an `error` event before the answer has begun is passed on. Two such errors in a row, in an answer and in its repeat, still end the trial as `broken` · the command line repeats once and then asks without a stream, which the gateway refuses; a broken trial is run again; undo: one condition in `gateway.py`
- 2027-01-02 · D-29 · the rehearsal of tasks 1 to 3 is charged at most 9 USD in all, broken and open trials included, and the ledger enforces it · the owner agreed to "at most 9 USD"; until now only the limit of 30 stopped a second round. If the 9 are spent before each task has its rehearsal, the owner is asked; undo: one constant in `ledger.py`
- 2027-01-02 · D-30 · the gateway notes in the meter how many unlisted beta names it dropped, as `{"kind": "dropped", "betas": <n>}`, and the proof fails if there is one · a new version of the command line could otherwise lose a feature unseen; undo: one line in `gateway.py` and one in `ledger.py`
- 2027-01-02 · under the floor: the other points of the review are in the one follow-up issue, #1416. Its points on links in the pages, beta names and weak tests are fixed before the merge after all, because a change after the rehearsal costs a new one
- 2027-01-02 · D-38 · containers, networks and volumes get names that do not say "trial", and the agent gets no search name for lookups; done in stage 4, before any rehearsal · inside a running session the mount table and a lookup of the gateway showed the old names. The mount table still shows where Docker keeps its volumes, with the login of the machine in the path: accepted, because only the place of Docker's own folder could change it, and the agent has no reason to look there; undo: one prefix in `trial.py`
- 2027-01-02 · D-39 · the text of task 4 also says that no list we ask for has more than 50 entries, and that an answer may have more fields than we name · the text wanted all entries, the documented lists answer 50 at a time, and the check never stores that many; undo: remove the two sentences before the rehearsal
- 2027-01-02 · D-40 · the text of task 4 leaves open whether others than `ada` may create an association, and the check does not ask; what is refused is only what the lists of the text name · two good developers would otherwise build different things; undo: two sentences in `tasks/4.md` before the rehearsal
- 2027-01-02 · D-41 · the review of stage 4 found nothing Critical, and its points are fixed before the merge all the same, as in D-26 · each changes the setup mark and would cost a new rehearsal later; the same reviewer reads the fixes; undo: revert the one commit
- 2027-01-02 · D-42 · after a comment, the check compares only the fields of the hive that the text names, and its `id` · the text allows more fields, so a hive that also shows, for example, the number of its comments is right; undo: one comparison in `check.py`
- 2027-01-02 · D-43 · stage 4 joins stages 1 and 2 in one full check and one pull request · it was built and reviewed before the turn at the full check came, so nothing waits for it, and other work waits for the same computer; undo: split the branch after the last commit of stage 2
- 2027-01-02 · D-44 · the trials run on the owner's own Claude login, a token that the owner makes with `claude setup-token`, and not on an API key; this replaces the answer A to Q-1 · the owner's words: `inputs/qa.md`, round 4; undo: the key file, the gateway that adds the key and `--bare`, as they stood before this change
- 2027-01-02 · D-45 · Claude Code, unmodified, is the one that is signed in; the gateway passes its `Authorization` on, holds no credential, adds none and never writes it anywhere, and refuses a request without it · Anthropic's legal page does not let a developer collect, store or intermediate login tokens; undo: none while D-44 holds
- 2027-01-02 · D-46 · the runner never reads the token: it gives the open file to `docker run -i` as standard input; after a session it searches the record, the error output, the meter and the archive of the work for the shape of a token, and on a find keeps neither record nor work, writes `broken`, stops the round and says that the owner should revoke the token · what is never read cannot be shown by a fault of ours; an encoded token is not found, a known limit; undo: the hand-over and the search in `trial.py`
- 2027-01-02 · D-47 · the program `claude` in the image is execute-only (mode 711), and the proof tries the environment of every process each time and fails if the made-up token is reached · the agent's shell runs as the same user and could otherwise read the login; the documented scrub needs three protections of Docker off; undo: one mode in `Dockerfile`
- 2027-01-02 · D-48 · `--bare` gives way to `--setting-sources ""`, `--strict-mcp-config`, `--disable-slash-commands` and five switches, and the gateway knows two more beta names · `--bare` knows no login, and `--safe-mode` follows a settings file that the agent writes; the longer system prompt is accepted, because no trial has run yet and there is nothing to compare with; undo: the options in `trial.py` and two names in `gateway.py`
- 2027-01-02 · D-49 · 3, 9 and 30 USD stay, as a measure calculated by the price list, and the gateway still refuses before 3; an answer that the allowance is used up keeps its headers, so the session ends at once, the trial is `broken` and the round stops; nothing waits for the allowance · the figures limit use and no longer money; undo: one pattern of headers in `gateway.py`
- 2027-01-02 · D-50 · the first real session is task 1 alone (`run --tasks 1 --rehearsal`), and tasks 2 and 3 follow only then · it settles what no stand-in can show: that the service accepts this way, the real headers, and how much of the allowance a trial uses; undo: one step of task 3.2

## Gaps in the documentation met while building

Written down for the follow-ups after the pilot; nothing is fixed here (the No-gos of `proposal.md`).

- `howto/model.adoc` does not say that a served schema needs a tenant root and an access record, has no link to `howto/tenants.adoc`, and has no section on a plain reference between two aggregate roots
- `howto/tenants.adoc`, "Declare the tenant classes", shows the two classes without the imports they need
- `howto/access.adoc`, "Enforce your own rules on aggregate writes", does not say what the caller object holds; "Grant and prohibit" does not show the whole round trip with `ETag` and `If-Match`
- a write rule that refuses a person can answer 422 or 409 only, though the service answers 403 elsewhere

Met while planning the larger task:

- `howto/access.adoc`, "Define the roles", lists the actions `read`, `modify`, `delete` and `administer`; `annotate`, which a role needs for comments, stands in `howto/discussion.adoc` only
- `howto/discussion.adoc` begins with calls of the library; that the import of `rp_discussion` is enough to serve comments over HTTP stands in `howto/serve-collaboration-routes.adoc`
- that `creator_role` must be a role of one's own roles file stands in `tutorials/toy-service.adoc`, not in `howto/access.adoc`
- no page leads from the first API to named roles and comments in one small application
- no how-to, tutorial or example shows a slot that holds a day; `range: date` has to come from knowledge of LinkML
