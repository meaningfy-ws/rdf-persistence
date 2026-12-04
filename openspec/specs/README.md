# Durable capability specs — THE TRUTH

`openspec/specs/<capability>/spec.md` is the merged, machine-validated truth for RDF Persistence:
the RFC-2119 SHALL requirements + Given/When/Then scenarios that survived `/opsx:archive`.

- **This is authority.** If any other note (an agent's memory, an index) disagrees with these
  specs, the specs win.
- Deltas in `openspec/changes/<id>/specs/` merge **here** on archive — never hand-edit a merged
  spec to diverge from the change that produced it.
- Starts empty; fills as changes are archived. Validate shape with `openspec validate --strict`.

**Altitude.** A requirement states one behaviour a caller (a consumer, a client, an operator)
can observe. A detail of that behaviour (a type it accepts, a single edge case) is a scenario of
the requirement, not a requirement of its own. A requirement with no natural parent stays as it
is. Grooming moves a detail under its parent with a MODIFIED and a REMOVED delta, never by hand.
