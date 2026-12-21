# #1018 refactor: one refusal and Reload component in the layer

Labels: 

**What.** The form, the moves panel and the detail each render a refused write and its Reload button their
own way. Make one component they share.

**Why.** A change to conflict handling must be made in three places today.

**Done when** the three use one component and the existing conflict tests pass unchanged.

Refs: react-layer


