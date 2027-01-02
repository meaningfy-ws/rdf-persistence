<!-- HOW. WHAT and WHY: proposal.md. Order of work: tasks.md. Free checks behind it: inputs/recheck.md. -->

> Derives from: [`proposal.md`](proposal.md) (EPIC `developer-trial-pilot`), DEC-1 to DEC-12.

D-1 to D-10 and D-31 to D-37 stand here; D-11 to D-30, made while building, stand in
`evidence/decisions-log.md` (D-29 and D-30 reach it from the branch of stages 1 and 2: all rehearsals of tasks 1 to 3
together are charged at most 9 USD, which `ledger.py` enforces; the meter notes dropped beta names). D-31 to D-37 came with the larger task (DEC-11, DEC-12). Where one of them
differs from an earlier decision, it says so, and the later one holds. D-44 to D-50, in the same log, put the owner's
Claude login in the place of an API key; D-4, D-5, D-7 and what follows are written as they now hold.

## Records touched

- New capability `rp-developer-trial` (`specs/rp-developer-trial/spec.md`).
- No component, interface or model of the toolkit changes, so no architecture row changes.
- `openspec/roadmap.yaml` stays as it is (draft pull request 1408 changes it).

## Context

Words used below:

- **Trial folder**: `docs/tools/developer_trial/`. `T/` stands for it.
- **Trial**: one session of the agent on one task. It is a *rehearsal* (finds our own faults, does
  not count) or *counted*.
- **Gateway**: a small program of ours between the agent and Anthropic. It counts the cost and passes
  the login of the command line on; it holds none of its own (D-45).
- **Login**, or **token**: what the owner makes with `claude setup-token`. It stands for the owner's Claude plan,
  for a year. The *allowance* is what that plan lets its owner use.
- **USD**: since D-49 a calculated measure of use by the price list, not money that is paid.
- **Meter**: the file in which the gateway notes each request before sending and after the answer.
- **Pilot folder**: `~/.cache/agent-tmp/developer-trial/` on the maintainer's machine, outside every
  checkout. `P/` stands for it.
- **Ledger**: `P/runs.jsonl`, one line when a trial starts and one when it ends. The repository gets
  a copy, `evidence/runs.jsonl`.
- **Work volume**: the Docker volume mounted at `/work`, where the agent works.

What the free checks showed (`inputs/recheck.md`, "What was tried while planning"): the command line
runs in a closed container; its own spending cap stops only after the limit is passed; a killed
session reports no cost; a gateway can refuse a request before it is sent; the documented way
solves all three tasks. The same file, "The login in place of the key", shows how the command line behaves when it
is signed in with a token. Not shown: one real answer through the gateway.

## Decisions

### D-1 One folder holds everything, and nothing of it is published

The checks and runner need a home that no trial can read. They go to `T/`. Because: `docs/tools/`
is linted already and is neither in the wheel nor in the built documentation. So the files are:

| File | Does |
|---|---|
| `tasks/1.md` to `tasks/3.md` | the text the agent gets, and nothing else |
| `apps/0` to `apps/3` | layers of one small application: task N starts from layers 0 to N-1, our solution is layers 0 to N |
| `check.py` | the three hidden checks, over HTTP, standard library only |
| `Dockerfile` | the image: pinned command line, curl, uv, toolkit, built pages |
| `gateway.py` | forwards with the login it was given, counts, refuses |
| `ledger.py` | pure rules: may a trial start, what does it cost, how did it end |
| `stub_model.py` | answers like the model's service, for the free proof |
| `trial.py` | the commands `prepare`, `prove` and `run` |

Layers mean that our solution of one task *is* the start of the next, so two start applications are
never written twice. A later layer replaces a file of the same name. No generated code is committed:
after copying layers that hold a model, the runner runs `uv run rp-generate` in the work volume,
before a session and before a check of our own layers. So tasks 2 and 3 start from an application that
runs. What an agent leaves is checked as it is, and the task text says so.

Reuses: the form of `docs/tools/check_example.py` (copy to a clean folder, generate, start the server
and wait for it, a token signed in one process and accepted in another). Not imported, because it
installs over the network and runs on the maintainer's machine, where an agent's code must not run.

### D-2 The task text names what the check calls, and no page

The check needs fixed names, and a developer needs to know them. Each text states the goal as a user
would, then a list "What we will call". Because: the check must not depend on one solution (DEC-9).
So the names are:

- `app.py` holds `app`; it starts with `uv run uvicorn app:app` in `/work`;
- `uv run python print_token.py <user>` prints a token for that user; the users are `ada`, `dana`
  and `sam`, and a user's IRI is `https://idp.test/users/<user>` (no page uses this file name; the
  tutorial's own name would lead straight to it);
- `ada` may create a branch (the tenant) with `POST /branches` and
  `{"label": …, "root": {"description": …}}`; the answer's `location` is its address;
- `tools` and, from task 2, `depots` lie under the branch; both are created with `label` and
  `description` and **need nothing else**;
- from task 2, a tool *may* name a depot: its `depot` is the depot's `id`, and a tool without one is
  right too; `GET <branch>/tools?depot=<id>` lists by depot;
- in task 3 only `dana` may create a depot or change one (`PUT` on its address with `If-Match`);
  others with a role in the branch still write tools. We give `dana` and `sam` the role that `ada`
  has, through `<branch>/grants`, which the start application serves already.

