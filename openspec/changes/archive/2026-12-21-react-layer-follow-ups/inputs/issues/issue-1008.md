# #1008 feat: show a comment's author, time, audience and references

Labels: 

**What.** The React layer's `Discussion` panel shows a comment's text only. Show its author and time, and its
audience and references; let the composer set an audience among the roles the caller may address, and
references to other aggregates.

**Why.** A thread without who said what, when, and to whom is hard to follow; each application would
otherwise write its own panel.

**Done when** the panel shows author, time, audience and references for each comment, the composer sends
`comment_audience` and `comment_references`, each with a component test. Depends on #978 (the thread answer
naming authors and the roles a comment may address).

Refs: react-layer


