## REMOVED Requirements

### Requirement: Agents' shell commands do not poll

**Reason**: it specifies `meaningfy-core`'s `no-poll-loops` hook, which this repository does not
ship and cannot test (record-rules-and-decisions DEC-11, F-P3-002).
**Migration**: `AGENTS.md` (Working here) names the hooks every session runs, `no-poll-loops`
among them; the hook's behaviour is specified where it is built, in skillery.
