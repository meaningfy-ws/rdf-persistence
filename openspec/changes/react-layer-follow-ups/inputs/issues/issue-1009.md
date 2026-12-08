# #1009 feat: show labels, not ids, for references and referrers in the layer

Labels: 

**What.** The React layer's detail shows a reference as its id, and the delete dialog names each referrer by
class and id. Show the target's label in the detail, and in the dialog the referrers' labels, either from
`GET …/referrers?with=label` or from a `referrer_label` in the 409 in-use problem.

**Why.** An id means nothing to a user deciding whether to delete or follow a reference.

**Done when** the detail's reference button and the delete dialog show labels where the service has one,
falling back to the id, each with a component test.

Refs: react-layer


