"""Compose Music Assistant ConfigEntry values and surface settings."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from music_assistant_models.config_entries import ConfigEntry, ConfigValueOption
from music_assistant_models.enums import ConfigEntryType

from .capabilities import Capability
from .constants import (
    CONF_CONNECT_EXTERNAL_URL,
    CONF_DEBUG_EVENT_BUFFER_CAPACITY,
    CONF_DEFAULT_POLICY,
    CONF_ENFORCE_AUDIENCE,
    CONF_EXTRA_ALLOWED_ORIGINS,
    CONF_MANUAL_TOKEN_IDS,
    CONF_MOUNT_PATH,
    CONF_POLICY_TOKEN_SUFFIXES,
    CONF_REQUIRE_AUTH,
    CONF_RES_LIBRARY,
    CONF_RES_PLAYER,
    CONF_RES_PROMPTS,
    CONF_TRUST_FORWARDED_PROTO,
    DEFAULT_MOUNT_PATH,
    POLICY_MODE_KEY_PREFIX,
    TOKEN_POLICY_KEY_PREFIX,
)
from .policy import PolicyMode, PolicyProfile
from .policy_config import (
    INHERIT_POLICY,
    PolicyToken,
    policy_mode_key,
    token_policy_key,
)
from .policy_config import (
    manual_token_ids as normalize_manual_token_ids,
)

if TYPE_CHECKING:
    from music_assistant.mass import MusicAssistant


_CAPABILITY_UI: dict[str, tuple[str, str]] = {
    "query:library": (
        "Query: Library search",
        "Search and browse tracks, albums, artists and playlists in the Music Assistant library.",
    ),
    "query:queue": (
        "Query: Queue state",
        "Read queues and their items without changing playback.",
    ),
    "query:players": (
        "Query: Players",
        "List players, groups and their current state.",
    ),
    "query:metadata": (
        "Query: Metadata",
        "Read artwork, lyrics, recommendations and recently played items.",
    ),
    "control:playback": (
        "Control: Playback",
        "Play, pause, skip, seek and change the active queue for a player.",
    ),
    "control:volume": (
        "Control: Volume",
        "Change player and group volume or mute state.",
    ),
    "control:players": (
        "Control: Players",
        "Group players, switch power state and manage player sessions.",
    ),
    "control:media": (
        "Control: Announcements",
        "Play announcements or other short media actions on players.",
    ),
    "edit:library": (
        "Edit: Library",
        "Add, remove and refresh items in the library.",
    ),
    "edit:queue": (
        "Edit: Queue",
        "Add, move or reorder queue items.",
    ),
    "edit:playlists": (
        "Edit: Playlists",
        "Create, update and modify playlists.",
    ),
    "edit:favorites": (
        "Edit: Favorites",
        "Add or remove favorites.",
    ),
    "delete:library": (
        "Delete: Library",
        "Delete library items.",
    ),
    "delete:queue": (
        "Delete: Queue",
        "Remove items from the queue or clear a queue.",
    ),
    "delete:playlists": (
        "Delete: Playlists",
        "Delete playlists.",
    ),
    "delete:favorites": (
        "Delete: Favorites",
        "Remove favorites.",
    ),
    "debug:inspect": (
        "Debug: Inspect",
        "Inspect runtime diagnostics and health information.",
    ),
    "debug:logs": (
        "Debug: Logs",
        "Read bounded slices of the Music Assistant log.",
    ),
    "debug:events": (
        "Debug: Events",
        "Read buffered Music Assistant events.",
    ),
    "debug:providers": (
        "Debug: Providers",
        "Inspect provider and package diagnostics.",
    ),
    "config:read": (
        "Config: Read",
        "Read provider, player and core configuration values.",
    ),
    "config:write:provider": (
        "Config: Write provider",
        "Change provider configuration.",
    ),
    "config:write:core": (
        "Config: Write core",
        "Change Music Assistant core configuration.",
    ),
    "config:write:player": (
        "Config: Write player",
        "Change player configuration.",
    ),
    "config:write:secret": (
        "Config: Write secrets",
        "Change secure configuration values such as credentials.",
    ),
    "system:admin": (
        "System: Admin",
        "Run system administration actions such as restarts or maintenance.",
    ),
}

_PROFILE_UI: dict[str, tuple[str, str]] = {
    PolicyProfile.SAFE_QUERIES.value: (
        "Safe queries",
        "Read-only library, queue, player and metadata access. No playback, edits, "
        "deletes, debug or config access.",
    ),
    PolicyProfile.HOME_CONTROL.value: (
        "Home control",
        "Read access plus playback/volume/queue control and library edits; deletes "
        "require confirmation, debug and config stay denied.",
    ),
    PolicyProfile.INTERACTIVE_ADMIN.value: (
        "Interactive admin",
        "Read and playback control; edits, deletes, debug and config changes require confirmation.",
    ),
    PolicyProfile.TRUSTED.value: (
        "Trusted",
        "Every capability allowed without confirmation. Use only for fully trusted clients.",
    ),
    PolicyProfile.CUSTOM.value: (
        "Custom",
        "Set each capability explicitly in the advanced matrix below.",
    ),
    INHERIT_POLICY: (
        "Inherit",
        "Use the provider default policy.",
    ),
}

_MODE_UI: dict[str, tuple[str, str]] = {
    PolicyMode.DENY.value: ("Deny", "Block this capability."),
    PolicyMode.ALLOW.value: ("Allow", "Run without asking."),
    PolicyMode.CONFIRM.value: ("Confirm", "Ask the client for confirmation each time."),
}

_POLICY_HELP = (
    "Modes: Deny blocks a capability, Allow runs it immediately, and Confirm asks the "
    "client for approval on every call. Profiles are starting points; token overrides "
    "inherit the default unless changed."
)
_POLICY_TOKEN_SELECTOR_RE = re.compile(r"^policy_token_[0-9a-f]{64}$")
_CAPABILITY_FRAGMENTS = frozenset(str(capability).replace(":", "_") for capability in Capability)


def build_config_entries(
    mass: MusicAssistant,
    mount_path: str,
    *,
    tokens: Iterable[Any] = (),
    manual_token_ids: Iterable[str] = (),
    stored_value_provider: Callable[[str], Any] | None = None,
    external_base_url: str | None = None,
    runtime_running: bool | None = None,
    active_token_count: int | None = None,
    default_policy: str | None = None,
) -> tuple[ConfigEntry, ...]:
    """Return endpoint, resource, prompt, and dynamic v2 policy entries."""
    base_url = mass.webserver.base_url.rstrip("/")
    for candidate in (external_base_url, getattr(mass.webserver, "external_url", None)):
        if isinstance(candidate, str) and candidate.strip().lower().startswith(
            ("http://", "https://")
        ):
            base_url = candidate.strip().rstrip("/")
            break
    mount_path = "/" + mount_path.strip("/")
    info_lines = [f"MCP endpoint: {base_url}{mount_path}"]
    if runtime_running is not None:
        info_lines.append(f"MCP runtime: {'running' if runtime_running else 'not running'}")
    if active_token_count is not None:
        info_lines.append(f"Active MCP tokens: {active_token_count}")
    if default_policy:
        info_lines.append(f"Default policy: {default_policy}")
    if len(info_lines) > 1:
        info_lines.append(
            "Create tokens with Open Connect Wizard or in Profile → Long-lived access tokens."
        )
    else:
        info_lines.append("Create tokens in Profile → Long-lived access tokens.")
    info_label = "\n".join(info_lines)
    entries: list[ConfigEntry] = [
        ConfigEntry(
            key="info_label",
            type=ConfigEntryType.LABEL,
            label=info_label,
            category="server",
            required=False,
        ),
        ConfigEntry(
            key="open_connect",
            type=ConfigEntryType.ACTION,
            action="open_connect",
            required=False,
        ),
        ConfigEntry(
            key=CONF_REQUIRE_AUTH,
            type=ConfigEntryType.BOOLEAN,
            default_value=True,
            category="server",
            destructive=True,
            required=False,
        ),
        ConfigEntry(
            key=CONF_MOUNT_PATH,
            type=ConfigEntryType.STRING,
            default_value=DEFAULT_MOUNT_PATH,
            category="server",
            advanced=True,
            required=False,
        ),
        ConfigEntry(
            key=CONF_ENFORCE_AUDIENCE,
            type=ConfigEntryType.BOOLEAN,
            default_value=False,
            category="server",
            advanced=True,
            hidden=True,
            required=False,
        ),
        ConfigEntry(
            key=CONF_EXTRA_ALLOWED_ORIGINS,
            type=ConfigEntryType.STRING,
            default_value="",
            category="server",
            advanced=True,
            required=False,
        ),
        ConfigEntry(
            key=CONF_CONNECT_EXTERNAL_URL,
            type=ConfigEntryType.STRING,
            default_value="",
            category="server",
            advanced=True,
            required=False,
        ),
        ConfigEntry(
            key=CONF_TRUST_FORWARDED_PROTO,
            type=ConfigEntryType.BOOLEAN,
            default_value=False,
            category="server",
            advanced=True,
            required=False,
        ),
        _policy_selector(CONF_DEFAULT_POLICY, None, allow_inherit=False),
        ConfigEntry(
            key="policy_summary",
            type=ConfigEntryType.LABEL,
            label=_policy_summary(stored_value_provider),
            description=_POLICY_HELP,
            category="policy",
            required=False,
        ),
        ConfigEntry(
            key=CONF_POLICY_TOKEN_SUFFIXES,
            type=ConfigEntryType.STRING,
            default_value=[],
            multi_value=True,
            hidden=True,
            category="policy",
            required=False,
            value=(
                stored_value_provider(CONF_POLICY_TOKEN_SUFFIXES)
                if stored_value_provider is not None
                else None
            ),
        ),
    ]
    entries.extend(_custom_matrix(CONF_DEFAULT_POLICY))
    entries.append(
        ConfigEntry(
            key=CONF_MANUAL_TOKEN_IDS,
            type=ConfigEntryType.STRING,
            default_value=[],
            multi_value=True,
            category="policy",
            required=False,
            advanced=True,
        )
    )
    entries.extend(
        (
            ConfigEntry(
                key="reset_policy_modes",
                type=ConfigEntryType.ACTION,
                action="reset_policy_modes",
                category="policy",
                destructive=True,
                required=False,
            ),
            ConfigEntry(
                key="reset_token_overrides",
                type=ConfigEntryType.ACTION,
                action="reset_token_overrides",
                category="policy",
                destructive=True,
                required=False,
            ),
        )
    )

    rendered: dict[str, PolicyToken] = {}
    for token in tokens:
        token_id = str(getattr(token, "token_id", "")).strip()
        if token_id:
            rendered[token_id] = PolicyToken(token_id, str(getattr(token, "name", token_id)))
    for token_id in normalize_manual_token_ids(manual_token_ids):
        rendered.setdefault(token_id, PolicyToken(token_id, f"Manual MCP token ·{token_id[-8:]}"))
    for token in sorted(rendered.values(), key=lambda value: (value.name, value.token_id)):
        selector = token_policy_key(token.token_id)
        selector_entry = _policy_selector(selector, token.name, allow_inherit=True)
        if stored_value_provider is not None:
            selector_entry.value = stored_value_provider(selector)
        entries.append(selector_entry)
        matrix = _custom_matrix(selector, token.token_id)
        if stored_value_provider is not None:
            for entry in matrix:
                entry.value = stored_value_provider(entry.key)
        entries.extend(matrix)

    entries.extend(
        (
            _bool(CONF_RES_LIBRARY, True, "mcp_resources"),
            _bool(CONF_RES_PLAYER, True, "mcp_resources"),
            _bool(CONF_RES_PROMPTS, True, "mcp_resources"),
            ConfigEntry(
                key=CONF_DEBUG_EVENT_BUFFER_CAPACITY,
                type=ConfigEntryType.INTEGER,
                default_value=500,
                range=(50, 5000),
                category="debug",
                required=False,
            ),
        )
    )
    return tuple(entries)


def _bool(key: str, default: bool, category: str) -> ConfigEntry:
    """Build one optional boolean provider entry."""
    return ConfigEntry(
        key=key,
        type=ConfigEntryType.BOOLEAN,
        default_value=default,
        category=category,
        required=False,
    )


def _policy_summary(stored_value_provider: Callable[[str], Any] | None) -> str:
    """Return a concise explanation of the currently selected default profile."""
    raw = stored_value_provider(CONF_DEFAULT_POLICY) if stored_value_provider else None
    profile = (
        raw if isinstance(raw, str) and raw in _PROFILE_UI else PolicyProfile.SAFE_QUERIES.value
    )
    title, description = _PROFILE_UI[profile]
    return f"Current default profile: {title}\n{description}"


def _policy_selector(key: str, label: str | None, *, allow_inherit: bool) -> ConfigEntry:
    """Build one profile selector."""
    values = ([INHERIT_POLICY] if allow_inherit else []) + [
        profile.value for profile in PolicyProfile
    ]
    options = [ConfigValueOption(value=value) for value in values]
    return ConfigEntry(
        key=key,
        type=ConfigEntryType.STRING,
        default_value=INHERIT_POLICY if allow_inherit else PolicyProfile.SAFE_QUERIES.value,
        options=options,
        translation_key="policy_token" if label is not None else None,
        translation_params=[label] if label is not None else None,
        category="policy",
        required=False,
    )


def _custom_matrix(selector_key: str, token_id: str | None = None) -> list[ConfigEntry]:
    """Build the conditional 26-capability Custom matrix for one selector."""
    options = [
        ConfigValueOption(
            value=mode.value,
            title=_MODE_UI[mode.value][0],
            description=_MODE_UI[mode.value][1],
        )
        for mode in PolicyMode
    ]
    return [
        ConfigEntry(
            key=policy_mode_key(capability, token_id),
            type=ConfigEntryType.STRING,
            default_value=PolicyMode.DENY.value,
            options=options,
            advanced=True,
            depends_on=selector_key,
            depends_on_value=PolicyProfile.CUSTOM.value,
            label=_CAPABILITY_UI[str(capability)][0],
            description=_CAPABILITY_UI[str(capability)][1],
            category="policy",
            required=False,
        )
        for capability in Capability
    ]


def is_capability_mode_key(key: str) -> bool:
    """Return whether a stored config key is a default or token capability mode."""
    if key.startswith(POLICY_MODE_KEY_PREFIX):
        return key[len(POLICY_MODE_KEY_PREFIX) :] in _CAPABILITY_FRAGMENTS
    if key.startswith(TOKEN_POLICY_KEY_PREFIX):
        remainder = key[len(TOKEN_POLICY_KEY_PREFIX) :]
        return any(remainder.startswith(f"{fragment}_") for fragment in _CAPABILITY_FRAGMENTS)
    return False


def reset_policy_values(
    keys: Iterable[str], *, reset_modes: bool, reset_overrides: bool
) -> dict[str, str]:
    """Return bulk-reset updates for custom capability modes or token overrides."""
    updates: dict[str, str] = {}
    for key in keys:
        if reset_modes and is_capability_mode_key(key):
            updates[key] = PolicyMode.DENY.value
        elif reset_overrides and _POLICY_TOKEN_SELECTOR_RE.fullmatch(key):
            updates[key] = INHERIT_POLICY
    return updates
