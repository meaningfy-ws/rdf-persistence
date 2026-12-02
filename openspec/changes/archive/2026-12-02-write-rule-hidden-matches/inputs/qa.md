# Q&A record of write-rule-hidden-matches (secondary; never deleted or groomed)

The planner ran as a subagent and could not ask the owner. Each question gives the context, the
options read from the code, the one recommended and why, and the evidence. Every answer is
**proposed by the planner on 2026-12-01, provisional; the owner decides at review**. Code facts:
[leak-analysis.md](leak-analysis.md) §1 (read on `develop` at `b57109fbb`).

## Round 1 (2026-12-01): the shape of the answer

**Q-1 How does a rule learn that matches were hidden?** Today `reader.find` drops what the writer
may not read, silently (#652). The answer must not become catalogue-port's text oracle
(leak-analysis §3).
- a. `find` returns its list plus a hidden count (a result object). Breaks every rule's
  `for iri in await reader.find(...)`, and the count follows any filter, `Contains` included: the
  caller probes hidden text letter by letter.
- b. A sibling `count(cls, **equals)` giving readable and hidden counts, any equality filter, no
  `Contains`. Still a dictionary probe: a uniqueness rule on a body value tells the caller whether a
  hidden aggregate holds its guess.
- c. As b, but only IRI values. A body IRI the caller picks still probes what hidden aggregates
  refer to.
- d. A new reader call bound to the root the rule guards: "does an aggregate of class C that the
  writer may not read refer to this root by slot s?". It takes no value; the root is the one the
  caller writes (`new.id` on a write, `old.id` on a delete).
- e. Nothing in code; document that a rule cannot fail closed.
**Recommended: d.** The only option where the caller chooses nothing that is asked; it reveals what
`referrers.hidden_count` already reveals about an aggregate the caller may read, plus a class and
slot the consumer's code chose (leak-analysis §3). It answers #652's second ask exactly. → DEC-1.

**Q-2 A yes/no, or a number?**
- a. A yes/no (`True` when at least one).
- b. The number of hidden referrers of that class and slot.
**Recommended: a.** Failing closed needs only "any"; a number narrowed by class and slot says more
than `referrers` does (its count ignores narrowing). → DEC-2.

**Q-3 Narrow by class and slot?** `referrers` keeps its hidden count the same whatever the
narrowing, so a caller cannot learn the class or slot of a hidden referrer
(`collaboration.py` l.120-127).
- a. Class and slot, both required: the rule asks exactly what it refuses on.
- b. Class only: any slot of that class.
- c. Neither: any hidden referrer at all, as `referrers` counts.
**The trade-off, plainly:** with a, a refusal tells the writer more than `referrers` ever does:
"a hidden aggregate of class C refers to your root by slot s", where `referrers` tells only "n
hidden aggregates refer to it", never their class or slot.
**Recommended: a, accepting that.** The class and slot are fixed in the consumer's code; the writer
cannot vary them to probe, unlike a `referrers` caller who picks the narrowing. With b or c an
unrelated hidden referrer (a comment, a link by another slot) refuses the write, so consumers would
not use it. A comparable class leak is already accepted for collections (access-control.adoc
l.221-223). → DEC-3.

**Q-4 What about roots changed earlier in the same unit of work?** `find` leaves out removed roots
and roots collected earlier (stale in the store).
- a. Leave out the removed ones; judge a collected one by what the store holds (fail closed: it may
  refuse when the unit of work had just re-pointed it).
- b. Same as `find`: leave out removed and collected ones (fail open for a hidden root the unit of
  work changed).
**Recommended: a.** The call exists to fail closed; a hidden root the same writer changed is
near-impossible (`modify` implies `read`), so the over-refusal costs nothing in practice. Limits:
"fails closed" holds for a referrer re-pointed *away* earlier; any referrer the same unit of work
changed earlier and that stands on the root (moved there, or edited while there) is missed by both
calls, but only that writer can do it and it may read what it wrote (RISK-7). Write transformers run at plan time with an empty context, so they judge every
referrer as stored. → DEC-4.

**Q-5 Which readers get it?** One `_Reader` serves aggregate validators, delete validators and
write transformers (leak-analysis §1).
- a. All three, each bound to its root.
- b. Validators and delete validators only; the transformer's reader raises.
**Recommended: a.** One protocol, no special case; the call sites all know the root. → DEC-5.

**Q-6 Guard the answer until the commit?** `GuardContext.rely_on_absent` can fail a commit if a
matching root appears meanwhile.
- a. No guard, as `find`: one query, read as committed.
- b. When the answer is no, rely on the absence until the commit.
**Recommended: a.** The rule runs on this side only: a referrer created or moved into the refusing
state after the commit is never checked anyway (user-manual/access.adoc l.404-407), so the guard
closes a millisecond window and leaves the larger one. → DEC-6.

**Q-7 Order and overlap with catalogue-port (draft PR #654).**
- a. Land this first: SMALL, security-relevant, ready now; catalogue-port rebases.
- b. After catalogue-port: that is LARGE, staged, and waits on `framing-and-context-fixes`.
**Recommended: a.** File overlap is small: both add to the hidden-things table of
`architecture/access-control.adoc` (a row each). catalogue-port's task 2.3 routes `Session.find`
through its Catalogue "unchanged" (port parity); this change's test of a hidden referrer through
the real reader then guards that the port keeps ignoring access there (RISK-2). Neither touches the
other's spec requirements (catalogue-port: `rp-catalogue`, `rp-metamodel`, new `rp-service-api`
listing requirements; this: one new requirement each in `rp-service-api`, `rp-testkit`,
`rp-access`). Also before `module-size-and-layers` (row 35, merges last). → DEC-7.

**Q-8 Risks (R-0002): what outside this work could change, who is hurt, what we do.**
- What could change: (i) catalogue-port makes `Session.find` filter by access; (ii) a consumer
  implements `AggregateReader` itself and its type check fails on the new method; (iii) a consumer
  passes the hidden answer into its problem's text or a transformer's output.
- Who is hurt and how badly: (i) every rule using the call fails open again, silently (high, the
  very bug); (ii) a consumer's CI goes red at upgrade (low, typing only); (iii) the writer learns
  the bit the refusal already tells (none extra).
- Options: mitigate (i) with a test through the real reader (recommended), (ii) with a CHANGELOG
  line marking the protocol change; accept (iii) and document it.
**Recommended: mitigate (i) and (ii), accept (iii).** → RISK-1 to RISK-4 in `design.md`.

**Q-9 What must the EPIC prove (test-scenario interview)?**
- a. The issue's reproduction refused over HTTP; a hidden referrer by another slot or class does
  not refuse; a readable one is not reported as hidden; a write with no caller answers no; a
  removed hidden referrer does not count; the call refuses a dotted slot, a slot not taking an IRI;
  the fake answers as the real reader (conformance).
- b. a, plus a timing guard.
**Recommended: a.** One query like `find`; no new cost to pin. → `features/`, `design.md` tests.

## Round 2 (2026-12-01): names and the testkit

**Q-10 The call's name.**
- a. `any_hidden_referrer(cls, slot)`: reads as the question it answers.
- b. `hidden_referrers(cls, slot)`: reads as a list, which it is not.
- c. `find_hidden(cls, slot)`: suggests IRIs.
**Recommended: a.** → DEC-1.

**Q-11 How is the fake reader bound to a root?**
- a. A new keyword `root=` on `FakeAggregateReader`; the call answers from the seeded `unreadable`
  models of exactly `cls` whose `slot` holds `root`; with no `root`, the call raises
  `RuntimeError` (the rule's test forgot it), as the real reader built without a root.
- b. The call takes the root as a third argument in the fake only. Diverges from the protocol.
**Recommended: a.** → DEC-8.

**Q-12 Is the protocol change BREAKING?** Adding a method to `AggregateReader` breaks only a
consumer's own class that claims the protocol (type check), not code that calls it.
- a. CHANGELOG *Added*, with one sentence for implementers of the protocol.
- b. **BREAKING** in the CHANGELOG.
**Recommended: a.** No call changes; `Seeded` keeps working (its new arguments are optional). → D-5.

## Added after gate run 1 (2026-12-01)

**Q-13 The fake reader matches only the exact class; the real one matches derived classes too.**
`Session.find` lists `cls` and its descendants (`listing.py` l.536 `targets=self._family(cls)`); the
fake keeps `type(model) is cls` (`fakes.py` l.632); `user-manual/access.adoc` l.428 says "found by its
own class only", which is wrong. The toy has a derived root to test it: `SpecialIssue` is
`Magazine` (`books.yaml` l.96-103).
- a. Fix the fake (`find` and the new call match the family) and the docs line, with a conformance
  case that is red today.
- b. Keep the divergence, recorded as a fake limit.
**Recommended: a.** A rule unit-tested on the fake would otherwise pass where production refuses,
or the reverse; the new call counts derived hidden referrers (fails closed) and the fake must
agree. → DEC-9.
