"""Tests for retained non-policy provider configuration entries."""

from __future__ import annotations

from typing import TYPE_CHECKING

from provider.capabilities import Capability
from provider.config import build_config_entries
from provider.constants import (
    CONF_DEBUG_EVENT_BUFFER_CAPACITY,
    CONF_DEFAULT_POLICY,
    CONF_ENFORCE_AUDIENCE,
    CONF_REQUIRE_AUTH,
    CONF_RES_LIBRARY,
    CONF_RES_PLAYER,
    CONF_RES_PROMPTS,
    DEFAULT_MOUNT_PATH,
    RESOURCE_KEYS,
)
from provider.policy_config import policy_mode_key, policy_token_suffix, token_policy_key

if TYPE_CHECKING:
    from unittest.mock import MagicMock


def test_retained_endpoint_resource_and_prompt_entries(mock_mass: MagicMock) -> None:
    """V2 keeps endpoint/auth/Origin/resource/prompt controls and event capacity."""
    entries = {entry.key: entry for entry in build_config_entries(mock_mass, DEFAULT_MOUNT_PATH)}

    assert CONF_REQUIRE_AUTH in entries
    assert entries.keys() >= RESOURCE_KEYS
    assert entries[CONF_RES_LIBRARY].default_value is True
    assert entries[CONF_RES_PLAYER].default_value is True
    assert entries[CONF_RES_PROMPTS].default_value is True
    assert "enable_mcp_app" not in entries
    capacity = entries[CONF_DEBUG_EVENT_BUFFER_CAPACITY]
    assert capacity.default_value == 500
    assert capacity.range == (50, 5000)


def test_info_label_includes_normalized_endpoint(mock_mass: MagicMock) -> None:
    """The runtime info label renders endpoint guidance instead of its structural key."""
    entries = build_config_entries(mock_mass, "mcp/v1")
    info = entries[0]

    assert info.key == "info_label"
    assert info.label == (
        f"MCP endpoint: {mock_mass.webserver.base_url}/mcp/v1\n"
        "Create tokens in Profile → Long-lived access tokens."
    )
    assert info.translation_params is None


def test_info_label_uses_external_ingress_base_when_supplied(mock_mass: MagicMock) -> None:
    """Settings show the ingress-aware endpoint URL when one is detected."""
    entries = build_config_entries(
        mock_mass,
        "/mcp/v1",
        external_base_url="https://ha.example.com/api/hassio_ingress/token123",
    )
    info = entries[0]

    assert info.label == (
        "MCP endpoint: https://ha.example.com/api/hassio_ingress/token123/mcp/v1\n"
        "Create tokens in Profile → Long-lived access tokens."
    )


def test_info_label_renders_runtime_status(mock_mass: MagicMock) -> None:
    """The settings info card reports runtime, token count and default policy."""
    entries = build_config_entries(
        mock_mass,
        "/mcp/v1",
        runtime_running=True,
        active_token_count=2,
        default_policy="Safe queries",
    )
    info = entries[0]

    assert info.label is not None
    assert "MCP runtime: running" in info.label
    assert "Active MCP tokens: 2" in info.label
    assert "Default policy: Safe queries" in info.label
    assert "Open Connect Wizard" in info.label


def test_policy_capabilities_have_human_labels_and_descriptions(mock_mass: MagicMock) -> None:
    """Every custom capability entry explains itself instead of showing only a raw key."""
    entries = build_config_entries(mock_mass, DEFAULT_MOUNT_PATH)
    matrix = [
        entry
        for entry in entries
        if entry.key.startswith("policy_mode_") and entry.key != CONF_DEFAULT_POLICY
    ]

    assert len(matrix) == 26
    raw_keys = {str(capability) for capability in Capability}
    for entry in matrix:
        assert entry.label
        assert entry.label not in raw_keys
        assert entry.description
        assert entry.options
        assert {option.title for option in entry.options} == {"Deny", "Allow", "Confirm"}
        assert all(option.description for option in entry.options)
    assert any(entry.label == "Query: Library search" for entry in matrix)


def test_policy_summary_reflects_selected_default_profile(mock_mass: MagicMock) -> None:
    """The policy help label describes the active default profile."""
    entries = build_config_entries(
        mock_mass,
        DEFAULT_MOUNT_PATH,
        stored_value_provider=lambda key: "Home control" if key == CONF_DEFAULT_POLICY else None,
    )
    summary = next(entry for entry in entries if entry.key == "policy_summary")

    assert summary.label is not None
    assert "Home control" in summary.label
    assert "playback" in summary.label


def test_risky_auth_controls_carry_guardrails(mock_mass: MagicMock) -> None:
    """Destructive auth toggles are marked and unsupported audience enforcement stays hidden."""
    entries = {entry.key: entry for entry in build_config_entries(mock_mass, DEFAULT_MOUNT_PATH)}

    assert entries[CONF_REQUIRE_AUTH].destructive is True
    assert entries[CONF_ENFORCE_AUDIENCE].hidden is True


def test_reset_policy_values_targets_only_requested_keys() -> None:
    """Bulk reset helpers distinguish selectors from capability modes."""
    from provider.config import reset_policy_values  # noqa: PLC0415

    suffix = policy_token_suffix("token-1")
    selector = token_policy_key("token-1")
    token_mode = policy_mode_key("query:library", "token-1")
    default_mode = policy_mode_key("query:library")
    keys = [selector, token_mode, default_mode, "unrelated"]

    modes = reset_policy_values(keys, reset_modes=True, reset_overrides=False)
    overrides = reset_policy_values(keys, reset_modes=False, reset_overrides=True)

    assert modes == {token_mode: "deny", default_mode: "deny"}
    assert overrides == {selector: "Inherit"}
    assert suffix in selector
