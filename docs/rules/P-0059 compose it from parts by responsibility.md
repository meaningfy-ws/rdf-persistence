---
kind: rule
id: P-0059
type: preference
strength: default
status: dropped
scope:
  - activity:coding
when: splitting a module or class that is too large
do: "compose it from parts by responsibility, Cosmic Python style: each part one reason to change, its dependencies injected; the face composes and delegates"
instead_of: a chain of base classes to fit a file size, or splinter modules of a few lines
because: the owner wants splits clean, robust, maintainable and elegant
source: 2026-12-05 'It must follow the cosmic python architecture. It has to be clean and robust and importantly maintainable and elegant'
added: 2026-12-05
approved: 2026-12-05
last_confirmed: 2026-12-05
retired: 2026-12-14
retired_reason: covered by cosmic-python
private: false
---
