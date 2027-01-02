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
