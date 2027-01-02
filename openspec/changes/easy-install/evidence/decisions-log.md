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
- 2027-01-02, D-13 added after the gate, from the newest test run: with FastAPI 0.170 or later a service
  answers `HEAD`. The proposal says that no runtime behaviour changes but the missing client's error;
  this is the second exception, brought by the application's FastAPI and not by a change of ours. The
  lead kept the range open (DEC-4); the coordinator hears of it in the report.
