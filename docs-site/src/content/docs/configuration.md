---
title: Configuration
---

# Configuration

The public endpoint remains `/mcp/v1`. By default the model sees `search_tools`,
`get_tool_schema`, and `call_tool`.

The default **Safe queries** policy exposes library, queue, player, and metadata
queries. It intentionally excludes configuration, diagnostics, control, edit,
delete, and system capabilities even when an individual operation is read-only.

## Connect Wizard

The Connect Wizard represents each target application once. If an application
supports multiple setup paths, its simplest method is selected first and marked
as recommended; alternate CLI, configuration-file, or guided UI methods remain
inside the same card. All methods for that application reuse one revocable
`MCP — <Client>` token, so switching methods does not create another credential.
The Custom card exposes the server name, selected URL, Streamable HTTP transport,
and complete Bearer header for clients that are not listed explicitly.
Roo Code is available with both global and `.roo/mcp.json` project methods.
Claude Desktop, Cowork, and Claude web are available through a custom connector
using the API-key sign-in method (sent as `Authorization: Bearer`). Because
Anthropic's cloud opens that connection, it needs a publicly reachable HTTPS URL
on port 443; localhost, Loopback, and LAN URLs are not reachable from Claude's
cloud. ChatGPT custom connectors are still omitted because they require OAuth
or no authentication rather than a static Bearer token.

The **Any AI agent** card provides a self-connect prompt (a dedicated `prompt`
connection type): paste it into an agent that can inspect or edit its own MCP
configuration and it will add the server and verify the connection. DeepSeek
Harness is supported through its profile patch (`@deepseek-ai/dsh-mcp-client`),
Devin Desktop/Devin CLI use their current config paths, OpenHands uses Agent
Canvas with the legacy CLI kept as a fallback, and OpenCode uses its V2
`mcp.servers` format.

### Setup and connection check

New provider setup starts with an options step for an optional AI client
preference, default policy and optional external URL. The selected client is
preselected in the wizard, while the wizard itself supports client search and
grouping. After generating a connection, **Check connection** verifies the
access token and MCP server readiness and lists each check with pass/fail
details.

Re-generating or revoking a client token asks for confirmation and replaces or
removes only that client's `MCP — <Client>` token. Plaintext-token warnings are
shown for project-scoped configuration files and downloaded files. If the
wizard step times out after 30 minutes, setup offers to reopen the wizard,
finish setup now, or show manual setup instructions.

The wizard explains the active default policy, its description, and the
capabilities it allows or confirms. It shows RFC 9728 protected-resource
metadata discovery for remote OAuth-capable clients while remaining on static
Bearer tokens until Music Assistant supports OAuth sign-in.

### Home Assistant add-on ingress

Music Assistant's Extras menu opens Provider Pages through MA's home-network
address when the add-on is accessed through Home Assistant ingress, so the page
URL itself can point at the internal MA address. Use **Open Connect Wizard** in
the provider settings for an ingress-aware link, or configure MA's External URL
(or the provider's `connect_external_url` setting) so links and advertised MCP
URLs generated inside the wizard use the ingress address.
When an external address is detected from ingress forwarding headers or the
configured external URL, the wizard shows an ingress hint next to the network
URL toggle.

## Discovery

Use `include_top_schema: true` only with a non-empty `search_tools` query and without a
cursor. Only the first result receives a `schema` field. Search normalizes Unicode and
uses canonical/curated aliases; it does not translate text or use external search.

## Clients without elicitation

Such clients cannot execute `Confirm` operations. Keep the capability denied or set
only the reviewed capability for that exact token to `Allow`.
