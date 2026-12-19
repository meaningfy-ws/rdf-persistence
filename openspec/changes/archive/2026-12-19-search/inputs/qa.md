<!-- SECONDARY INPUT: preserved, never groomed. -->

# Questions and answers of search (backlog B13)

One round, asked by the lead on the planner's behalf; the developer answered on 2026-12-05,
option (a) each, the planner's recommendation. Each decision cites its question as `(Q-n (a))`.

| Question | Options | Answer | Decision |
|---|---|---|---|
| Q-22 How far does search go? | (a) text now, vector later as a further Catalogue operation; (b) text only; (c) both now | (a) | DEC-1 |
| Q-B13-1 What backs search on Fuseki, given a jena-text index cannot be created per tenant at run time (Fuseki 5.5+, `inputs/recheck.md`)? | (a) a SPARQL match where every word must appear, no index, plus a probe at 1,226 and 12,260 aggregates; (b) jena-text with each tenant's assembler configured, Fuseki restarted per new tenant; (c) an external engine fed after each commit (lag, new container) | (a): the SPARQL match plus the probe; a median over 1 s opens a separate text-index EPIC | DEC-3, DEC-12 |
| Q-B13-2 Which text is searched? | (a) label slots, `rp_lookup` slots and slots marked by a new `rp_search: true`; (b) every text slot; (c) `rp_lookup` slots only | (a) | DEC-4 |
| Q-B13-3 How are languages handled? | (a) an optional `lang` reading values in that language and untagged ones, no stemming or accent folding; (b) no language parameter | (a) | DEC-8 |
| Q-B13-4 An MCP `search` tool now? | (a) not now: kit and REST, the tool a todo; (b) add it to B8's read group | (a) | DEC-11 |

No re-plan needed: the PLAN was written on these options.