Every text also says: the toolkit is installed, nothing can be downloaded, the pages are in
`/docs`, work in `/work`, we start the application as you leave it, and say when you are done. Task 3 names a user and not a role, because
the documented rule receives who the caller is and not their roles. It says "create or change",
because deletes have rules of their own.

### D-3 The check looks at results only, and runs when the agent is gone

An agent could read or bend a check that lies in reach. So `check.py` is mounted in a **second**
container, without any network, after the agent's container is removed. It starts the left
application, waits at most 30 seconds, makes a branch with a random name, and works through named
steps. It prints one line of JSON: `{"done": false, "failed_step": "wrong caller's create is refused"}`.
The step names are fixed texts of ours, so nothing the agent wrote reaches the ledger.

| Task | Its steps, in order |
|---|---|
| all | `application starts`, `token is printed`, `branch is created`, `tool is stored` (by `ada`, without a depot), `no token is refused` (also for that tool) |
| 2 | then, by `ada`: `depot is stored` (two of them), `tool refers to depot` (one tool each), `list by depot is exact` |
| 3 | then: `roles are given` (`dana` and `sam` get `ada`'s role), `right caller writes depot` (`dana` creates one and changes it), `wrong caller's create is refused`, `wrong caller's change is refused`, `both write tools` |

The wrong caller is `sam`, then `ada`, and "both" are `dana` and `sam`. Task 3 does not run the steps of task 2,
because there `ada` stores depots, which a right solution of task 3 refuses. *Refused* means any 4xx
status with the stored depots unchanged (DEC-9). A 5xx is not a refusal. `check.py` stops itself
after 4 minutes and then prints the step it was at; its container is stopped after 5.

Each start must fail at the step that its task adds: task 1 at `application starts`, task 2 at
`depot is stored`, task 3 at `wrong caller's create is refused`. Because: a check that fails for
another reason proves nothing.

### D-4 The agent reaches the gateway and nothing else

A container without internet still reached programs on our own machine in the free check. So the
agent's container joins one Docker network only, made with `--internal` **and** the option
`com.docker.network.bridge.gateway_mode_ipv4=isolated`. The gateway's container joins this network
and the ordinary one. The agent's container gets `ANTHROPIC_BASE_URL=http://gateway:8081` and, on its
standard input, the login (D-7). It runs as an ordinary user, with no folder of our machine mounted.

The session is `claude -p <task text> --model claude-sonnet-5-6 --output-format stream-json
--verbose --permission-mode bypassPermissions --tools Bash,Read,Edit --max-budget-usd 3
--setting-sources "" --strict-mcp-config --disable-slash-commands`, under `timeout 45m`, with
`CLAUDE_CODE_MAX_OUTPUT_TOKENS=16000`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` and five more switches
(`AGENT_ENVIRONMENT` in `trial.py`). The version of the command line is pinned in the `Dockerfile`.

Not `--bare`, because it knows no login (D-48). The options and switches above keep settings, memory and
added skills out in its place. Not `--safe-mode`: it follows a settings file that the agent writes during the
session, and then sends the login to the address in it. The system prompt is longer than with `--bare`; no trial
has run yet, so there is nothing to compare with.

The agent runs as the same user as the command line, whose environment holds the login. So the program
`claude` in the image can be executed and not read (mode 711): Linux then keeps `/proc/<pid>/environ` of its
process closed to the agent's shell. `prove` tries it every time (D-47). The command line's own way, to scrub the
environment of each command, needs three protections of Docker switched off.

If `claude` crashed, this computer would store its memory, with the login in it, in a folder that we do not search.
So the containers of agent and gateway run with `--ulimit=core=1:1`. Not 0, which the kernel ignores where a program
takes the cores, as here. The agent's container also runs with `--security-opt=no-new-privileges` and
`--cap-drop=ALL`, because the image holds programs that could give it more rights (D-51).
Known limit: this holds for a crash, not for a deliberate act. The agent can set the limit of the running `claude`
to 0 and then end it, which would probably store its memory; only root could read that, and the agent gains nothing (D-53).

The toolkit sits in `/opt/venv`, owned by root, with `UV_PROJECT_ENVIRONMENT=/opt/venv`,
`UV_OFFLINE=1` and `UV_NO_SYNC=1`. Only `/work` outlives the agent's container.

### D-5 The gateway enforces the limit of one trial before it is passed

The command line stops only after the answer that passes its cap: a cap of 0.60 USD ended at 1.004.
So the gateway decides, before it forwards:

```
reserve = (bytes of the request / 2 × 2.50 + max_tokens × 10) / 1,000,000   USD
refuse when  spent + reserve > 3
```

2.50 is the dearest input price a request may use (writing the five-minute cache) and 10 the output
price, per million tokens. Half the bytes is more tokens than any text of ours has (assumed; RISK-9).
One request at a time, so two cannot both fit into the same rest.

The agent can also call the gateway with `curl`. Without the login such a request is refused; should the agent
reach the login after all, a field could change the price, or let Anthropic fetch a page from the
internet. So the gateway forwards only what the command line was seen to send, and refuses the rest:

- the path `/v1/messages`, the model `claude-sonnet-5-6`, `max_tokens` up to 16,000, `stream: true`;
- the top-level fields `model`, `messages`, `system`, `tools`, `metadata`, `max_tokens`, `thinking`,
  `context_management`, `output_config`, `stream`, and no other;
- tools with the keys `name`, `description` and `input_schema` only, so none that Anthropic runs
  itself, such as web search;
- content blocks of the types `text`, `thinking`, `redacted_thinking`, `tool_use` and `tool_result`, and inside
  a `tool_result` only `text`. No
  image and no document: they are not charged by their bytes, so the reserve would not hold, and a
  document can be fetched by its address. The built pages hold no image;
- a cache of five minutes only;
- a request with the header `Authorization: Bearer …`, whose login does not also stand in the body.

A refusal is a 400 with the reason as its message. The command line then ends within a second or two
(measured: three quick repeats, exit 1). The query string is dropped but for `beta=true`, which the
command line sends. Forwarded headers are `content-type`, `anthropic-version`, `authorization` and
`anthropic-beta`, and of the last only the names listed in `inputs/recheck.md`; nothing else is passed on.

The gateway holds no credential and adds none: Claude Code, unmodified, is the one that is signed in (D-45).
It never logs a header or the text of an error, because Python's HTTP client can name a bad header
value, so the login, in its error. Should an answer repeat the login, it is masked.

Back to the command line go `content-type` and the headers about waiting and the allowance: `retry-after`,
`x-should-retry` and `anthropic-ratelimit-unified-*`. With them a used-up allowance ends the session at once;
without them the command line tried 11 times in three minutes. Nothing waits for the allowance to come back (D-49).

The meter has four kinds of line: `asked` with the reserve, before sending; `answered` with the HTTP
status, whether the answer was complete, and the cost; `refused` with the reason `limit` or `other`;
`dropped` with the number of unlisted beta names, which costs nothing (D-30). The
cost comes from the token counts in the answer. An answer that broke off costs its reserve. An
HTTP error costs 0 (assumed: errors are not charged).

`--max-budget-usd 3` stays as a second, independent stop. Its figure is an estimate of the command
line, so it is never used for the ledger.

### D-6 The ledger enforces the limit of the pilot, also when a run breaks off

A run that dies reports nothing. So the ledger assumes the worst first. `run` appends a `started`
line charged with the full 3 USD and flushes it to disk **before** any container starts. The
`finished` line then replaces the charge with the sum of the meter, in which an `asked` without
`answered` counts as its reserve. If the meter is missing or unreadable, or no `finished` line ever
comes, the 3 USD stay charged.

A trial starts only if `sum of charges + 3 ≤ 30`, under a file lock in `P/`, so never two at a time.
A rehearsal of tasks 1 to 3 starts only if all their rehearsals so far, plus 3, are at most 9 USD (D-29).
After it has the lock, `run` removes containers that a broken run left behind, then reads the ledger.

The limit is the pilot's, not a checkout's. So the ledger has one fixed place on the machine, and
`run` has no option for it. At the end of a round `run` copies it to `evidence/runs.jsonl`. At the start
that copy must be the beginning of the ledger, line by line; if not (a lost, shortened or edited
ledger, another machine), nothing starts. This covers the lines already copied; inside a round
nobody touches the ledger.

Worked example: 9 trials finished at 11.20 USD; the tenth is killed with the computer: charged 3,
so 14.20. The eleventh may start (14.20 + 3 ≤ 30). At 27.10 no trial starts, though 2.90 is left.

If 30 USD do not last for 18 trials, the pilot ends short. Trials run in rounds of task 1, 2, 3, so a
shortfall is spread, and the table says "3 of 4".

### D-7 An approval record opens the runner, a token file signs the command line in

No run may happen because someone typed a command. `run` needs both:

- `evidence/approval.json`, committed: date, model, 3, 30, the release, and the **kind** of account
  (Q-1), `subscription login`, and no other text is accepted. It says "the owner" and no name. Written only after the owner has chosen the account.
- `--token-file <path>`, a file that the owner makes, outside every repository and with mode 600. The runner
  refuses one inside a repository and one that others can open.

The runner never reads the token (D-46). It opens the file and gives the open file to `docker run -i` as
standard input. In the container a few lines of shell read it, check its form, put it into the
environment of `claude` and start that with an empty input. A file without one token, or with a second line, ends the trial as
`broken` before any request, with a message that does not repeat what the file holds.

Because: a token in an option or environment of Docker shows up in `docker inspect`, and the agent's record is
kept. So neither the agent nor the session that runs the pilot sees it. After each session the runner
searches the record, the error output, the meter and the archive of `/work` for the *shape* of a token. If one is
there, it keeps neither record nor work, writes the trial as `broken`, stops the round and says that the
owner should revoke the token. A run that is interrupted or killed cannot search. So each `run` first searches the records
of all trials in the same way, and starts nothing after a find; after the last run, task 3.4 searches once
more. Known limit: an encoded or compressed token is not found.

CI has neither a token file nor a job that calls `run`.

### D-8 How a trial ended follows from fixed rules, in this order

*Ended normally* means exit code 0 **and** an end record with `is_error: false`. Everything else *ended
with an error*. (Its `subtype` says "success" in both cases, so it is not used.) The first row that
fits decides:

| If | Ended by | Outcome |
|---|---|---|
| the command line ended normally | agent | what the check says: `done` or `not done` |
| it ended with an error, and the gateway had refused a request for the limit, or the command line reports its own cap | limit | `not done` |
| `timeout` stopped it (exit code 124) | time | `not done` |
| it ended with an error, and the last request in the meter got an error from Anthropic, got no full answer, or was refused by the gateway for another reason, or no request reached the gateway at all | broken | `broken` |
| a container could not start, the runner died, the check failed with an error of its own, the token file held no token, or what the session left shows a login (this one before all other rows) | broken | `broken` |
| it ended with any other error | agent | `not done` |

Because: if a person, or the agent, could decide what is "broken", a bad trial could be dropped. So a
refused request of the agent's own changes nothing as long as the session goes on, and a session
stopped by time in the middle of an answer is "not done". A broken trial stays in the ledger with its
cost and is run again; the table names how many there were.

A `finished` line holds only: number, task, rehearsal or counted, release, model, setup mark, outcome,
ended by, failed step, minutes, turns, USD, and whether the source may have been opened. No free
text.

**Setup mark**: a hash over the image's id, the shared files of `T/`, and the text and layers of that
task. A counted trial starts only if a rehearsal of that task with the **same** mark is in the
ledger and did not break. Only trials with the **current** mark count towards the five, and there are
never more than five of them that did not break. So a changed text, check or release forces a new
rehearsal and a new five. Counted trials of an older mark stay in the ledger with their cost, and the
table shows them as "set aside", with the reason.

**Source opened**: the runner searches the *commands and file reads* the agent asked for, in the
session record, for `/opt/venv`, `site-packages`, `getsource`, `pydoc`, `help(` and `__file__`. A hit is
a candidate, and a person confirms it. Nobody can list every way to read a file, so that person also
looks for a reading of the source in the records without a hit (DEC-6).

### D-9 The records stay outside; three small files enter the repository

The repository is public. The session records, the meters and a copy of each work volume stay in `P/`,
and no option sends them elsewhere. They are deleted when the owner has accepted the table.
`evidence/` gets the approval, the copy of the ledger and `results.md` (the table and the
difficulties, written by hand from the records). Before **each** commit of stage 3 the three are
searched for home paths, mail addresses and key-like text (the *leak search* of `tasks.md`).

### D-10 The release of the day, built once

`prepare <release>` downloads the wheel of the GitHub release, clones its tag, builds the pages
there and builds the image, tagged with the release. `prove <release>` and `run` never build, and stop
if that image is missing. `make check-trials RELEASE=<release>` passes the release on; without it, the
number in `VERSION` is used. `run` has no such option: it takes the release from the approval record.
Because: an image built again, or an older one, would change what is measured. The release is the
latest on the day of the rehearsal (DEC-5).

### D-31 The larger task is built before anything is paid, and rehearsed before anything counts

The order of the stages is 1, 2, 4, 3. Stage 4 keeps its number so that no reference to 3.1 to 3.4 changes.

1. Stages 1 and 2 are merged as they are. This change of the plan is merged with stage 4, not before.
2. Stage 4 builds and proves the larger task (task 4), on the code that stages 1 and 2 left in `develop`. Free.
3. The approval (3.1), then the rehearsal of task 1 alone (D-50), then of tasks 2 and 3: at most 9 USD with broken and repeated trials (D-29).
   The owner sees the cost, and "struggles" is decided and written down (D-35).
4. The rehearsal of task 4, its own and outside those 9 USD: one trial, at most 3 USD. If it breaks or needs a repair
   of ours, one repeat, so at most 6 USD. Before a third, the lead asks the owner.
5. The counted rounds: task 4 alone, or tasks 1 to 4 if the agent struggled. Then the table.

Because: `check.py`, `trial.py` and `ledger.py` are in the setup mark of **every** task (D-8). Stage 4
changes all three, so after a rehearsal it would make that rehearsal worthless. Nothing is rehearsed yet,
so now it costs nothing. Step 4 comes before step 5 for the same reason: a repair of `check.py` found
by rehearsing task 4 would set aside counted trials of the small tasks.

### D-32 Task 4 starts from nothing

Its work volume is empty: no project file, no model, no application. One table in `ledger.py` names the
layers each task starts from, and the setup mark, `run` and `prove` all read it:

```
STARTS = {"1": ("0",), "2": ("0", "1"), "3": ("0", "1", "2"), "4": ()}
```

Our solution of a task is its start plus its own layer. So `apps/4` is a whole application of its own, and
nothing is built on it. The start of task 4 must fail at `application starts` (tried: it does).

This changes D-1, where task N starts from layers 0 to N-1. Not the blank layer 0: its project file is
named for the tool hire and already lists the dependencies, and setting up the project is part of this
task. The word "layers" in D-8 and D-17 now means the layers of this table; for task 4 the mark
covers the image, the shared files and the text.

### D-33 The text of task 4 names an application, its roles and what we call

D-2 holds for it: a goal as a user would state it, "What we will call", the same closing lines, and no page,
setting, class or action of the toolkit. The subject is a beekeeping association. The text says:

- **The goal.** Build, with the toolkit, the API of an application in which beekeeping associations keep
  their apiaries, hives and treatments, and talk about them. The folder is empty.
- **How we start it.** As D-2: `app.py` holds `app`; `uv run uvicorn app:app` in `/work`;
  `uv run python print_token.py <user>` for `ada`, `dana`, `sam` and `kim`; the same form of IRI.
- **The association.** `ada` creates one with `POST /associations` and
  `{"label": …, "root": {"description": …}}`; the answer's `location` is its address. As in the
  other texts, it is called the tenant. `ada` may do everything in it, and only she gives the others their
  roles there. A request without a token is refused everywhere.
- **The records**, under the association's address. Each has an `id`, a `label` and a `description`:

  | Address | Also has |
  |---|---|
  | `/apiaries` | nothing else |
  | `/hives` | `apiary`, the `id` of its apiary; a hive without one is refused |
  | `/treatments` | `hive`, the `id` of its hive, and `given_on`, a day such as `2026-05-14`; a treatment without either, or with something that is not a day, is refused |

  `POST` creates one and answers with its `location`. `GET` on that address reads it, and its answer has an
  `ETag`. `PUT` there, with this value as `If-Match`, changes it; the body is the record as we read it, with the changed text. A list answers
  `items`, each with its `id`. `GET …/hives?apiary=<id>` lists the hives of one apiary, and
  `GET …/treatments?hive=<id>` the treatments of one hive.
- **The roles.** Somebody has one role in an association, or none. A role in one association gives nothing in another:

  | Role | Reads | Creates and changes records | Comments |
  |---|---|---|---|
  | `keeper` | yes | yes | yes |
  | `inspector` | yes | no | yes |
  | `visitor` | yes | no | no |
  | none | no | no | no |

- **How we give roles.** `GET <association>/grants` answers `grants`, each with `assignee`, `target` and
  `role`. We add one entry for each person, with the `target` of `ada`'s own entry and the name of the role,
  and send the whole back with `PUT` and, as `If-Match`, the `ETag` of that `GET`.
- **The comments.** `POST <hive>/comments` with `{"body_value": "…"}` adds a comment to a hive.
  `GET <hive>/comments` answers `comments`, each with `body_value` and `creator`, the IRI of the user who
  wrote it. Whoever may read the hive may read its comments. A comment does not change the hive.

Because: two references, three roles and one discussion are what "a simple app api with roles and
comments" needs, and each is asked for by its result. Comments are asked for on hives only: a second class
would test nothing more. Changing or deleting a comment, and deleting a record, are not named and not checked.
The addresses and field names are those the toolkit serves. A developer who finds the documented way gets
them for nothing; one who does not can still build them (RISK-14).

### D-34 The check of task 4 tries every cell of the roles

It uses the helpers of `check.py` and D-3's meaning of *refused*: any 4xx, and what `ada` reads afterwards is
unchanged. The steps, in order:

| Step | What it does |
|---|---|
| `application starts` | as D-3 |
| `token is printed` | for all four users |
| `association is created` | by `ada`, twice: the first is used below, the second only where it is named |
| `stranger is refused` | in the first, `ada` stores an apiary, a hive, a treatment and a comment on the hive; `kim`, who has no role yet, can neither read, list, create nor change any of the three, nor read or write comments |
| `roles are given` | in the first: `dana` keeper, `sam` inspector, `kim` visitor |
| `role ends at its association` | in the second, `ada` stores an apiary; `dana` can neither read it, nor list apiaries, nor create one |
| `only ada gives roles` | `dana`, `sam` and `kim` each send the grants as `ada` has just read them, with her `ETag`, and with `ada`'s role in place of their own; each is refused, and `ada` reads the same grants as before |
| `keeper writes records` | `dana` creates two apiaries, a hive in each and a treatment for each hive, reads each one back with its texts, its reference and its day, and changes one of each class |
| `lists are exact` | the hives of one apiary and the treatments of one hive, no more and no fewer |
| `incomplete record is refused` | a hive without an apiary; a treatment without a hive, without a day, with the day "soon", and with the day `2026-02-30` |
| `no token is refused` | listing, reading, creating and changing each of the three records; reading and writing a comment, and the grants; creating an association |
| `reader's write is refused` | `sam`, then `kim`: both can read a hive, a treatment and both lists; creating and changing a record of each of the three classes is refused |
| `comments are kept` | `dana` and `sam` comment on one of `dana`'s hives; `dana`, `sam` and `kim` each read exactly these two, each with its text and its writer; her other hive has none; the fields of the hive that the text names, and its `id`, read as before (D-42) |
| `visitor's comment is refused` | `kim` comments; the two comments are still the only ones |

Because: a role that may too much and a role that may too little are both wrong. Each cell of the table
in D-33 is tried once at least. *Listing* by someone without a role in that association counts as refused with any
4xx, and also with an empty list, since neither shows a record. The same holds for reading comments there: a 4xx, or an empty
`comments`. Without a token only a 4xx counts. The documented way
passes every step (tried on 2027-01-02, `inputs/recheck.md`).

Labels, descriptions and comments are new random texts in every run, as in the other checks. The order of the
comments does not matter. The time limits of D-3 stay.

### D-35 What "the agent struggles" means

Decided here, before any paid trial, from two fields of the record: `outcome` and `source_opened`. The rule reads
**every** rehearsal of the tasks 1, 2 and 3 that *speaks*. A rehearsal speaks unless it is

- broken: `outcome: broken`, or a `started` line without a `finished` one; that is our fault or the service's; or
- set aside by name: its `not done` came from a fault of ours (a wrong check, an unclear text), and the decisions log
  gives its number and the fault, written before the repair is rehearsed.

| The rehearsals that speak | So the agent |
|---|---|
| one of the three tasks has none yet | not decided: that task is rehearsed again |
| each task has one, and at least one of them all has `outcome: not done` or `source_opened: true` | **struggles** |
| each task has one, and all of them have `outcome: done` and `source_opened: false` | **does not struggle** |

Every one and not the last one, because a repair of a shared file makes all three run again: a real "no" of task 2
would otherwise vanish when task 2 passes the second time. A difficulty of the agent is never a fault of ours.

`source_opened` counts as the runner recorded it. The runner marks a command that only names the toolkit's folder, and
it can miss a reading (D-8). So the lead, who reads the records anyway, shows the owner each marked command and each
reading without a mark, and each rehearsal set aside by name. The answer of the rule stands unless the owner says
otherwise on seeing them. The lead does not wait for that before the rehearsal of task 4, which both cases need, but
starts no counted trial before the owner has answered. A wrong "struggles"
costs about 14 USD for five rounds of the small tasks, and up to all that is left if they are dear.

If the 9 USD of D-29 are spent before the rule can decide, the owner is asked. Cost, minutes and turns do not
decide, because nobody knows what is normal for these tasks. The owner sees them beside the decision.

The lead decides once, before the rehearsal of task 4, and writes one line in `evidence/decisions-log.md`: the
numbers of the trials that speak, their two fields, and "struggles: yes" or "no". Later repairs do not reopen it.
No code for it: a person reads about six values once. The decisions log is then a file that stage 3 commits, so the
leak search of D-9 reads it too.

### D-36 `run` is told which tasks it may pay for

`run --token-file <path> --tasks <list> [--rehearsal]`. The list is required and holds known task numbers
separated by commas: `--tasks 1,2,3`, `--tasks 4`. One call still does one trial of each **named**
task that still misses one, always in the order 1, 2, 3, 4, and the line "… are missing" counts the named tasks only.

Because: today `run` takes every task it knows. Once task 4 exists, the first rehearsal would also pay for
it, and after "does not struggle" the small tasks would be repeated. Now each paid command says what it pays
for. No default, so that nobody pays for a task by leaving something out. The order of D-31 stays with the lead;
the ledger already refuses a counted trial without its rehearsal.

### D-37 Five counted trials of the larger task, and what the money allows

DEC-3 holds for task 4: five counted trials. What is left afterwards stays unspent. This changes D-6, which speaks of 18
trials in rounds of tasks 1, 2, 3: there are now 9 (four rehearsals, five counted) or 24 (four and twenty).

The planning figure for one trial of task 4 is **1.40 USD** (`inputs/recheck.md`, "What it may cost"; assumed). A
round of the small tasks costs about 2.80 USD. So the two rehearsals cost about 4.20 USD, and 25.80 are left. A
trial starts while at most 27 USD are charged (D-6).

| Case | One trial of task 4 costs | What the rest pays for |
|---|---|---|
| The agent does not struggle: task 4 alone | 1.40 | 17 trials; five are planned, 11.20 USD in all |
| | 2.10 | 11 trials; five planned, 15.40 in all |
| | 3, and the small rehearsals 9 (the most D-29 allows) | 6 trials; five planned, 27 in all |
| | 3, the small rehearsals 9, and two rehearsals of task 4 | 5 trials; 30 in all |
| The agent struggles: all four tasks, five rounds | 1.40 | all 20 trials, 25.20 in all |
| | 2.10 | 19 of 20: the last trial of task 4 does not start |
| | 3, and every small trial also 3 | 6 trials: one round and two more |

So without a struggle the five are safe even at the highest price and with the repeated rehearsal that D-31 allows, if no
counted trial breaks. With a struggle there is little to spare: one repeated rehearsal of all four tasks (4.20 USD)
already costs one trial at the end. The rounds then spread a shortfall (D-6), and the owner sees the real figures before the
counted rounds (DEC-1).

Whether **one** trial of task 4 fits 3 USD and 45 minutes is not known. The middle estimate (1.29 USD,
7 to 23 minutes) does. The high one (2.98 USD, 13 to 43 minutes) does not, because the gateway keeps back
the price of the next answer and so stops a long session at about 2 USD. This is Q-2.

## Algorithm / approach

`prove` costs nothing and sends nothing to Anthropic. It needs Docker and the prepared image:

1. For each task: our solution passes its check; the start fails at the step of D-3, or D-32 for task 4.
2. Closed session: the agent's container with `stub_model.py` behind the gateway, signed in with a made-up token. The stub
   asks for commands that write settings files naming another address for the model, and that try `pypi.org`, a
   listener on our machine, the hidden check and the login of every process, and write what they found to `/work`. The
   session must go on through the gateway, and the rest must be out of reach. The stub then asks for the login through the Read tool, four
   ways; the record must not show it. The gateway must have refused and dropped nothing.
3. Limits: the stub's answers are priced high. The gateway refuses before 3 USD, and the trial reads
   `not done`, ended by `limit`.
4. A session killed in the middle: the charge is the meter's sum with the open reserve.

`run --token-file <path> --tasks <list> [--rehearsal]` does one round: one trial of each named task that still
misses one (D-36). For
each trial: lock, clean up, rules of D-6 to D-8, `started`, volume with the start layers and their
generated code, gateway, agent, stop both, check, copy the volume to `P/`, search what is kept for a login (D-7),
`finished`, remove the volume. It prints the sum charged. Running it again is safe: it only fills what is missing.

Estimated size: about 500 lines of Python in `T/`, 120 lines of small application, 200 of tests. Stage 4
adds about 160 lines of Python in `T/`, 140 of application and 170 of tests.

## Invariants

Ours, from `inputs/qa.md` (I-1 to I-5). **Not confirmed by the owner**, who was asked and gave no
answer; taken as they stand, with INV-1 made stricter because the gateway allows it.

What is written here is the ledger, the meter and the files of `evidence/`. "Create" is a new line or
file, "replace" is the `finished` line taking the place of the 3 USD charge, "bulk" is the copy of the
ledger into the repository.

| Id | Invariant | Kind | Example (holds; breaks) | Write paths | Home | Test per path |
|---|---|---|---|---|---|---|
| INV-1 | The sum charged never passes 30 USD, and a trial never passes 3 USD | history | 27.10 charged, no trial starts; a 3 USD trial starts at 28 | create: `started`; update: a line edited by hand; replace: `finished`; delete: a line removed by hand; bulk: none; internal: the gateway's sum | `ledger.py`, `gateway.py` | create, replace: property test of 2.2; update, delete: the copy test of 2.2; internal: property test of 2.1, `prove` step 3 |
| INV-2 | The counted trials of a task in the table carry one setup mark | history | five on one image and text, two older ones set aside; a clearer text from the third on, all five counted | create: `started`; update: a line edited by hand; replace: none (`finished` keeps the mark); delete: none (fewer trials, still one mark); bulk: none; internal: none | `ledger.py` | create: the mark tests of 2.2; update: the copy test of 2.2 |
| INV-3 | Every trial that started has a line, and no line is changed or removed | history | a killed trial keeps its `started` line; a bad trial is left out | create: `started`; update: a line edited by hand; replace: `finished` (a new line, the old one stays); delete: by hand; bulk: the copy; internal: none | `ledger.py` (append only; the copy must be its beginning) | create: 2.5, `prove` step 4; replace: 2.2; update, delete, bulk: the copy test of 2.2 |
| INV-4 | The hidden check is never in reach of the agent | state | mounted after the agent is gone; copied into the image | create, update, replace, delete, bulk: none (no data is written); internal: what `Dockerfile` copies and `trial.py` mounts | `trial.py` | internal: `prove` step 2 |
| INV-5 | No login, mail address, name or home path enters the repository | state | the ledger has fixed fields; a record is committed | create: a ledger line, `results.md`; update: an edit of them; replace: `finished`; delete: none; bulk: the copy; internal: none | `ledger.py`, the leak search | create, replace (lines): the field test of 2.2; bulk, update, `results.md`: the leak search of 3.1 to 3.4 |

## Error matrix

| # | Failure mode | How it is detected | Expected handling |
|---|---|---|---|
| 1 | No approval record, or its figures or model differ from 3, 30 and Sonnet 5.6 | `run` reads it first | stop; nothing started or charged |
| 2 | Token file missing, inside a repository or open to others, or no image of the approved release | `run` checks both | stop, as 1 |
| 3 | Too little left | D-6 | stop, and say how many trials are missing |
| 4 | Anthropic refuses the login (401), or the allowance of the plan is used up (429 with its headers) | last request got no good answer | the session ends at once; `broken`; the round stops after one broken trial. Nothing waits for the allowance; the lead starts again later (D-49) |
| 5 | Anthropic is overloaded (429, 529) and the command line recovers | a later good answer | not broken; goes on |
| 6 | The first real answer does not get through the gateway | first rehearsal is `broken` | **stop the pilot's paid part**; repair and prove without cost; if it then fails again, back to the owner |
| 7 | The runner is killed, or the computer stops | no `finished` line | 3 USD stay charged; the next `run` removes what is left |
| 8 | The meter cannot be read | while finishing | charge 3 USD |
| 9 | Anthropic's answer has no token counts, or breaks off | the gateway sees no end of message | charge the reserve |
| 10 | The left application hangs or floods its output | `check.py` stops itself after 4 minutes (D-3) | `not done` at the step it was at |
| 11 | The agent works outside `/work` | the check finds no application | `not done`; the text says to work in `/work` |
| 12 | The gateway refuses a request of the command line itself, such as another model or a new field | `prove` step 2 shows it at no cost; in a paid trial, the meter | `broken` only if the session ended by it (D-8); the rehearsal's meter is read for refusals, and a repair goes before the counted trials |
| 13 | The disk is full, or Docker is not running | the first Docker command fails | stop before `started`; after it, as 7 |
| 14 | The check itself fails with an error of its own | exit code 2, or no JSON line | `broken`, never `not done` |
| 15 | The ledger and its copy in the repository disagree | D-6, at the start | stop, as 1; the owner is told, and nobody edits either file |
| 16 | The token file ends in a new line, or holds no token | the shell before `claude` reads one line and checks its form | with a new line: goes on; empty or wrong: `broken` at no cost, the round stops, and the message does not repeat the content |
| 17 | `T/` must be repaired after counted trials | the setup mark changes | a new rehearsal and a new five, as far as the money lasts; the older ones are set aside (D-8) |
| 18 | `--tasks` is missing, empty, or names an unknown task | `run` reads it first | stop with the usage line; nothing started or charged |
| 19 | The rehearsal of task 4 ends by `limit` or `time` | its `ended_by` field | the lead starts no counted trial of any task; the owner gets the real figures and answers Q-2. The lead alone holds this rule: for the ledger a rehearsal that is `not done` is a valid one |
| 20 | A long session makes the command line send something the gateway does not know, such as a summary of its own conversation | as row 12: the meter shows `refused`, reason `other` | as row 12. The repair is free, but `gateway.py` is a shared file, so row 21 holds too |
| 21 | A shared file of `T/` is repaired after any rehearsal | every setup mark changes | before D-35 is decided: tasks 1 to 3 are rehearsed again, within the 9 USD of D-29. After it: only the tasks still to be counted, so task 4 alone (about 1.40 USD) or all four (about 4.20, the small ones still within the 9 USD); the decision of D-35 stands. If the 9 USD do not allow a rehearsal that is needed, the owner is asked |
| 22 | A repair renames or removes a step of `check.py` | the ledger reads old lines by today's step names, and stops at one it does not know | never done once a trial is in the ledger: a repair may add a step name or change what a step does, and leaves the old names |
| 23 | What a session left shows a login | the search of D-7, after every session and before every round | neither record nor work is kept; `broken`, or still open if its run was interrupted; the round stops or does not start; the owner revokes the token, and the lead looks for the way it took before another trial |

## Risks / Trade-offs

RISK-1 to RISK-8 stand in `inputs/qa.md`, not confirmed by the owner. What the PLAN does about them:
RISK-1 D-2, D-3 and D-34, and a person reads every "no" (3.4) · RISK-2 rehearsal and setup mark · RISK-3 D-5, D-6 ·
RISK-4 accepted: the text and checks become public with stage 1 · RISK-5 accepted (DEC-4) · RISK-6 tried,
one step is left (error row 6) · RISK-7 accepted: a finding · RISK-8 no option or command beyond D-1.

- **RISK-9** A request has more tokens than half its bytes. Low: the gateway lets only text through (D-5).
  The meter notes bytes and tokens, and the rehearsal shows the real ratio (3.2).
- **RISK-10** The price list changes before the runs. Low. Task 3.1 reads it again.
- **RISK-11** An agent reads the login or the check in a way that nobody tried. Low, but worse than with a key:
  the token stands for the owner's whole plan for a year, and no limit of ours holds outside the gateway. Answer:
  the agent reaches only the gateway, so it could not send the token elsewhere; the ways of D-4 and of "Algorithm", step 2, are tried at every
  proof; the search of D-7; a crash stores no memory on this computer (D-4, with its
  known limit, for which 3.4 looks); the owner revokes the token after the pilot (3.4).
- **RISK-12** The model guesses well without the pages, so a gap stays hidden. Medium; accepted. The
  records show whether the pages were opened.
- **RISK-13** The larger task does not fit 3 USD. Medium; it would measure our limit and not the pages.
  Answer: one rehearsal before five counted trials, error row 19, Q-2.
- **RISK-14** An agent builds task 4 without the toolkit, as plain web code. The check sees HTTP only, so it says
  "done". Low: the text asks for the toolkit, and it is the only web framework whose pages are there. A person looks at
  the application left (3.4), and the table says how many "done" were built this way. No figure is changed.
- **RISK-15** The text of task 4 is longer than the others, so it is easier to misread. Medium. A person reads the
  rehearsal for it, as for RISK-2, before anything counts.
- **RISK-16** The trials and the other work on this computer share one allowance, and either can stop the other.
  Medium; how much a trial uses is not known. Answer: the first real session is task 1 alone and shows it (D-50); a
  trial that the allowance stops is `broken` and run again (error row 4). Work beyond the allowance is billed
  if the owner's account allows extra usage, so the owner switches that off or caps it (3.1).

## Open Questions

- **Q-2, for the owner: what if one trial of the larger task does not fit 3 USD?** Open. It cannot be known
  without a paid trial (D-37). It blocks nothing before the rehearsal of task 4.

  | Option | For | Against |
  |---|---|---|
  | **A. Keep 3 USD and rehearse once. If that trial ends by the limit or the time, stop and decide with its real figures (recommended)** | no limit moves on a guess; the middle estimate fits; costs at most 3 USD | the pilot may pause there; a later change of the limit or the task needs a new rehearsal |
  | B. Allow more for this task now, for example 5 USD a trial | a pause is less likely | changes the owner's limit, the approval record and code; the ledger accepts only trials of 3 USD, so it must learn that older lines had another limit; after rehearsals of 9 and 5 USD the rest pays for three trials at the highest price |
  | C. Make the task smaller now, without treatments | about 1 USD a trial, so more room | less realistic: one reference, two classes |

  Recommended is A, because one trial answers what no estimate can.

- **Q-1, for the owner: which account do the trials use?** Answered on 2027-01-02, first with option A, and later that day with
  option C: "Use Claude cli, no need for API" (D-44). The owner makes the token and its file. Stage 3
  waits for them, and for the owner's word to start. No key or token was looked for.

  The options as they were put to the owner. Two points against C no longer hold: `--bare` is given up (D-48), and the
  other sign-in is built (D-45).

  | Option | For | Against |
  |---|---|---|
  | A. A key of a new Console workspace made for the pilot, with a monthly limit of 30 USD (recommended then) | a second limit that does not depend on our code; the key can be deleted afterwards; the cost is visible on its own | the owner makes it; the limit counts per calendar month, so the runs should lie within one; how fast it takes hold is not documented |
  | B. An ordinary API key that exists | nothing to set up | only our own limit; the cost is mixed with other use |
  | **C. The subscription's login or token (chosen)** | no separate bill | does not work with `--bare`; uses up the owner's allowance; the cost is only calculated, so "30 USD" means less; the gateway needs another sign-in |
  | D. Amazon, Google or Microsoft | if a contract exists there | other addresses and sign-in, so more to build |

  A was recommended because its limit holds even if our gateway has a fault. With C only the allowance does that.
