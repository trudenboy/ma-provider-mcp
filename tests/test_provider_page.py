"""Tests for Music Assistant Provider Pages integration (Connect Wizard)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp.test_utils import make_mocked_request
from music_assistant_models.auth import Scope, User, UserRole
from music_assistant_models.provider import ProviderManifest

from music_assistant.controllers.webserver.helpers.auth_middleware import user_auth_context
from music_assistant.helpers.menu_actions import read_page
from provider import provider as provider_module
from provider.provider import MCPServerProvider

MANIFEST_PATH = Path(provider_module.__file__).resolve().parent / "manifest.json"


def _make_provider(*, minted: str = "tok_live_123") -> tuple[MCPServerProvider, MagicMock]:
    """Create an MCPServerProvider with minimal mocked webserver auth."""
    mass = MagicMock()
    mass.webserver.base_url = "http://ma.local:8095"
    mass.webserver.auth.create_token = AsyncMock(return_value=minted)
    mass.webserver.auth.get_user_tokens = AsyncMock(return_value=[])
    mass.webserver.auth.get_token_id_from_token = AsyncMock(return_value="tid_1")
    mass.config.get_raw_provider_config_value = MagicMock(return_value=None)

    manifest = ProviderManifest.from_dict(json.loads(MANIFEST_PATH.read_text(encoding="utf-8")))
    config = MagicMock()
    config.instance_id = "fastmcp_server--test"
    config.values = {}
    config.get_value = MagicMock(
        side_effect=lambda key, default=None: "/mcp/v1" if key == "mount_path" else default
    )
    provider = MCPServerProvider(mass, manifest, config)
    return provider, mass


def test_manifest_declares_valid_provider_page_and_docs_url() -> None:
    """manifest.json passes MA's read_page() validation and points docs at the provider site."""
    raw = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    page, problems = read_page(raw.get("page"))
    assert problems == []
    assert page is not None
    assert page.label == "MCP Connect Wizard"
    assert page.scope == Scope.PROVIDERS_READ
    assert page.icon == "mdi-connection"
    assert raw["documentation"] == "https://trudenboy.github.io/ma-provider-mcp/"


async def test_handle_page_request_serves_wizard_html() -> None:
    """GET '' serves the sandbox-compatible Connect Wizard HTML without connect-src 'self'."""
    provider, _ = _make_provider()
    req = make_mocked_request("GET", "/provider_page/sess1/")
    resp = await provider.handle_page_request(req, "")
    assert resp.status == 200
    assert resp.content_type == "text/html"
    csp = resp.headers["Content-Security-Policy"]
    assert "connect-src http: https:" in csp
    assert "connect-src 'self'" not in csp
    body = getattr(resp, "body", b"")
    assert b"API_BASE" in body
    assert b'id="signed-in"' in body
    assert b"showSignedIn" in body
    assert b"wizardUrl" in body


async def test_handle_page_request_info_returns_authenticated_user() -> None:
    """GET 'info' returns wizard metadata with authenticated=True for the MA page user."""
    provider, _ = _make_provider()
    user = User(user_id="u1", username="alice", role=UserRole.USER)
    req = make_mocked_request("GET", "/provider_page/sess1/info")
    with user_auth_context(user):
        resp = await provider.handle_page_request(req, "info")
    assert resp.status == 200
    data = json.loads(getattr(resp, "body", b"{}"))
    assert data["authenticated"] is True
    assert data["user"] == {"user_id": "u1", "username": "alice", "role": "user"}
    assert data["mount_path"] == "/mcp/v1"
    assert data["clients"]


async def test_handle_page_request_info_uses_ingress_aware_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Behind HA ingress the page advertises ingress URLs, not the internal base URL."""
    provider, _ = _make_provider()
    user = User(user_id="u1", username="alice", role=UserRole.USER)
    req = make_mocked_request(
        "GET",
        "/provider_page/sess1/info",
        headers={
            "X-Forwarded-Host": "ha.example.com",
            "X-Forwarded-Proto": "https",
            "X-Ingress-Path": "/api/hassio_ingress/token123",
        },
    )
    monkeypatch.setattr(
        "provider.connect.handlers._is_request_via_ha_ingress",
        lambda _request: True,
    )
    with user_auth_context(user):
        resp = await provider.handle_page_request(req, "info")
    data = json.loads(getattr(resp, "body", b"{}"))

    assert data["mcp_url_advertised"] == (
        "https://ha.example.com/api/hassio_ingress/token123/mcp/v1"
    )
    assert data["wizard_url"] == (
        "https://ha.example.com/api/hassio_ingress/token123/provider_page/sess1/"
    )


async def test_handle_page_request_info_ignores_forwarded_headers_without_ingress(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spoofed forwarded headers on a direct request do not rewrite the advertised URL."""
    provider, _ = _make_provider()
    user = User(user_id="u1", username="alice", role=UserRole.USER)
    req = make_mocked_request(
        "GET",
        "/provider_page/sess1/info",
        headers={
            "X-Forwarded-Host": "evil.example",
            "X-Forwarded-Proto": "https",
            "X-Ingress-Path": "/api/hassio_ingress/token123",
        },
    )
    monkeypatch.setattr(
        "provider.connect.handlers._is_request_via_ha_ingress",
        lambda _request: False,
    )
    with user_auth_context(user):
        resp = await provider.handle_page_request(req, "info")
    data = json.loads(getattr(resp, "body", b"{}"))

    assert data["mcp_url_advertised"] == "http://ma.local:8095/mcp/v1"
    assert data["wizard_url"] == "http://ma.local:8095/provider_page/sess1/"


