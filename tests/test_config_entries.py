"""Tests for retained non-policy provider configuration entries."""

from __future__ import annotations

from typing import TYPE_CHECKING

from provider.config import build_config_entries
from provider.constants import (
    CONF_DEBUG_EVENT_BUFFER_CAPACITY,
    CONF_REQUIRE_AUTH,
    CONF_RES_LIBRARY,
    CONF_RES_PLAYER,
    CONF_RES_PROMPTS,
    DEFAULT_MOUNT_PATH,
    RESOURCE_KEYS,
)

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
