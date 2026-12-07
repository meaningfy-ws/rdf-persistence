# Read cost of the slot rules (RISK-4, task 2.3)

Result: with `slots` the read cost is at most +9.5 % of the cost without, below the +20 % limit.

## Method

- Service: the toy library on the testkit fakes (in-memory store, no containers), one process, one
  event loop, requests through `httpx` against the ASGI app.
- Data: one tenant, 200 books made through the REST route (each with `published` set and one
  chapter holding one note).
- Policies: the slot policy file `tests/fixtures/library/library.slots.policy.yaml` with its `slots`
  (rules for `Book.published` and `Chapter.notes`), and the same file with `slots` removed and the
  same roles.
- Reads, each as a reader (Rita, who is hidden `published` and the notes) and as a librarian (Ada,
  who sees everything): `GET` of one book (JSON) and `GET` of the book listing, which answers its
  first page of 50 items (the default page size; the other 150 are not fetched).
- Per cell: one warm-up request, then 20 timed requests; the median is reported.
- The policy without `slots` ran first, then the policy with `slots`, each on a fresh service.
- Script: `temp/read_cost.py` of the stage worktree (not committed), run once.
- Machine: shared (other sessions were running), so absolute numbers are noisy; the ratio is the
  evidence, and a difference of a few percent either way is noise.

## Numbers (median of 20, milliseconds)

| Read | Caller | Without `slots` | With `slots` | Ratio |
|---|---|---|---|---|
| GET one book | reader | 18.3 | 18.8 | 1.03 |
| GET one book | librarian | 18.6 | 17.9 | 0.96 |
| Listing, 50 items | reader | 1614 | 1767 | 1.09 |
| Listing, 50 items | librarian | 1600 | 1736 | 1.09 |

## Reading

The largest cost is the listing, +9 % for both callers (the librarian pays it too, so the cost is not
the pruning of hidden values alone; the cause was not investigated). A single GET is
within noise. Both are under +20 %: no code was tuned and the lead has nothing to ask the owner.
