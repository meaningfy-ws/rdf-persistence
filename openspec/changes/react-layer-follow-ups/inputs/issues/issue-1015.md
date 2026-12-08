# #1015 perf: narrow what a write refreshes in the layer

Labels: 

**What.** Every write through the React layer refreshes every list and member of the class. Refresh the
member written and the lists only when a write can change them; after a delete, refresh the referrers of
other classes too.

**Why.** A comment or a move refetches every read of the class, while a delete may leave another class's
referrers stale.

**Done when** a comment or move refetches the member only, a delete refreshes the referrers' classes, each
with a component test.

Refs: react-layer


