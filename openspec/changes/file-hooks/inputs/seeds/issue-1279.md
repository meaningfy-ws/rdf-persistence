<!-- SECONDARY INPUT: issue 1279 of meaningfy-ws/rdf-persistence, as read on 2026-12-29. Verbatim. Never groomed. -->

# Files: tell an after_commit callback what the aggregate was before the commit

## What is missing

An `after_commit` callback gets a `FileCommit` with the tenant, the aggregate, the version, the
principal and the change (`upload`, `replace`, `document`). It says nothing about what the aggregate
was before the commit.

## Why it matters

A service that follows a file often has to act on what the change left, not only on what it reached.
Example: a file names the edition it belongs to. `PUT {member}` moves it from edition A to edition
B. The callback reads the aggregate, finds B and refreshes B. Nothing tells it to refresh A, which
has just lost the file.

An aggregate validator does see `old` and `new`, but it runs before the commit, so it may not act,
and there is no safe way to hand what it saw to the callback of the same request.

## Proposal

Give the callback the aggregate as it was before the commit, or enough to read it: for instance an
optional `previous` on what the callback receives (absent for an upload). The write already reads the
old aggregate, so no extra read is needed.

A removal calls no callback today. The same reasoning applies there, with only a "before" and no
"after"; it may be worth deciding both together.

Seen on v0.42.1.

