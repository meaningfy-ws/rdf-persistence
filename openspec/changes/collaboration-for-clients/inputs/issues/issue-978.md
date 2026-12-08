# #978 Comments: the thread answer names the authors and the caller's audience roles
`GET {member}/comments` answers a `ThreadPage` of `Comment` models only
(`rdf_persistence/api/entrypoints/thread_routes.py:79-99` at v0.40.0). To render a thread and its
composer a client also needs: the display name of each author; the role names a comment may address
(the tenant-level roles); and the roles the caller holds on the target (`Collaboration.roles_held`),
so it offers only audiences the caller belongs to. Today a consumer serves these itself, and must
answer without names, rather than fail, when the identity provider is down.

**Ask:** add to `ThreadPage`, or to a sibling read in the `comments` family: `authors` (principal and
display name from the identity port, empty when the provider is unavailable), `audience_roles` and
`caller_roles`.

**Done when** a client renders a thread and a composer from the toolkit's answers alone.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

