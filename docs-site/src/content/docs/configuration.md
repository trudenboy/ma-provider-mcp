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
Products that only accept OAuth for remote connectors, including Claude Desktop
Chat/Cowork and ChatGPT custom connectors, are intentionally not offered by this
static-token wizard.

### Home Assistant add-on ingress

Music Assistant's Extras menu opens Provider Pages through MA's home-network
address when the add-on is accessed through Home Assistant ingress, so the page
URL itself can point at the internal MA address. Use **Open Connect Wizard** in
the provider settings for an ingress-aware link, or configure MA's External URL
(or the provider's `connect_external_url` setting) so links and advertised MCP
URLs generated inside the wizard use the ingress address.

## Discovery

Use `include_top_schema: true` only with a non-empty `search_tools` query and without a
cursor. Only the first result receives a `schema` field. Search normalizes Unicode and
uses canonical/curated aliases; it does not translate text or use external search.

## Clients without elicitation

Such clients cannot execute `Confirm` operations. Keep the capability denied or set
only the reviewed capability for that exact token to `Allow`.
