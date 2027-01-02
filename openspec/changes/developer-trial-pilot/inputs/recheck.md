<!-- SECONDARY INPUT: what was looked up while shaping, 2027-01-02, `develop` at ac12ac7db (release
     0.44.0). Never groomed. No model was run for it. -->

# What was checked

## Cost

Prices of Anthropic's public list, read on 2027-01-02 at
<https://platform.claude.com/docs/en/about-claude/pricing>, in USD per million tokens:

| Model | Input | Cache write, 5 min | Cache write, 1 hour | Cache read | Output |
|---|---|---|---|---|---|
| Sonnet 5.6 | 2 | 2.50 | 4 | 0.10 | 10 |
| Opus 5.6 | 4 | 5 | 8 | 0.20 | 20 |

Measured: earlier cold reads of this project, in which a fresh agent carried out a tutorial from
the built pages. The token counts come from their session records, priced with the list above.

| Date | Model | Turns | Cost, USD |
|---|---|---|---|
| 2026-12-04 | Sonnet 5.5 | 14 | 0.34 |
| 2026-12-04 | Sonnet 5.5 | 13 | 0.37 |
| 2026-12-05 | Sonnet 5.5 | 11 | 0.32 |
| 2026-12-26 | Sonnet 5.6, one page | 14 | 0.28 |
| 2026-12-08 | Opus 5.5 | 28 | 1.08 |
| 2026-12-09 | Opus 5.5, a longer tutorial | 38 | 1.54 |

Each took 1 to 4 minutes. They followed a page; a trial task has to find its own way, so it costs
more. **How much more is assumed**, nobody has measured it: twice for task 1, three times for
tasks 2 and 3, which makes one round of the three tasks 2 + 3 + 3 = 8 times a tutorial run.

| | Sonnet 5.6 | Opus 5.6 |
|---|---|---|
| One tutorial run (rounded mean) | 0.35 | 1.31 |
| One round of three tasks (× 8) | 2.80 | 10.48 |
| Pilot: 1 rehearsal round + 5 counted rounds | **16.80** | 62.88 |
| The same with 3 counted rounds | 11.20 | 41.92 |
| The same with 10 counted rounds | 30.80 | 115.28 |

Lower bound on Sonnet, if every task costs no more than the tutorial: 18 × 0.35 = 6.30 USD.
Upper bound with a cap of 3 USD per run: 18 × 3 = 54 USD, which a ceiling cuts off earlier.

## How many repeats say something

If all runs of a task succeed, the true success rate can still be lower. The lowest rate that
five successes leave plausible (95 %, one-sided) is 0.05^(1/5). The last two columns are the chance
of seeing a difficulty at least once.

| Repeats | All succeed: true rate is at least | Difficulty that hits half the runs | Difficulty that hits one run in five |
|---|---|---|---|
| 3 | 37 % | 88 % | 49 % |
| 5 | 55 % | 97 % | 67 % |
| 10 | 74 % | 99.9 % | 89 % |

So five repeats find the common difficulties. They do not give a percentage to publish or to
compare two releases with.

## The runner in Skillery

Read: `tools/scenario_run.py` and `tools/scenarios/` of the public repository
`meaningfy-ws/skillery`, about 2,000 lines.

| It has | Fits the pilot? |
|---|---|
| A dated approval row with runs, cap per run and ceiling; no row, no run | yes, the form is taken over |
| A spending cap per run, passed to the model's command line | yes |
| An append-only record with cost, tokens, model and status; refuses in CI | yes, the form is taken over |
| A check that runs after the session, outside its work folder | yes, the idea |
| Approvals, records and covered skills looked up in Skillery's own folders; installs Skillery's plugins | no: fixed to that repository |
| Isolation by an empty home folder and a list of allowed commands | no: a session that may run Python can read the whole disk, so also our checkout and the hidden checks |
| Refuses free use of the shell | no: a developer needs it |

Using it would mean changing another repository in three places: the paths, the isolation and the
rule on the shell.

## What can be kept out of reach

- **Our checkout and the hidden checks: yes,** if the session runs in a container that holds
  neither. Docker is present on the machine; running the model's command line inside it was not
  tried.
- **The source on GitHub: yes,** if the container reaches the model's service only. The model's own
  web search and page fetch must be off too, because the search runs outside the container.
