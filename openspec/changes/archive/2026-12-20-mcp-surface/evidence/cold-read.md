# Cold read: mcp-surface docs stage

2026-12-20. The reader was the close worker itself, reading each page for what it says and not for
what the worker already knew, and carrying its steps against the code. The task forbade a separate
agent, so this is weaker than the cold reader the method asks for: a fresh agent should read
`howto/mcp.adoc` once more when someone next touches it.

| Page | Step | Where it stuck | Fix |
|---|---|---|---|
| `howto/mcp.adoc` | Intro | "tenant" and "aggregate" used before any meaning | One sentence defining both |
| `howto/mcp.adoc` | Sections 1 to 5 | None: extra, settings, verifier, ceiling, install call in an order that starts | none |
| `howto/mcp.adoc` | Sections 9 to 12 | None | none |
| `howto/enforce-access-on-a-new-surface.adoc` | 1 | "the kit's verifier" would lead an MCP-style surface to the wrong audience | Reworded, links to the MCP verifier section |
| `howto/access.adoc` `#agents` | Agents section | None | none |
| `howto/settings.adoc` `#mcp` | MCP group | None; defers to `mcp.adoc#settings` | none |
