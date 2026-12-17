<!-- SECONDARY INPUT: preserved, never groomed. Not shaped yet: no proposal.md. -->

# Seed of public-faces

**Origin:** the portfolio review of 2026-12-18 (`../../README.md`, § The portfolio review). Four
open issues ask for the same thing from different sides, and no open change owns any of them.

**The need:** one public face for the library and one for the service kit, and a composition root
that a first project can write in a few lines.

**Issues it takes:**

- #860: the root `__init__.py` mixes the library's names with the service kit's; the testkit
  imports `api` (F-P0-004, F-P1A-007).
- #946: `install_service`'s 23 keywords, the root package's three name lists, the router's two
  mount sites (the interface debt `split-the-api-kit` left on purpose, its DEC-3 and DEC-10).
- #782: a default for `install_service`'s `rules`, so a first project needs no roles file.

**Appetite (the review's estimate):** MEDIUM. Likely **BREAKING** for a composition root.

**Waits for:** `split-the-themes` stage 2's bundle (task 2.5), which changes `Tenancy`'s
constructor, and its stage 3, which moves root names. Shaping can start before that.

**Questions for its shaping session:** whether the service kit's names leave the root package or
stay as aliases for one release; how `install_service`'s hooks and ports are grouped (#946 says
after `generator-boundary` decided what is configured, which is delivered); whether #782's default
is the settings' `creator_role` or stays required with the reason documented.
