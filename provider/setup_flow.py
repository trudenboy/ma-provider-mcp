"""Setup flow for connecting an MCP client."""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any, cast

from music_assistant_models.config_entries import ConfigEntry, ConfigValueOption
from music_assistant_models.enums import ConfigEntryType

from music_assistant.models.setup_flow import SetupFlowError, StepExpiredError

from ._init_helpers import _dispatch_open_connect
from .config import build_config_entries
from .connect import mount_connect_wizard
from .connect.clients import CLIENTS
from .constants import (
    CONF_CONNECT_EXTERNAL_URL,
    CONF_DEFAULT_POLICY,
    CONF_EXTRA_ALLOWED_ORIGINS,
    CONF_MOUNT_PATH,
    CONF_TRUST_FORWARDED_PROTO,
    DEFAULT_MOUNT_PATH,
)
from .policy import policy_details
from .policy_config import build_policy_resolver

if TYPE_CHECKING:
    from collections.abc import Callable

    from music_assistant_models.config_entries import ConfigValueType, ProviderConfig

    from music_assistant.mass import MusicAssistant
    from music_assistant.models.setup_flow import SetupSession

SETUP_CLIENT_KEY = "setup_target_client"
SETUP_ACTION_KEY = "setup_connect_action"
SETUP_WIZARD_TIMEOUT = 1800.0


async def run_setup(session: SetupSession) -> None:
    """Collect onboarding options, open the Connect Wizard and finish on callback."""
    values = _effective_values(session)
    answers = await session.form(_setup_form_entries(session.mass, values), step_id="options")
    client_id = str(answers.pop(SETUP_CLIENT_KEY, "") or "")
    setup_options = {
        key: answers[key]
        for key in (CONF_DEFAULT_POLICY, CONF_CONNECT_EXTERNAL_URL)
        if key in answers
    }
    values.update(setup_options)
    mount_path = str(values.get(CONF_MOUNT_PATH) or DEFAULT_MOUNT_PATH)

    while True:
        instance_id = session.context.instance_id
        provider = (
            session.mass.get_provider(instance_id, return_unavailable=True) if instance_id else None
        )
        unmount: Callable[[], None] | None = None
        if provider is None:
            resolver = build_policy_resolver(cast("ProviderConfig", _ValuesConfig(values)))
            unmount = await mount_connect_wizard(
                session.mass,
                mount_path,
                default_profile_provider=_profile_provider(resolver),
                extra_origins_csv=str(values.get(CONF_EXTRA_ALLOWED_ORIGINS) or ""),
                trust_forwarded_proto=bool(values.get(CONF_TRUST_FORWARDED_PROTO)),
                external_base_url=str(values.get(CONF_CONNECT_EXTERNAL_URL) or "") or None,
                policy_details_provider=_details_provider(resolver),
                # The MCP runtime starts after this flow finishes; do not fail the
                # token check just because the endpoint is still being mounted.
                server_status_provider=lambda: {"running": True},
            )
        try:
            wizard_url = await _dispatch_open_connect(
                session.mass,
                values,
                setup_callback_path=session.callback_path,
                setup_client=client_id or None,
            )
            if wizard_url is None:
                raise SetupFlowError(
                    "Unable to open the MCP Connect Wizard; check the provider logs.",
                    translation_key="connect_wizard_unavailable",
                    translation_owner=f"provider.{session.context.domain}",
                )
            try:
                await session.external(
                    wizard_url,
                    step_id="connect",
                    expires_in=SETUP_WIZARD_TIMEOUT,
                )
                break
            except StepExpiredError:
                action = await _choose_timeout_action(session)
                if action == "reopen":
                    continue
                if action == "manual":
                    await _show_manual_instructions(session, wizard_url)
                break
        finally:
            if unmount is not None:
                unmount()
    await session.finish({}, options=setup_options)


def _setup_form_entries(
    mass: MusicAssistant, values: dict[str, ConfigValueType]
) -> list[ConfigEntry]:
    """Build the first setup step: client preference, policy and optional URL."""
    return [
        ConfigEntry(
            key=SETUP_CLIENT_KEY,
            type=ConfigEntryType.STRING,
            default_value="",
            options=[
                ConfigValueOption(value="", title="Choose in the wizard"),
                *[ConfigValueOption(value=client.id, title=client.label) for client in CLIENTS],
            ],
            category="policy",
            required=False,
        ),
        _copy_config_entry(mass, values, CONF_DEFAULT_POLICY),
        _copy_config_entry(mass, values, CONF_CONNECT_EXTERNAL_URL),
    ]


def _profile_provider(resolver: Any) -> Callable[[], str]:
    """Return a zero-argument default-profile provider bound to one resolver."""
    return lambda: resolver.resolve(None).profile.value


def _details_provider(resolver: Any) -> Callable[[], dict[str, object]]:
    """Return a zero-argument policy-details provider bound to one resolver."""
    return lambda: policy_details(resolver.resolve(None))


def _copy_config_entry(
    mass: MusicAssistant, values: dict[str, ConfigValueType], key: str
) -> ConfigEntry:
    """Build one setup form entry carrying the stored or default config value."""
    entries = build_config_entries(mass, DEFAULT_MOUNT_PATH)
    base = next(entry for entry in entries if entry.key == key)
    value = values.get(key, base.default_value)
    return dataclasses.replace(base, value=value, advanced=False)


async def _choose_timeout_action(session: SetupSession) -> str:
    """Ask what to do after the wizard step timed out."""
    answer = await session.form(
        [
            ConfigEntry(
                key=SETUP_ACTION_KEY,
                type=ConfigEntryType.STRING,
                default_value="reopen",
                options=[
                    ConfigValueOption(value="reopen", title="Open the Connect Wizard again"),
                    ConfigValueOption(
                        value="skip", title="Finish setup without connecting a client yet"
                    ),
                    ConfigValueOption(value="manual", title="Show manual setup instructions"),
                ],
                category="policy",
                required=False,
            )
        ],
        step_id="connect_timeout",
    )
    action = str(answer.get(SETUP_ACTION_KEY) or "reopen")
    return action if action in {"reopen", "skip", "manual"} else "reopen"


async def _show_manual_instructions(session: SetupSession, wizard_url: str) -> None:
    """Show the wizard URL for manual setup and finish after acknowledgement."""
    await session.form(
        [
            ConfigEntry(
                key="setup_manual_instructions",
                type=ConfigEntryType.LABEL,
                label=(
                    "Open the Connect Wizard URL on the device where you configure your MCP "
                    "client, generate the client configuration, then save to finish setup."
                ),
                required=False,
            )
        ],
        step_id="manual",
        last_step=True,
        copy_text=wizard_url,
    )


def _effective_values(session: SetupSession) -> dict[str, ConfigValueType]:
    """Return stored option values overlaid on the MCP provider defaults."""
    entries = build_config_entries(session.mass, DEFAULT_MOUNT_PATH)
    values = {entry.key: entry.default_value for entry in entries}
    values.update(session.context.values)
    return values


class _ValuesConfig:
    """Minimal ProviderConfig-compatible view over setup-flow values."""

    def __init__(self, values: dict[str, ConfigValueType]) -> None:
        self._values = values

    def get_value(self, key: str, default: ConfigValueType = None) -> ConfigValueType:
        """Return one setup value or its caller-supplied default."""
        return self._values.get(key, default)
