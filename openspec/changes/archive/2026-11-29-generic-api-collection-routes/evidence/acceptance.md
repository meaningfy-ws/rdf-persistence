# Acceptance of generic-api-collection-routes

Pending: the developer's verdict. The acceptance demo (the referrers page, a cascade delete and a
batch that moves a book between shelves, on the toy service) is offered with the final summary of
the epic session, 2026-11-29.

What stands in for it until then: every scenario of the spec delta passes as a unit and a feature
test on the fakes; the referrers with a hidden referrer, a refused cascade and the batch move (and
its stale-version refusal) pass on Fuseki (tasks 1.7, 2.6).
