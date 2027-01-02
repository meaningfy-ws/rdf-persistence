# Decisions log of easy-install

- 2027-01-02, PLAN derived in a planning session, from the coordinator's brief. The owner had decided:
  no upload before 1.0; newer untested versions allowed, with a nightly test and quick repairs; the S3
  client optional in stage 1; the documentation on GitHub Pages. D-1 to D-13 of `design.md` are the
  lead's decisions, taken by recommendation as the brief asks, not the owner's.
- 2027-01-02, `skip_specs: true` removed from `.openspec.yaml`: the change now has its spec deltas.
- 2027-01-02, INV-1 and INV-2 (I-3 and I-2 of `inputs/qa.md`) confirmed by the lead (D-12).
- 2027-01-02, appetite MEDIUM: the spec deltas were written inline; the attack and the gate were given
  to independent readers, as the brief asks.
- 2027-01-02, the start of the build: after `file-hooks` is merged, by the coordinator's brief. It is
  task 0.1, not a `Starts after:` line, because the PLAN itself did not have to wait.
- 2027-01-02, after the gate, DEC-1 rewritten from the owner's second answer (`inputs/qa.md`, Round 2):
  the toolkit installs from its GitHub repository, and a package index is an open decision, no longer
  planned for 1.0. DEC-5, DEC-10 and the No-gos follow in wording. No task was added or removed; 2.1 and
  2.3 also take the mention of PyPI out of three sentences and one comment. Not gated again.
- 2027-01-02, after the merge of `develop` at `49a84f099`: release 0.45.0 is out, so DEC-10 and the list
  for task 0.1 name it. Pull request 1418 gave the nightly's generator job 90 minutes, was 45: the delta
  of `rp-developer-checks` keeps that, and `version-set`, which runs the same lane, gets the same limit,
  was 60 (D-4, task 1.3).
- 2027-01-02, D-13 added after the gate, from the newest test run: with FastAPI 0.170 or later a service
  answers `HEAD`. The proposal says that no runtime behaviour changes but the missing client's error;
  this is the second exception, brought by the application's FastAPI and not by a change of ours. The
  lead kept the range open (DEC-4); the coordinator hears of it in the report.
