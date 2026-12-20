# Manual run: tests/manual/mcp_client.feature

Date: 2026-12-20. Result: **not run: no deployment with the identity provider available.**

Checked, not assumed: the machine holds no running service that serves the toolkit's MCP endpoint
together with an identity provider that issues tokens for the MCP audience. The only containers up
belong to another repository's stack and were not touched. Nothing was invented as a stand-in.

Task 4.2 stays open. To run it: a deployment with `install_mcp`, an identity provider that issues
tokens whose audience is `settings.mcp.resource` with `act` on the assistant's token, and an MCP
client; then record per scenario pass or fail, the date and the environment here.