- **The installed package: no.** Python packages are installed as source. It can only be noticed,
  from the commands and file reads in the session's record.
- **What the model learnt in training: no.** The repository is public, and so are its examples and,
  once committed, the hidden checks.

## The documentation and the tasks

- The documentation is not online yet; the built site is a folder of HTML pages
  (`make build-docs`).
- The pages use books and libraries throughout, so a task about books could be copied. The words
  tool, depot and hire appear in no example.
- Task 1: `tutorials/first-api.adoc`. Task 2: `howto/model.adoc` and the filters in
  `reference/http-api.adoc`.
- Task 3: no page answers it directly. Roles apply to the system, a tenant or one aggregate, not to
  a class (`howto/access.adoc`, "Define the roles"). The documented way is a rule in Python on the
  writes of that class, which receives the caller ("Enforce your own rules on aggregate writes").
  Its refusal is 422, or 409 with a problem of one's own, not 403. Found by reading; not tried.

## Easy install (issue 1403, draft pull request 1409)

Its two stages change which versions of other libraries are accepted, give every page the same git
tag and put the documentation online. Nothing in them changes how the three tasks are solved once
the toolkit is installed.

# What was tried while planning, 2027-01-02

Free checks only: no model answered. The *stub* below is a small local program that answers like
the model's service, with token counts of our choosing. Claude Code 2.1.358, Docker, release
0.44.0. The scripts were thrown away; `design.md` says what is built. This section replaces "not
tried" in the sections above.

## The model's command line in a closed container

| Tried | Result |
|---|---|
| Claude Code in `python:3.12-slim` on a Docker network without internet, its service address (`ANTHROPIC_BASE_URL`) set to the stub | runs; one shell command was asked for and carried out; the end record carries the cost |
| From the same container, `pypi.org` | not reachable, not even its name |
| From the same container, a program listening on our own machine | **reachable** on a plain `--internal` network |
| The same with the network option `com.docker.network.bridge.gateway_mode_ipv4=isolated` | refused; another container on the network is still reached by name |
| Command line, then a small gateway in a container of its own, then `api.anthropic.com`, with a made-up key | 401 from Anthropic: the way is open, only a valid key is missing |
| Pinned install (`install.sh` with the version as its argument) in the image | installs 2.1.358 |

So one real answer through the gateway is the only part not seen. Only a paid run can show it.

## The limits

| Tried | Result |
|---|---|
| `--max-budget-usd 0.60`, each answer priced 0.502 USD | stopped **after** the second answer, at 1.004 USD; ends as `error_max_budget_usd` |
| The same with 1.10 | stopped at 1.506 |
| The session killed in the middle of an answer | no end record, so no cost |
| `CLAUDE_CODE_MAX_OUTPUT_TOKENS=16000` | every request asks for at most 16,000 tokens; without it 128,000, which is up to 1.28 USD for one answer |
| The fields of the requests, in a session of three | `model`, `messages`, `system`, `tools`, `metadata`, `max_tokens`, `thinking`, `context_management`, `output_config`, `stream`; tools carry `name`, `description`, `input_schema`; the cache is the five-minute one |
| A gateway that reserves the highest price of an answer before it forwards the request, limit 1.00 | six answers, 0.912 USD; the seventh was refused before it was sent |
| How the command line ends after such a refusal (400) | three quick repeats, then exit 1 with `is_error: true`, within about a second; a normal end is exit 0 with `is_error: false`; `subtype` says "success" in both |
| Headers and address of a request | sign-in in `x-api-key`; also `anthropic-version`, `anthropic-beta`, and some about the client; the address is `/v1/messages?beta=true` |
| Names in `anthropic-beta` | `claude-code-20250219`, `interleaved-thinking-2025-05-14`, `context-management-2025-06-27`, `per-turn-control-2026-07-01`, `thinking-token-count-2026-05-13`, `effort-2025-11-24`, `thinking-display-updates-2026-08-18` |
| Images in the built pages of 0.44.0 | none |

## Which accounts can pay

Read on 2027-01-02 at <https://code.claude.com/docs/en/authentication>,
<https://code.claude.com/docs/en/llm-gateway> and Anthropic's pages on workspaces:

