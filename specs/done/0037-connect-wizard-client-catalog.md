---
id: "0037"
title: "Current Connect Wizard client catalogue and universal agent prompt"
size: L
status: done
priority: P0
feature_id:
---

## Problem Statement

Several Connect Wizard client presets had drifted from the current client
products: OpenCode V2 expects remote servers under `mcp.servers`, Hermes does
not accept `--auth header`, OpenHands CLI is unmaintained, Windsurf became Devin
Desktop with new Devin CLI paths, Gemini CLI was replaced by Antigravity CLI for
unpaid and Google One users, and Claude custom connectors now accept API-key
Bearer authentication. Users also had no generic way to let an arbitrary AI
agent configure itself, and new clients were placed in a hard-coded UI Custom
group.

## Solution Summary

Refresh the affected presets against current documentation, add Google
Antigravity, Claude custom connectors, Kilo Code, and DeepSeek Harness, and add
an **Any AI agent** card whose new `prompt` connection type provides a ready
self-connect prompt with URL, token, configuration guidance, and verification
steps. Move client grouping into catalogue metadata consumed by the wizard.

## Acceptance Criteria

1. OpenCode renders the V2 `mcp.servers` schema with `oauth:false`, no obsolete
   `enabled` flag, and an `opencode mcp add` CLI method.
2. Hermes has no `--auth header` flag, asks for bearer authentication in the CLI
   flow, and keeps the YAML token reference in `MCP_MA_API_KEY` while directing
   the secret to `~/.hermes/.env`.
3. OpenHands shows Agent Canvas as the primary method and retains the legacy
   CLI as a clearly labeled fallback.
4. Devin Desktop and Devin CLI use the current `~/.codeium/mcp_config.json`,
   `~/.config/devin/mcp_config.json`, `.devin/mcp_config.json`, and
   `.devin/mcp_config.local.json` paths; the legacy `windsurf` lookup resolves
   to the Devin preset.
5. Google Antigravity uses `serverUrl` in `mcpServers` and the documented
   `agy mcp add --type http -H ...` command; Gemini CLI is labeled legacy /
   enterprise with a note pointing to Antigravity.
6. Claude custom connectors are available as an API-key Bearer method with a
   public-HTTPS-on-port-443 warning and a warning in the wizard when local or
   non-HTTPS URLs are selected.
7. Kilo Code uses the top-level `mcp` remote schema with `oauth:false`; DeepSeek
   Harness renders a valid `@deepseek-ai/dsh-mcp-client` profile patch and a
   one-shot `dsh web --patch` command.
8. Any AI agent exposes a `prompt`-kind self-connect method containing the URL,
   token, Streamable HTTP configuration instructions, and verification steps.
9. All client groups render from backend `ClientSpec.group` metadata, and all
   setup-flow string options cover every catalogue client.

## Test Plan

- `tests/test_connect_wizard.py` covers the info payload method/group catalog,
  OpenCode V2, Hermes, OpenHands, Devin/Windsurf alias, Antigravity, Claude
  connectors, Kilo Code, DeepSeek Harness, Any AI agent prompt, and page group
  rendering.
- `tests/test_setup_flow.py`, `tests/test_provider_page.py`, and
  `tests/test_strings_json.py` guard setup options and translation resolution.
- Manual verification: open the wizard, confirm the new groups/clients, render
  each new snippet with a token, and verify template JSON/YAML parses.

## Sequence Diagram

```mermaid
sequenceDiagram
    User->>Wizard: Select Any AI agent or new client card
    Wizard->>Server: POST /connect/token (client_id)
    Server->>Auth: Revoke prior client token and mint new long-lived token
    Auth-->>Wizard: Bearer token
    Wizard-->>User: Render prompt/config with URL and token
    User->>Agent: Paste self-connect prompt
    Agent->>Agent: Edit its own MCP config (Streamable HTTP + Bearer)
    Agent->>MCP: Initialize and list tools
    MCP-->>Agent: search_tools, get_tool_schema, call_tool
    Agent-->>User: Report config used and verification result
```

## Data Model

- `ClientSpec` gains a `group: str` field (default `"Other"`), serialized in
  `/connect/info` and consumed by the wizard to order client sections. No stored
  config migration is required because the catalogue is code-defined.
- `ConnectionMethod.kind` gains `"prompt"` for copyable agent instructions;
  prompt methods use the existing `template`/`action` fields and need no new
  persistence.
- `lookup_client` keeps a compatibility alias `windsurf` → `devin` so old client
  ids still resolve when minting or revoking tokens.
- New client ids: `antigravity`, `claude`, `kilo-code`, `deepseek-harness`,
  `any-agent`; `windsurf` is replaced by `devin`. Their setup-flow option
  labels live in `provider/strings.json`.
