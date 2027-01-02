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
