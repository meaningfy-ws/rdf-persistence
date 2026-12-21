# #1017 feat: reconnect the layer's live refresh with backoff

Labels: 

**What.** `useLiveRefresh` retries once after 2 s, then stays offline until a reload, and a reconnect does
not reread what was missed. Reconnect with a growing delay, and refresh the layer's reads once on reconnect.

**Why.** A service restart or a network blip of more than 2 s ends live updates silently for every open page.

**Done when** the stream reconnects after several failures, the reads are refreshed once after a reconnect,
and a 401 still ends it, each with a component test.

Refs: react-layer