async def test_handle_page_request_info_uses_configured_external_url() -> None:
    """connect_external_url supplies ingress-aware URLs when request headers are absent."""
    provider, _ = _make_provider()
    cast("MagicMock", provider.config).get_value.side_effect = lambda key, default=None: {
        "mount_path": "/mcp/v1",
        "connect_external_url": "https://ha.example.com/api/hassio_ingress/token123/",
    }.get(key, default)
    user = User(user_id="u1", username="alice", role=UserRole.USER)
    req = make_mocked_request("GET", "/provider_page/sess1/info")
    with user_auth_context(user):
        resp = await provider.handle_page_request(req, "info")
    data = json.loads(getattr(resp, "body", b"{}"))

    assert data["mcp_url_advertised"] == (
        "https://ha.example.com/api/hassio_ingress/token123/mcp/v1"
    )
    assert data["wizard_url"] == (
        "https://ha.example.com/api/hassio_ingress/token123/provider_page/sess1/"
    )


async def test_handle_page_request_token_mints_for_current_user() -> None:
    """POST 'token' mints a per-client long-lived token directly for the MA page user."""
    provider, mass = _make_provider(minted="tok_claude_99")
    user = User(user_id="u1", username="alice", role=UserRole.ADMIN)
    req = make_mocked_request("POST", "/provider_page/sess1/token")
    req.json = AsyncMock(return_value={"client_id": "claude-code"})  # type: ignore[method-assign]
    with user_auth_context(user):
        resp = await provider.handle_page_request(req, "token")
    assert resp.status == 200
    data = json.loads(getattr(resp, "body", b"{}"))
    assert data == {"token": "tok_claude_99"}
    mass.webserver.auth.create_token.assert_awaited_once()
    call_kwargs: dict[str, Any] = mass.webserver.auth.create_token.call_args.kwargs
    assert call_kwargs["user"] is user
    assert call_kwargs["is_long_lived"] is True


async def test_handle_page_request_token_rejects_guest_user() -> None:
    """POST 'token' refuses guest accounts with 403."""
    provider, mass = _make_provider()
    guest = User(user_id="g1", username="guest", role=UserRole.GUEST)
    req = make_mocked_request("POST", "/provider_page/sess1/token")
    req.json = AsyncMock(return_value={"client_id": "claude-code"})  # type: ignore[method-assign]
    with user_auth_context(guest):
        resp = await provider.handle_page_request(req, "token")
    assert resp.status == 403
    mass.webserver.auth.create_token.assert_not_awaited()


@pytest.mark.parametrize(
    ("method", "path", "expected_status"),
    [
        ("POST", "", 405),
        ("POST", "info", 405),
        ("GET", "token", 405),
        ("GET", "unknown", 404),
    ],
)
async def test_handle_page_request_method_and_route_guards(
    method: str, path: str, expected_status: int
) -> None:
    """Unsupported methods return 405 and unknown subpaths return 404."""
    provider, _ = _make_provider()
    req = make_mocked_request(method, f"/provider_page/sess1/{path}")
    resp = await provider.handle_page_request(req, path)
    assert resp.status == expected_status


async def test_handle_page_request_token_requires_authenticated_user() -> None:
    """POST 'token' without an active user_auth_context fails closed with 401."""
    provider, _ = _make_provider()
    req = make_mocked_request("POST", "/provider_page/sess1/token")
    req.json = AsyncMock(return_value={"client_id": "claude-code"})  # type: ignore[method-assign]
    with user_auth_context(SimpleNamespace(user_id="u1", enabled=False)):  # type: ignore[arg-type]
        resp = await provider.handle_page_request(req, "token")
    assert resp.status == 401
