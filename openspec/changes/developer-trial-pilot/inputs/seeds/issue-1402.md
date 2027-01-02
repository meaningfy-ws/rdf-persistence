<!-- SECONDARY INPUT: issue 1402 as it stood on 2027-01-02, without its footer. Never groomed. The EPIC
     (../../proposal.md) is the shaped truth. -->

# test: measure the developer experience with a fresh developer and the docs alone

Part of #1401.

## The need

The docs hold about 17,000 lines of tutorials and how-to pages, and the examples are tested. That shows that our own code works. It does not show that a developer who has never seen the toolkit can finish a task with it.

## Proposal

A fixed set of tasks, given to a fresh developer who has the documentation only. Most runs use a coding agent in a clean session, because that is cheap to repeat, and coding agents are users of the toolkit too. Two or three human developers do the same tasks once, to check that the agent's difficulties are the ones people have.

Tasks, from easy to hard:

1. Serve a first API for a class of the developer's own.
2. Add a second class with a reference, and list by it.
3. Restrict who may write one class.
4. Change the model and migrate stored data.
5. Replace the in-memory store with a real one.
6. Move the application to the next toolkit version.

For each run, record: was the task done (a hidden test decides), time, wrong turns, error messages met, and whether the developer had to read the toolkit's source code. Reading the source means the documentation failed.

Each repeated difficulty becomes one change to a page, an error message, a default or the API. The change is kept if fresh runs do better, also on a task that was not used to find it.

## Done when

The six tasks run with one command, each has a hidden check, and a first table shows where fresh developers fail.

## Notes

- Model runs cost money: they run on demand, under a ceiling, never on push.
- The runner in Skillery (`tools/scenario_run.py`) already does isolated runs, approvals and records. Check whether it can be reused before building one.
