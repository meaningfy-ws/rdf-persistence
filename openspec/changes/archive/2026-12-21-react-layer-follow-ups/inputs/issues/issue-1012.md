# #1012 feat: give app pages the layer's typed client and an invalidate helper

Labels: 

**What.** Export from the React layer a hook that returns the provider's typed client, and a helper that
refreshes the layer's reads of a class or a member after an app's own write. Then decide whether the query
keys (`["rp", <class>, …]`) stay public API or become internal behind the helper.

**Why.** App pages for uploads, assignees or exports build a second client with their own token reader and
copy the layer's internal query keys to refresh its reads; a change to either breaks them.

**Done when** an app page can write through the provider's client and refresh the layer's reads without
naming a query key, the reference documents both, and the keys' status (public or internal) is stated there.

Refs: react-layer


