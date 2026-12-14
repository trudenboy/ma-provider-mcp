"""Reviewed AI-client connection catalogue used by the Connect Wizard."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ConnectionMethod:
    """One ordered setup path for a client."""

    id: str
    label: str
    kind: str
    template: str
    config_path_hint: str
    notes: str = ""
    filename: str = ""
    action: str = "copy"


@dataclass(frozen=True, slots=True)
class ClientSpec:
    """One target client and its recommended-first connection methods."""

    id: str
    label: str
    methods: tuple[ConnectionMethod, ...]
    group: str = "Other"


def _json_method(
    method_id: str,
    label: str,
    template: str,
    hint: str,
    filename: str,
    notes: str = "",
) -> ConnectionMethod:
    """Build one downloadable JSON configuration method."""
    return ConnectionMethod(
        id=method_id,
        label=label,
        kind="json",
        template=template,
        config_path_hint=hint,
        notes=notes,
        filename=filename,
        action="download",
    )


def _method(
    method_id: str,
    label: str,
    kind: str,
    template: str,
    hint: str,
    notes: str = "",
    filename: str = "",
) -> ConnectionMethod:
    """Build one copyable command or instruction method."""
    return ConnectionMethod(
        id=method_id,
        label=label,
        kind=kind,
        template=template,
        config_path_hint=hint,
        notes=notes,
        filename=filename,
        action="download" if kind in {"json", "toml", "yaml"} else "copy",
    )


_CLAUDE_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "type": "http",\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "    }\n"
    "  }\n"
    "}"
)
_CURSOR_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "    }\n"
    "  }\n"
    "}"
)
_OPENCODE_CONFIG = (
    "{\n"
    '  "$schema": "https://opencode.ai/config.json",\n'
    '  "mcp": {\n'
    '    "servers": {\n'
    '      "ma": {\n'
    '        "type": "remote",\n'
    '        "url": "{{URL}}",\n'
    '        "oauth": false,\n'
    '        "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "      }\n"
    "    }\n"
    "  }\n"
    "}"
)
_DEVIN_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "    }\n"
    "  }\n"
    "}"
)
_ANTIGRAVITY_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "serverUrl": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "    }\n"
    "  }\n"
    "}"
)
_KILO_CONFIG = (
    "{\n"
    '  "mcp": {\n'
    '    "ma": {\n'
    '      "type": "remote",\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" },\n'
    '      "enabled": true,\n'
    '      "oauth": false\n'
    "    }\n"
    "  }\n"
    "}"
)
_VSCODE_CONFIG = (
    "{\n"
    '  "servers": {\n'
    '    "ma": {\n'
    '      "type": "http",\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "    }\n"
    "  }\n"
    "}"
)
_COPILOT_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "type": "http",\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" },\n'
    '      "tools": ["*"]\n'
    "    }\n"
    "  }\n"
    "}"
)
_GEMINI_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "httpUrl": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "    }\n"
    "  }\n"
    "}"
)
_CLINE_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "type": "streamableHttp",\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" },\n'
    '      "disabled": false,\n'
    '      "autoApprove": []\n'
    "    }\n"
    "  }\n"
    "}"
)
_ROO_CODE_CONFIG = (
    "{\n"
    '  "mcpServers": {\n'
    '    "ma": {\n'
    '      "type": "streamable-http",\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" },\n'
    '      "disabled": false,\n'
    '      "alwaysAllow": []\n'
    "    }\n"
    "  }\n"
    "}"
)
_ZED_CONFIG = (
    "{\n"
    '  "context_servers": {\n'
    '    "ma": {\n'
    '      "url": "{{URL}}",\n'
    '      "headers": { "Authorization": "Bearer {{TOKEN}}" }\n'
    "    }\n"
    "  }\n"
    "}"
)
_DSH_PATCH = (
    "- insert:\n"
    "    - id: mcp-ma\n"
    "      name: '@deepseek-ai/dsh-mcp-client'\n"
    "      config:\n"
    "        serverName: ma\n"
    "        transport: streamable-http\n"
    '        url: "{{URL}}"\n'
    "        headers:\n"
    '          Authorization: "Bearer {{TOKEN}}"\n'
    "        failOnStartupError: true"
)
_DSH_COMMAND = (
    f"cat > ma-mcp.cordis.yml <<'YAML'\n{_DSH_PATCH}\nYAML\ndsh web --patch ./ma-mcp.cordis.yml"
)
_HERMES_CONFIG = (
    "mcp_servers:\n"
    "  ma:\n"
    '    url: "{{URL}}"\n'
    "    headers:\n"
    '      Authorization: "Bearer ${MCP_MA_API_KEY}"\n'
    "# Put this line in ~/.hermes/.env (do not commit it):\n"
    "# MCP_MA_API_KEY={{TOKEN}}"
)
_OPENHANDS_CANVAS_PROMPT = (
    "Open OpenHands → Customize → MCP Servers → Add custom server.\n"
    "Server Type: Streamable HTTP\n"
    "Server name: ma\n"
    "URL: {{URL}}\n"
    "Authentication: Bearer token\n"
    "API Key: {{TOKEN}}\n"
    'Click "Test connection", then Save.'
)
_OPENHANDS_LEGACY_CLI = (
    "openhands mcp add ma --transport http \\\n"
    '  --header "Authorization: Bearer {{TOKEN}}" \\\n'
    "  {{URL}}"
)
_CLAUDE_CONNECTOR_PROMPT = (
    "Open Claude (web, Desktop, or Cowork) → Customize → Connectors → "
    "Add custom connector.\n"
    "URL: {{URL}}\n"
    "Sign-in method: API key\n"
    "Send as: Authorization: Bearer\n"
    "API key: {{TOKEN}}\n"
    "Save, then enable the connector in your conversation."
)
_ANY_AGENT_PROMPT = (
    "You are connecting yourself to a Music Assistant MCP server.\n"
    "\n"
    "Connection details:\n"
    "- Server name: ma\n"
    "- Transport: Streamable HTTP\n"
    "- URL: {{URL}}\n"
    "- Header: Authorization: Bearer {{TOKEN}}\n"
    "\n"
    "Do this now:\n"
    "1. Inspect your own runtime's MCP configuration mechanism (config file, CLI "
    'command, or settings) and add a remote Streamable HTTP server named "ma" '
    "using the URL and header above.\n"
    "2. Prefer a user-level configuration or an environment variable (for example "
    "MA_MCP_TOKEN) and do not print, log, or commit the token. Use the literal "
    "token only when your client has no secret-reference mechanism.\n"
    "3. Use Streamable HTTP transport. If your client requires an explicit type "
    'field, use "http" (or "streamable-http" if that is its schema).\n'
    "4. Connect and verify by listing tools: you should see search_tools, "
    "get_tool_schema, and call_tool. Call search_tools with "
    '{"query": "", "limit": 5} and confirm you receive ma_api:* commands.\n'
    "5. If your client asks for confirmation or elicitation, allow it for the "
    "Music Assistant server; capabilities configured as Confirm require an "
    "elicitation-capable client.\n"
    "6. Reply with the exact config file or command you used, whether "
    "verification succeeded, and any error you encountered.\n"
    "\n"
    "Generic JSON fallback (adapt to your client's schema):\n"
    '{"mcpServers":{"ma":{"url":"{{URL}}","headers":'
    '{"Authorization":"Bearer {{TOKEN}}"}}}}'
)


CLIENTS: tuple[ClientSpec, ...] = (
    ClientSpec(
        "claude-code",
        "Claude Code",
        (
            _method(
                "cli",
                "CLI command",
                "shell",
                "claude mcp add --scope user --transport http ma {{URL}} \\\n"
                '  --header "Authorization: Bearer {{TOKEN}}"',
                "Run in any terminal; installs for all projects.",
                filename="add-ma.sh",
            ),
            _json_method(
                "project-config",
                "Project config",
                _CLAUDE_CONFIG,
                ".mcp.json in the project root.",
                ".mcp.json",
                "Claude Code asks for approval when the project is first opened.",
            ),
        ),
        group="Popular",
    ),
    ClientSpec(
        "opencode",
        "OpenCode",
        (
            _json_method(
                "user-config",
                "User config (V2)",
                _OPENCODE_CONFIG,
                "~/.config/opencode/opencode.jsonc (or opencode.json); available in all projects.",
                "opencode.jsonc",
                "OpenCode V2 stores servers under mcp.servers and treats oauth:false "
                "as using the dedicated MA token. {env:MA_MCP_TOKEN} substitution is "
                "also supported.",
            ),
            _json_method(
                "project-config",
                "Project config (V2)",
                _OPENCODE_CONFIG,
                "opencode.jsonc or opencode.json in the project root.",
                "opencode.jsonc",
            ),
            _method(
                "cli",
                "CLI command",
                "shell",
                "opencode mcp add ma --global --url {{URL}} \\\n"
                "  --header 'Authorization=Bearer {{TOKEN}}'",
                "Run in any terminal; writes the global OpenCode config. "
                "Omit --global for a project config.",
                "If your OpenCode build still asks for OAuth, use the JSON config "
                "with oauth:false.",
                filename="add-ma.sh",
            ),
        ),
        group="Popular",
    ),
    ClientSpec(
        "cursor",
        "Cursor",
        (
            _json_method(
                "user-config",
                "User config",
                _CURSOR_CONFIG,
                "~/.cursor/mcp.json; available in all projects.",
                "mcp.json",
            ),
            _json_method(
                "project-config",
                "Project config",
                _CURSOR_CONFIG,
                ".cursor/mcp.json in the project root.",
                "mcp.json",
            ),
        ),
        group="Popular",
    ),
    ClientSpec(
        "codex-cli",
        "Codex CLI",
        (
            _method(
                "cli",
                "CLI command",
                "shell",
                "export MA_MCP_TOKEN='{{TOKEN}}'\n"
                "codex mcp add ma --url {{URL}} --bearer-token-env-var MA_MCP_TOKEN",
                "Run in a terminal; persist MA_MCP_TOKEN in your secret manager for later sessions.",
                filename="add-ma.sh",
            ),
            _method(
                "user-config",
                "User config",
                "toml",
                '[mcp_servers.ma]\nurl = "{{URL}}"\n'
                'bearer_token_env_var = "MA_MCP_TOKEN"\n'
                "# Set MA_MCP_TOKEN={{TOKEN}} in the Codex environment.",
                "~/.codex/config.toml; merge this table and set the environment variable.",
                filename="config.toml",
            ),
        ),
        group="Popular",
    ),
    ClientSpec(
        "vscode",
        "VS Code (Copilot Chat)",
        (
            _json_method(
                "user-config",
                "User profile",
                _VSCODE_CONFIG,
                "Run 'MCP: Open User Configuration' and merge this entry.",
                "mcp.json",
            ),
            _json_method(
                "workspace-config",
                "Workspace config",
                _VSCODE_CONFIG,
                ".vscode/mcp.json in the workspace.",
                "mcp.json",
            ),
        ),
        group="Popular",
    ),
    ClientSpec(
        "antigravity",
        "Google Antigravity",
        (
            _method(
                "cli",
                "CLI command",
                "shell",
                'agy mcp add --type http -H "Authorization: Bearer {{TOKEN}}" ma {{URL}}',
                "Run in any terminal; writes ~/.gemini/config/mcp_config.json. "
                "Use /mcp for the interactive manager.",
                "Antigravity CLI is the current Google CLI; Gemini CLI was replaced "
                "for unpaid and Google One users in June 2026.",
                filename="add-ma.sh",
            ),
            _json_method(
                "user-config",
                "User config",
                _ANTIGRAVITY_CONFIG,
                "~/.gemini/config/mcp_config.json; global Antigravity CLI/IDE config.",
                "mcp_config.json",
                "Antigravity remote servers use serverUrl (not url or httpUrl).",
            ),
        ),
        group="Popular",
    ),
    ClientSpec(
        "claude",
        "Claude (Desktop / Cowork / web)",
        (
            _method(
                "custom-connector",
                "Custom connector",
                "text",
                _CLAUDE_CONNECTOR_PROMPT,
                "Claude Customize > Connectors > Add custom connector; public HTTPS on port 443.",
                "Choose API key as the sign-in method; Claude sends it as "
                "Authorization: Bearer. Claude connects from Anthropic's cloud, so "
                "localhost, Loopback, and LAN URLs are not reachable—publish MA behind "
                "public HTTPS. Local Claude Desktop uses a stdio bridge instead.",
            ),
        ),
        group="Cloud connectors",
    ),
    ClientSpec(
        "devin",
        "Devin Desktop / Devin CLI",
        (
            _json_method(
                "devin-desktop",
                "Devin Desktop config",
                _DEVIN_CONFIG,
                "~/.codeium/mcp_config.json; current Devin Desktop (formerly Windsurf) config.",
                "mcp_config.json",
                "Devin Desktop replaced Windsurf in June 2026. ${env:VAR} interpolation "
                "is supported in url and headers.",
            ),
            _json_method(
                "devin-cli-user",
                "Devin CLI user config",
                _DEVIN_CONFIG,
                "~/.config/devin/mcp_config.json (%APPDATA%\\devin\\mcp_config.json on Windows).",
                "mcp_config.json",
                "Devin CLI also supports `devin mcp add ma <URL>`; add the "
                "Authorization header in this file for a static MA token.",
            ),
            _json_method(
                "devin-project",
                "Devin CLI project config",
                _DEVIN_CONFIG,
                ".devin/mcp_config.json in the project root; shared with the team.",
                "mcp_config.json",
                "Project config is shared via version control; avoid storing a token "
                "in committed files.",
            ),
            _json_method(
                "devin-local",
                "Devin CLI local override",
                _DEVIN_CONFIG,
                ".devin/mcp_config.local.json in the project root; gitignored.",
                "mcp_config.local.json",
                "Local config is private and intended for credentials.",
            ),
        ),
        group="Editors & IDEs",
    ),
    ClientSpec(
        "cline",
        "Cline (VS Code)",
        (
            _json_method(
                "user-config",
                "MCP settings JSON",
                _CLINE_CONFIG,
                "Open Cline > MCP Servers > Configure MCP Servers.",
                "cline_mcp_settings.json",
            ),
            _method(
                "cli-wizard",
                "CLI wizard",
                "text",
                "Run: cline mcp\nAdd a remote Streamable HTTP server named ma.\n"
                "URL: {{URL}}\nAuthorization header: Bearer {{TOKEN}}",
                "The interactive wizard writes Cline's shared global MCP configuration.",
            ),
        ),
        group="Editors & IDEs",
    ),
    ClientSpec(
        "roo-code",
        "Roo Code",
        (
            _json_method(
                "global-config",
                "Global config",
                _ROO_CODE_CONFIG,
                "Open Roo Code MCP settings and select 'Edit Global MCP'.",
                "mcp_settings.json",
            ),
            _json_method(
                "project-config",
                "Project config",
                _ROO_CODE_CONFIG,
                ".roo/mcp.json in the project root.",
                "mcp.json",
            ),
        ),
        group="Editors & IDEs",
    ),
    ClientSpec(
        "kilo-code",
        "Kilo Code",
        (
            _json_method(
                "user-config",
                "User config",
                _KILO_CONFIG,
                "~/.config/kilo/kilo.jsonc (or kilo.json); global config for the "
                "Kilo Code extension and CLI.",
                "kilo.jsonc",
                "Kilo Code uses the top-level mcp object with type remote and "
                "oauth:false for a dedicated MA token. {env:MA_MCP_TOKEN} "
                "substitution is also supported.",
            ),
            _json_method(
                "project-config",
                "Project config",
                _KILO_CONFIG,
                "kilo.jsonc or .kilo/kilo.jsonc in the project root.",
                "kilo.jsonc",
            ),
        ),
        group="Editors & IDEs",
    ),
    ClientSpec(
        "zed",
        "Zed Editor",
        (
            _method(
                "settings-ui",
                "Settings UI",
                "text",
                "Open Settings > AI > MCP Servers > Add Remote Server.\n"
                "Name: ma\nURL: {{URL}}\nAuthorization header: Bearer {{TOKEN}}",
                "Use the native MCP Settings UI; edit the generated JSON if headers are not shown.",
            ),
            _json_method(
                "user-config",
                "User config",
                _ZED_CONFIG,
                "Open 'zed: open settings file' and merge context_servers.ma.",
                "settings.json",
            ),
            _json_method(
                "project-config",
                "Project config",
                _ZED_CONFIG,
                ".zed/settings.json in the project root.",
                "settings.json",
            ),
        ),
        group="Editors & IDEs",
    ),
    ClientSpec(
        "github-copilot-cli",
        "GitHub Copilot CLI",
        (
            _method(
                "cli",
                "CLI command",
                "shell",
                "copilot mcp add --transport http \\\n"
                '  --header "Authorization: Bearer {{TOKEN}}" \\\n'
                '  --tools "*" ma {{URL}}',
                "Run in any terminal; writes the user configuration.",
                filename="add-ma.sh",
            ),
            _method(
                "interactive",
                "Interactive form",
                "text",
                "/mcp add\nServer Name: ma\nServer Type: HTTP\nURL: {{URL}}\n"
                'HTTP Headers: {"Authorization":"Bearer {{TOKEN}}"}\nTools: *',
                "Enter /mcp add in Copilot CLI, fill these values, then press Ctrl+S.",
            ),
            _json_method(
                "user-config",
                "User config",
                _COPILOT_CONFIG,
                "~/.copilot/mcp-config.json.",
                "mcp-config.json",
            ),
            _json_method(
                "project-config",
                "Project config",
                _COPILOT_CONFIG,
                ".mcp.json in the repository; project servers require folder trust.",
                ".mcp.json",
            ),
        ),
        group="CLI & agents",
    ),
    ClientSpec(
        "gemini-cli",
        "Gemini CLI (legacy / enterprise)",
        (
            _method(
                "cli",
                "CLI command",
                "shell",
                "gemini mcp add --scope user --transport http \\\n"
                '  --header "Authorization: Bearer {{TOKEN}}" ma {{URL}}',
                "Run in any terminal; installs for the user scope.",
                "Gemini CLI was replaced by Google Antigravity CLI for unpaid tier "
                "and Google One users in June 2026; kept for paid/enterprise "
                "installations.",
                filename="add-ma.sh",
            ),
            _json_method(
                "user-config",
                "User config",
                _GEMINI_CONFIG,
                "~/.gemini/settings.json.",
                "settings.json",
            ),
            _json_method(
                "project-config",
                "Project config",
                _GEMINI_CONFIG,
                ".gemini/settings.json in the project root.",
                "settings.json",
            ),
        ),
        group="CLI & agents",
    ),
    ClientSpec(
        "openclaw",
        "OpenClaw",
        (
            _method(
                "cli",
                "CLI command",
                "shell",
                "openclaw mcp add ma --url {{URL}} \\\n"
                "  --transport streamable-http \\\n"
                '  --header "Authorization: Bearer {{TOKEN}}"',
                "Run in any terminal, then verify with 'openclaw mcp doctor ma --probe'.",
                filename="add-ma.sh",
            ),
            _method(
                "user-config",
                "User config",
                "json",
                '{\n  mcp: {\n    servers: {\n      ma: {\n        url: "{{URL}}",\n'
                '        transport: "streamable-http",\n'
                '        headers: { Authorization: "Bearer {{TOKEN}}" },\n'
                "      },\n    },\n  },\n}",
                "~/.openclaw/openclaw.json (JSON5).",
                filename="openclaw.json",
            ),
        ),
        group="CLI & agents",
    ),
    ClientSpec(
        "hermes",
        "Hermes",
        (
            _method(
                "cli",
                "CLI setup",
                "text",
                "Run: hermes mcp add ma --url {{URL}}\n"
                "When asked whether the server needs authentication, answer yes and "
                "paste: {{TOKEN}}\n"
                "Then verify with: hermes mcp test ma",
                "Hermes stores the token in ~/.hermes/.env as MCP_MA_API_KEY and keeps "
                "only a ${MCP_MA_API_KEY} reference in config.yaml.",
            ),
            _method(
                "user-config",
                "User config",
                "yaml",
                _HERMES_CONFIG,
                "~/.hermes/config.yaml in the active profile; put MCP_MA_API_KEY in "
                "~/.hermes/.env.",
                filename="config.yaml",
            ),
            _json_method(
                "desktop-editor",
                "Desktop editor",
                _CURSOR_CONFIG,
                "Open the Hermes Desktop MCP JSON editor and paste this configuration.",
                "mcp.json",
            ),
        ),
        group="CLI & agents",
    ),
    ClientSpec(
        "deepseek-harness",
        "DeepSeek Harness",
        (
            _method(
                "patch-config",
                "Profile patch",
                "yaml",
                _DSH_PATCH,
                "Merge into $DSH_HOME/profiles/<profile>/cordis.patch.yml (or "
                "$DSH_HOME/cordis.patch.yml) without overwriting existing rows.",
                "DeepSeek Harness uses the @deepseek-ai/dsh-mcp-client profile patch "
                "entry. For env-based auth replace the literal header with a !!js "
                "expression reading process.env.MA_MCP_TOKEN.",
                filename="ma-mcp.cordis.yml",
            ),
            _method(
                "patch-command",
                "One-shot patch command",
                "shell",
                _DSH_COMMAND,
                "Pass the patch for one run with dsh web --patch ./ma-mcp.cordis.yml "
                "(replace web with your profile name, for example tui).",
                "The patch is applied as an overlay on top of the profile; omit it "
                "from the command after merging the row into cordis.patch.yml.",
                filename="add-ma.sh",
            ),
        ),
        group="CLI & agents",
    ),
    ClientSpec(
        "openhands",
        "OpenHands",
        (
            _method(
                "agent-canvas",
                "Agent Canvas",
                "text",
                _OPENHANDS_CANVAS_PROMPT,
                "Agent Canvas: Customize > MCP Servers > Add custom server; stored "
                "encrypted in ~/.openhands/settings.json.",
                "OpenHands CLI is no longer actively maintained; Agent Canvas is the "
                "current local target. Test the connection before saving.",
            ),
            _method(
                "legacy-cli",
                "Legacy CLI command",
                "shell",
                _OPENHANDS_LEGACY_CLI,
                "Legacy OpenHands CLI only (no longer actively maintained); writes "
                "~/.openhands/mcp.json.",
                "Prefer Agent Canvas above; the legacy CLI is retained for existing installations.",
                filename="add-ma.sh",
            ),
        ),
        group="CLI & agents",
    ),
    ClientSpec(
        "any-agent",
        "Any AI agent",
        (
            _method(
                "self-connect",
                "Self-connect prompt",
                "prompt",
                _ANY_AGENT_PROMPT,
                "Copy this prompt into any AI agent; it will configure its own MCP "
                "client or tell you which steps it needs.",
                "Universal self-connect entrypoint for agents that can inspect their "
                "own MCP configuration.",
                filename="ma-agent-prompt.md",
            ),
        ),
        group="Universal",
    ),
    ClientSpec(
        "custom",
        "Custom",
        (
            _method(
                "parameters",
                "Connection parameters",
                "text",
                "Server name: ma\n"
                "Transport: Streamable HTTP\n"
                "URL: {{URL}}\n"
                "Header name: Authorization\n"
                "Header value: Bearer {{TOKEN}}",
                "Copy these values into any client that supports remote Streamable HTTP MCP.",
                "Use the selected Network or Loopback URL as appropriate for that client.",
            ),
        ),
        group="Universal",
    ),
)

_CLIENT_ID_ALIASES: dict[str, str] = {"windsurf": "devin"}


def lookup_client(client_id: str) -> ClientSpec | None:
    """Return the client matching ``client_id``, or ``None`` if unknown."""
    resolved = _CLIENT_ID_ALIASES.get(client_id, client_id)
    return next((spec for spec in CLIENTS if spec.id == resolved), None)


def clients_to_json() -> list[dict[str, Any]]:
    """Return the catalogue as plain dictionaries for JSON serialisation."""
    return [asdict(spec) for spec in CLIENTS]