- A gateway may hold the provider's key, so that the developer's side never has it.
- A Console workspace has keys of its own and can have a **monthly** spend limit. How fast the
  limit takes hold is not stated.
- A subscription login or its long-lived token (`claude setup-token`) also works for scripts, but
  not in the command line's bare mode, which we use to keep settings and memory out. Its runs use
  up the subscription's allowance, and the cost shown is only a calculated figure.
- Amazon, Google and Microsoft sell the same models under their own addresses and sign-in.

No key was looked for, read or used.

## The tasks can be solved by the documented way

One throwaway application with the classes tool and depot, written from the pages, was started in a
container without any network and checked over HTTP:

| Task | Result |
|---|---|
| 1 | tool created (201) and read back; without a token 401 |
| 2 | listing with `?depot=<IRI>` gave the one tool of that depot and not the other |
| 3, with the rule of `howto/access.adoc`, "Enforce your own rules on aggregate writes" | the wrong caller's create and replace: 422, the list of depots unchanged; the right caller's: 201 and 200; both wrote tools |
| 3, without the rule | the wrong caller's create 201 and replace 200, so the check says no |

- **The rule receives who the caller is (an IRI), not the caller's roles.** So task 3 names a user,
  not a role. That no page shows a rule by role is itself worth noting as a difficulty.
- The rule does not run on a delete, which has rules of its own. So the task says "create or
  change", and the check does not delete.

## The toolkit and the pages without internet

- The wheel of the release holds no example, documentation page or test. Installed in an
  environment outside the work folder, with `UV_OFFLINE=1` and `UV_NO_SYNC=1`, `uv run rp-generate`
  and the server run without a network, in a project with no lock file.
- The first tutorial installs from a git tag, which a closed container cannot do. So the task text
  says that the toolkit is installed and nothing can be downloaded.
- The pages of the release build from a clone of its tag (`npm --prefix docs ci`, then
  `make build-docs`): 15 MB.

# What was tried for the larger task, 2027-01-02

Free checks again: no model answered, no network, the image of release 0.44.0. The files were thrown
away.

## It can be solved by the documented way

One application for beekeeping associations was written from the pages, 136 lines in four files, copied
into an **empty** `/work` and called over HTTP. Before the copy, `uv run uvicorn app:app` in the empty
folder ended with an error, so the start fails as it should.

| Tried | Result |
|---|---|
| `uv run rp-generate` in the filled folder | ends well in 4 seconds |
| A person without a role lists and creates apiaries | 404 and 404 |
| Three persons get the roles `keeper`, `inspector` and `visitor` through `<association>/grants` | 200 |
| The keeper creates apiaries, hives and treatments, and changes a hive | 201 and 200 |
| `hives?apiary=<id>` and `treatments?hive=<id>` | the one right entry each |
| A treatment without a hive; with the day "soon" | 422 and 422 |
| Inspector and visitor read a hive, create an apiary, change the hive | 200, 403, 403 |
| Keeper and inspector comment on a hive; the visitor does | 201 and 201; 403 |
| The visitor reads the comments | each with `body_value` and `creator`; two readings are equal |
| Comments without a token | 401 |
| A person without a role reads, lists, creates and changes each of the three classes, and reads and writes comments | 404 each time |
| The keeper of one association does the same in another one | 404 each time |
| Keeper, inspector and visitor send the grants with the creator's role in place of their own, and the right `ETag` | 403 each |
| Keeper creates and changes each of the three classes; inspector and visitor try | 201 and 200; 403 each time |

It needs the annotation `rp_policy` with the action `annotate` (`howto/access.adoc`, "Define the roles";
`howto/discussion.adoc`, "Who may comment"), the module `rp_discussion`, whose routes the service then
serves by itself (`howto/serve-collaboration-routes.adoc`, "Comments"), and the path of the generated
roles file as `rules` of `install_service`. No Python of one's own decides anything.

The words hive, apiary, beekeeping, keeper and visitor stand in no page and no example.

## What it may cost

**Assumed**, because no model run was made. Two ways to estimate, both with the prices above:

1. *As before, by a factor:* four times a tutorial run, 4 × 0.35 = **1.40 USD**. (Task 1 has the factor
   2, tasks 2 and 3 the factor 3.)
