"""
MCP Server provider — main PluginProvider implementation.

The provider is a thin lifecycle wrapper over :class:`MCPServerRuntime` from
``server.py``. ``handle_async_init`` constructs the runtime and starts it;
``unload`` shuts it down; ``update_config`` either hot-swaps request policy
middleware (for permission-only changes) or restarts the runtime.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Mapping
from contextlib import suppress
from typing import TYPE_CHECKING, Any

from music_assistant.models.plugin import PluginProvider

from .constants import is_hot_swappable_key

if TYPE_CHECKING:
    from aiohttp import web
    from music_assistant_models.config_entries import (
        ConfigActionResult,
        ConfigEntry,
        ProviderConfig,
    )

    from .commands import ProviderCommandSet
    from .connect import WizardContext
    from .server import MCPServerRuntime


LOGGER = logging.getLogger(__name__)


class MCPServerProvider(PluginProvider):  # type: ignore[misc, unused-ignore]
    """Music Assistant plugin provider wrapping an MCP server runtime."""

    _runtime: MCPServerRuntime | None = None
    _commands: ProviderCommandSet | None = None
    _wizard_token_mint_locks: dict[tuple[str, str], asyncio.Lock] | None = None

    async def get_config_entries(self) -> tuple[ConfigEntry, ...]:
        """Return Config entries to configure this provider."""
        from ._init_helpers import _current_external_base_url  # noqa: PLC0415
        from .config import build_config_entries  # noqa: PLC0415
        from .constants import (  # noqa: PLC0415
            CONF_CONNECT_EXTERNAL_URL,
            CONF_DEFAULT_POLICY,
            CONF_MANUAL_TOKEN_IDS,
            CONF_MOUNT_PATH,
            DEFAULT_MOUNT_PATH,
        )
        from .policy_config import current_user_mcp_tokens  # noqa: PLC0415

        tokens = await current_user_mcp_tokens(self.mass)
        external_base_url = _current_external_base_url(self.mass)
        if not external_base_url:
            configured = self.get_config_value(CONF_CONNECT_EXTERNAL_URL)
            if isinstance(configured, str) and configured.strip().lower().startswith(
                ("http://", "https://")
            ):
                external_base_url = configured.strip().rstrip("/")
        default_policy = str(self.get_config_value(CONF_DEFAULT_POLICY) or "") or None
        return build_config_entries(
            self.mass,
            str(self.get_config_value(CONF_MOUNT_PATH, DEFAULT_MOUNT_PATH)),
            tokens=tokens,
            manual_token_ids=self.get_config_value(CONF_MANUAL_TOKEN_IDS, []) or (),
            stored_value_provider=self._raw_policy_value,
            external_base_url=external_base_url,
            runtime_running=self._runtime is not None,
            active_token_count=len(tokens),
            default_policy=default_policy,
        )

    async def handle_config_action(
        self, action: str
    ) -> tuple[ConfigEntry, ...] | ConfigActionResult | None:
        """Handle a one-shot config action button press and report its outcome."""
        if action == "open_connect":
            from music_assistant_models.config_entries import ConfigActionResult  # noqa: PLC0415
            from music_assistant_models.errors import ActionUnavailable  # noqa: PLC0415

            from ._init_helpers import _dispatch_open_connect  # noqa: PLC0415
            from .constants import CONF_CONNECT_EXTERNAL_URL, CONF_MOUNT_PATH  # noqa: PLC0415

            page_url = self._provider_page_url()
            if page_url is not None:
                return self._action_open_url_result(page_url)
            url = await _dispatch_open_connect(
                self.mass,
                {
                    CONF_MOUNT_PATH: self.get_config_value(CONF_MOUNT_PATH),
                    CONF_CONNECT_EXTERNAL_URL: self.get_config_value(CONF_CONNECT_EXTERNAL_URL),
                },
            )
            if url is None:
                raise ActionUnavailable(
                    "The Connect Wizard could not be opened; check the provider logs.",
                    translation_key="connect_wizard_unavailable",
                    translation_owner=self.translation_owner,
                )
            return self._action_open_url_result(url)
        if action in {"reset_policy_modes", "reset_token_overrides"}:
            from music_assistant_models.config_entries import ConfigActionResult  # noqa: PLC0415

            return ConfigActionResult(message=await self._reset_policy(action))
        return await super().handle_config_action(action)

    async def handle_page_request(self, request: web.Request, path: str) -> web.StreamResponse:
        """Serve the Connect Wizard via Music Assistant's sandboxed Provider Pages."""
        from .connect import handle_connect_page_request  # noqa: PLC0415

        return await handle_connect_page_request(self._build_wizard_context(), request, path)

    async def handle_async_init(self) -> None:
        """Build policy runtime, register commands, then mount MCP atomically."""
        from .commands import ProviderCommandSet  # noqa: PLC0415
        from .server import MCPServerRuntime  # noqa: PLC0415

        runtime = MCPServerRuntime(
            self.mass,
            self.config,
            self.logger,
            policy_change_callback=self._apply_policy_token_ids,
        )
        self._runtime = runtime
        self._commands = ProviderCommandSet(
            self.mass,
            config_provider=lambda: self.config,
            policy_provider=self._resolve_command_policy,
            diagnostics_provider=lambda: (
                self._runtime.dynamic_diagnostics()
                if self._runtime is not None
                else {"available": False, "last_error": "MCP runtime not started"}
            ),
            audit_client_id_provider=self._resolve_audit_client_id,
            raw_policy_value_provider=self._raw_policy_value,
        )
        try:
            self._commands.start()
            await runtime.start()
        except BaseException:
            try:
                if self._runtime is not None:
                    with suppress(BaseException):
                        await self._runtime.stop()
            finally:
                try:
                    if self._commands is not None:
                        with suppress(BaseException):
                            self._commands.stop()
                finally:
                    self._runtime = None
                    self._commands = None
            raise

    async def loaded_in_mass(self) -> None:
        """Log the public URL once everything is wired up."""
        if self._runtime is not None:
            self.logger.info("MCP server mounted at %s", self._runtime.public_url)

    async def unload(self, is_removed: bool = False) -> None:
        """Stop the MCP endpoint before withdrawing its MA commands."""
        _ = is_removed  # Required by Music Assistant's provider lifecycle signature.
        try:
            if self._runtime is not None:
                await self._runtime.stop()
        finally:
            self._runtime = None
            try:
                if self._commands is not None:
                    self._commands.stop()
            finally:
                self._commands = None

    async def update_config(self, config: ProviderConfig, changed_keys: set[str]) -> None:
        """Apply config changes — hot-swap when possible, restart otherwise."""
        self.config = config
        self._persist_policy_suffix_index(config, changed_keys)
        if self._commands is not None:
            self._commands.update_config(config)
        if self._runtime is None:
            if self._commands is not None:
                await self._start_runtime(config)
            return
        normalized_keys = {k.removeprefix("values/") for k in changed_keys}
        if all(is_hot_swappable_key(key) for key in normalized_keys):
            await self._runtime.apply_config_change(config, normalized_keys)
        else:
            await self._runtime.stop()
            self._runtime = None
            await self._start_runtime(config)

    async def _start_runtime(self, config: ProviderConfig) -> None:
        """Create and start a runtime, leaving no failed instance attached."""
        from .server import MCPServerRuntime  # noqa: PLC0415

        if self._commands is not None:
            self._commands.update_config(config, active_token_ids=frozenset())
        runtime = MCPServerRuntime(
            self.mass,
            config,
            self.logger,
            policy_change_callback=self._apply_policy_token_ids,
        )
        self._runtime = runtime
        try:
            await runtime.start()
        except BaseException:
            self._runtime = None
            with suppress(BaseException):
                await runtime.stop()
            raise

    def _build_wizard_context(self) -> WizardContext:
        """Build a Connect Wizard context backed by the active runtime when running."""
        from .connect import WizardContext  # noqa: PLC0415
        from .constants import (  # noqa: PLC0415
            CONF_CONNECT_EXTERNAL_URL,
            CONF_MOUNT_PATH,
            CONF_TRUST_FORWARDED_PROTO,
            DEFAULT_MOUNT_PATH,
        )

        mount_path = str(self.get_config_value(CONF_MOUNT_PATH, DEFAULT_MOUNT_PATH))
        runtime = self._runtime
        identity_binder = None
        if runtime is not None:
            token_identities = getattr(runtime, "_token_identities", None)
            if token_identities is not None:
                identity_binder = lambda bearer, user_id, token_id: token_identities.bind(  # noqa: E731
                    bearer, user_id=user_id, token_id=token_id
                )

        def _default_profile() -> str:
            if runtime is not None:
                return str(runtime.policy_resolver.resolve(None).profile.value)
            return str(self._resolve_command_policy(None).profile.value)

        def _policy_details_summary() -> dict[str, Any]:
            from .policy import policy_details  # noqa: PLC0415

            snapshot = (
                runtime.policy_resolver.resolve(None)
                if runtime is not None
                else self._resolve_command_policy(None)
            )
            return policy_details(snapshot)

        def _server_status() -> dict[str, Any]:
            return {
                "running": runtime is not None,
                "public_url": runtime.public_url if runtime is not None else None,
            }

        if self._wizard_token_mint_locks is None:
            self._wizard_token_mint_locks = {}
        return WizardContext(
            mass=self.mass,
            mount_path=mount_path,
            default_profile_provider=_default_profile,
            origin_check=lambda _request: True,
            trust_forwarded_proto=bool(self.get_config_value(CONF_TRUST_FORWARDED_PROTO, False)),
            identity_binder=identity_binder,
            token_mint_locks=self._wizard_token_mint_locks,
            external_base_url=str(self.get_config_value(CONF_CONNECT_EXTERNAL_URL) or "") or None,
            policy_details_provider=_policy_details_summary,
            server_status_provider=_server_status,
        )

    def _resolve_command_policy(self, bearer_token: str | None) -> Any:
        """Resolve through the currently attached runtime for every handler call."""
        runtime = self._runtime
        resolver = getattr(runtime, "resolve_request_policy", None)
        if callable(resolver):
            return resolver(bearer_token)
        from .policy_config import build_policy_resolver  # noqa: PLC0415

        return build_policy_resolver(
            self.config,
            raw_value_provider=self._raw_policy_value,
        ).resolve(None)

    def _resolve_audit_client_id(self, bearer_token: str | None) -> str:
        """Resolve a safe audit label through the currently attached runtime."""
        runtime = self._runtime
        resolver = getattr(runtime, "audit_client_id", None)
        if callable(resolver):
            return str(resolver(bearer_token))
        from .audit import NO_TOKEN_CLIENT_ID  # noqa: PLC0415

        return NO_TOKEN_CLIENT_ID

    def _provider_page_url(self) -> str | None:
        """Return an ingress-aware URL for the provider page when MA supports pages."""
        page = getattr(getattr(self, "manifest", None), "page", None)
        open_page = getattr(self.mass, "open_provider_page", None)
        if page is None or not callable(open_page):
            return None
        instance_id = str(getattr(self.config, "instance_id", "") or "")
        if not instance_id:
            return None
        try:
            relative = open_page(instance_id)
        # ma-allow: MA002 fall back to the legacy wizard when the page cannot open
        except Exception:  # noqa: BLE001 - fall back to the legacy wizard
            LOGGER.debug("Connect Wizard: provider page unavailable", exc_info=True)
            return None
        if not isinstance(relative, str) or not relative:
            return None
        from ._init_helpers import _current_external_base_url  # noqa: PLC0415
        from .constants import CONF_CONNECT_EXTERNAL_URL  # noqa: PLC0415

        base = _current_external_base_url(self.mass)
        if not base:
            configured = self.get_config_value(CONF_CONNECT_EXTERNAL_URL)
            if isinstance(configured, str) and configured.strip().lower().startswith(
                ("http://", "https://")
            ):
                base = configured.strip().rstrip("/")
        if not base:
            server_external = getattr(self.mass.webserver, "external_url", None)
            if isinstance(server_external, str) and server_external.strip().lower().startswith(
                ("http://", "https://")
            ):
                base = server_external.strip().rstrip("/")
            else:
                base = str(getattr(self.mass.webserver, "base_url", "") or "").rstrip("/")
        if not base:
            return None
        return f"{base}/{relative.lstrip('/')}"

    def _action_open_url_result(self, url: str) -> ConfigActionResult:
        """Return an action result, guarding community providers against insecure URLs."""
        from urllib.parse import urlsplit  # noqa: PLC0415

        from music_assistant_models.config_entries import ConfigActionResult  # noqa: PLC0415
        from music_assistant_models.enums import ProviderTier  # noqa: PLC0415

        tier = getattr(getattr(self, "manifest", None), "tier", None)
        is_community = tier == ProviderTier.COMMUNITY or str(tier).lower() == "community"
        if is_community and urlsplit(url).scheme.lower() != "https":
            LOGGER.warning(
                "Connect Wizard: not returning non-HTTPS open_url for community provider"
            )
            return ConfigActionResult(
                message=(
                    "The Connect Wizard cannot open directly over a non-HTTPS address "
                    "from a community provider. Open the MCP Connect Wizard from the "
                    "Music Assistant Extras menu, or configure an HTTPS external URL."
                ),
                translation_key="open_connect_https_required",
                translation_owner=self.translation_owner,
            )
        return ConfigActionResult(open_url=url)

    async def _reset_policy(self, action: str) -> str:
        """Apply one bulk policy reset action and return its human-readable result."""
        from music_assistant_models.errors import ActionUnavailable  # noqa: PLC0415

        from .config import reset_policy_values  # noqa: PLC0415

        stored = getattr(getattr(self, "config", None), "values", None)
        keys = [str(key) for key in stored] if isinstance(stored, Mapping) else []
        updates = reset_policy_values(
            keys,
            reset_modes=action == "reset_policy_modes",
            reset_overrides=action == "reset_token_overrides",
        )
        if not updates:
            return "Nothing to reset: no matching custom policy values are configured."
        save = getattr(getattr(self.mass, "config", None), "save_provider_config", None)
        if not callable(save):
            raise ActionUnavailable("Unable to save provider policy configuration")
        domain = str(getattr(getattr(self, "manifest", None), "domain", "fastmcp_server"))
        instance_id = str(getattr(self.config, "instance_id", "") or "")
        try:
            await save(domain, updates, instance_id=instance_id)
        except Exception as err:
            raise ActionUnavailable("Unable to reset provider policy configuration") from err
        if action == "reset_policy_modes":
            return f"Reset {len(updates)} custom capability mode(s) to Deny."
        return f"Reset {len(updates)} token policy override(s) to Inherit."

    def _apply_policy_token_ids(self, token_ids: frozenset[str]) -> None:
        """Refresh event retention when authenticated token identities change."""
        if self._commands is not None:
            self._commands.update_config(self.config, active_token_ids=token_ids)

    def _raw_policy_value(self, key: str) -> object:
        """Read one preserved policy value through MA's sanctioned raw API."""
        from .policy_config import raw_provider_config_value  # noqa: PLC0415

        return raw_provider_config_value(
            self.mass, str(getattr(getattr(self, "config", None), "instance_id", "")), key
        )

    def _persist_policy_suffix_index(
        self,
        config: ProviderConfig,
        changed_keys: set[str],
    ) -> None:
        """Persist non-reversible suffixes for newly rendered token policy rows."""
        from .constants import CONF_POLICY_TOKEN_SUFFIXES  # noqa: PLC0415

        suffixes = {
            match.group(1)
            for key in changed_keys
            if (match := re.search(r"([0-9a-f]{64})$", key.removeprefix("values/")))
        }
        if not suffixes:
            return
        current = config.get_value(CONF_POLICY_TOKEN_SUFFIXES, [])
        if isinstance(current, list | tuple | set | frozenset):
            suffixes.update(
                str(value) for value in current if re.fullmatch(r"[0-9a-f]{64}", str(value))
            )
        ordered = sorted(suffixes)
        entry = getattr(config, "values", {}).get(CONF_POLICY_TOKEN_SUFFIXES)
        if entry is not None:
            entry.value = ordered
        config_controller = getattr(self.mass, "config", None)
        setter = getattr(config_controller, "set_raw_provider_config_value", None)
        instance_id = str(getattr(config, "instance_id", ""))
        if callable(setter) and instance_id:
            setter(
                instance_id,
                CONF_POLICY_TOKEN_SUFFIXES,
                ordered,
                immediate=True,
            )