2. *By tokens.* Each request reads the whole conversation from the cache (0.10 per million), what is new
   is written to it once (2.50), and the answers cost 10.

   | | Requests | Conversation, start to end | Read | Written | Answers | USD |
   |---|---|---|---|---|---|---|
   | Small | 45 | 10,000 to 80,000 tokens | 2.0 M | 80,000 | 22,500 | 0.63 |
   | Middle | 80 | 10,000 to 130,000 | 5.6 M | 130,000 | 40,000 | 1.29 |
   | Large | 150 | 10,000 to 200,000 | 15.8 M | 200,000 | 90,000 | 2.98 |

   The same sum for a tutorial run (13 requests, up to 60,000 tokens, 8,000 of answers) gives 0.28 USD;
   measured were 0.28 to 0.37.

*Where the limit really bites.* The gateway keeps back the highest price of the next answer: half the
bytes of the request at 2.50 per million, and 0.16 for 16,000 tokens of answer. At about 3.5 bytes per
token (assumed):

| Conversation | Bytes of the request | Kept back | So the trial can spend, of 3 USD |
|---|---|---|---|
| 80,000 tokens | 280,000 | 0.51 | 2.49 |
| 130,000 | 455,000 | 0.73 | 2.27 |
| 200,000 | 700,000 | 1.04 | 1.96 |

So the middle case fits with room, and the large one is stopped at about 2 USD as "not done".

*Time.* Earlier sessions needed 5 to 17 seconds per turn. 80 turns then take 7 to 23 minutes, 150 turns
13 to 43. Both are under 45 minutes, the last one only just.

*Reading.* The nine pages that the documented way touches hold about 630,000 bytes of HTML. An agent
that reads them all unfiltered is in the large case before it writes a line.

# The login in place of the key, 2027-01-02

Free checks: Claude Code 2.1.358 with a made-up token in `CLAUDE_CODE_OAUTH_TOKEN`, the stub as the model's service,
the image of release 0.44.0. No real login was looked for, read or used.

## How the command line behaves

| Tried | Result |
|---|---|
| With `--bare` | exit 1, "Not logged in", no request |
| Without it | works; only `POST /v1/messages?beta=true`, and only the gateway is contacted |
| The same without `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` | also looks for `api.anthropic.com` and sends `HEAD /api/hello` |
| Names in `anthropic-beta`, beside those above | `oauth-2025-04-20`, `mid-conversation-tool-changes-2026-07-01` |
| Without `ENABLE_TOOL_SEARCH=false` | a tool carries `defer_loading`, which the gateway refuses |

Settings, instructions, hooks and a tool server were planted where the command line looks for them:

| Form | First request, bytes | Planted files | A settings file written during the session |
|---|---|---|---|
| `--bare` (with a key) | 4,292 | stay out | not tried |
| no option | 19,557 | get in | not tried |
| `--safe-mode` | 16,450 | stay out | **followed**: the login goes to the address in it |
| the options of D-4 | 15,449 | stay out | not followed |

## Can the agent reach the login

| Tried | Result |
|---|---|
| `/proc/*/environ` from Bash, `claude` readable (mode 755) | **reached** |
| The same, `claude` execute-only (mode 711) | not reached |
| Memory of the process, `ps`, files, the Read tool also by links, a loop of 14 seconds | not reached |
| The documented scrub of the environment | needs bubblewrap and socat, and seccomp, AppArmor and the protected system paths of Docker off; it also switches `bypassPermissions` off |

## Limits and errors

| Tried | Result |
|---|---|
| Dear answers | the gateway refused after 2.916 USD; the command line's own sum is equal to the meter's |
| 429 with the headers of a used-up allowance (their values assumed) | ends in 0.4 seconds, exit 1 |
| The same with those headers dropped | 11 tries in 178 seconds |
| A short 429 with `Retry-After: 1`, twice | recovers |
| 401 | one repeat, exit 1 after 2.3 seconds |
| A request with the token in its body | refused, four tries, exit 1, nothing forwarded; the record and `/work` still held it, so they are searched too. An encoded token is not found |

Only a real login can show whether the service accepts this way, its real headers, how much of the allowance a trial
uses, and whether the account changes the prompt or the tools.
