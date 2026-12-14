"""Tests for the MCP Connect Wizard setup flow."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from unittest import mock

import pytest
from aiohttp.test_utils import make_mocked_request

pytest.importorskip("music_assistant.models.setup_flow")

from music_assistant.models.setup_flow import SetupFlowContext, SetupSession
from provider import setup_flow
from provider.constants import CONF_CONNECT_EXTERNAL_URL, CONF_DEFAULT_POLICY


async def _wait_for(predicate: Any) -> Any:
    """Wait for a setup-flow state transition."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if result := predicate():
            return result
        await asyncio.sleep(0.01)
    raise AssertionError("setup-flow state did not change")


def _step_matching(session: SetupSession, step_type: str, step_id: str | None = None) -> Any:
    """Return the current step when it matches the requested type and optional id."""
    step = session.current_step
    if step is None:
        return None
    actual_type = getattr(step.type, "value", step.type)
    if actual_type != step_type:
        return None
    if step_id is not None and step.step_id != step_id:
        return None
    return step


def _setup_session(mass: mock.Mock, finish: Any) -> SetupSession:
    """Build a setup session wired to the test finish handler."""
    return SetupSession(
        mass,
        "a1b2",
        SetupFlowContext(kind="setup", reason="user", domain="fastmcp_server"),
        finish,
    )


def _mass_with_routes() -> tuple[mock.Mock, dict[str, Any]]:
    """Return a mock mass with dynamic route registration tracked in a dict."""
    routes: dict[str, Any] = {}
    mass = mock.Mock()
    mass.webserver.base_url = "http://localhost:8095/ma"
    mass.players.all_players.return_value = []
    mass.get_provider.return_value = None

    def register_dynamic_route(path: str, handler: Any, method: str = "*") -> Any:
        del method
        routes[path] = handler
        return lambda: routes.pop(path, None)

    mass.webserver.register_dynamic_route.side_effect = register_dynamic_route
    return mass, routes


async def test_setup_collects_options_then_finishes_after_callback() -> None:
    """Setup shows onboarding options, opens the wizard and finishes on callback."""
    mass, routes = _mass_with_routes()
    finish_options: dict[str, Any] = {}

    async def finish(session: SetupSession, values: dict[str, Any]) -> dict[str, str]:
        finish_options.update(session.finish_options)
        assert values == {}
        return {"instance_id": "fastmcp_server"}

    session = _setup_session(mass, finish)
    unmount = mock.Mock()
    with (
        mock.patch.object(
            setup_flow,
            "mount_connect_wizard",
            mock.AsyncMock(return_value=unmount),
        ) as mount,
        mock.patch.object(
            setup_flow,
            "_dispatch_open_connect",
            mock.AsyncMock(return_value="http://localhost:8095/ma/mcp/v1/connect"),
        ) as dispatch,
    ):
        task = asyncio.create_task(setup_flow.run_setup(session))
        form_step = await _wait_for(lambda: _step_matching(session, "form", "options"))
        entry_keys = {entry.key for entry in form_step.entries}
        assert entry_keys >= {
            setup_flow.SETUP_CLIENT_KEY,
            CONF_DEFAULT_POLICY,
            CONF_CONNECT_EXTERNAL_URL,
        }
        client_entry = next(
            entry for entry in form_step.entries if entry.key == setup_flow.SETUP_CLIENT_KEY
        )
        assert {option.value for option in client_entry.options} >= {"wizard", "cursor"}

        session.handle_submit(
            {
                setup_flow.SETUP_CLIENT_KEY: "cursor",
                CONF_DEFAULT_POLICY: "Home control",
                CONF_CONNECT_EXTERNAL_URL: "https://ha.example.com/addon",
            }
        )
        await _wait_for(lambda: _step_matching(session, "external", "connect"))
        assert not session.finished
        callback_path = f"/setup_flow/callback/{session.flow_id}"
        await routes[callback_path](make_mocked_request("GET", callback_path))
        await _wait_for(lambda: session.finished)
        await task

    mount.assert_awaited_once()
    dispatch.assert_awaited_once()
    assert dispatch.await_args is not None
    assert dispatch.await_args.kwargs["setup_callback_path"] == callback_path
    assert dispatch.await_args.kwargs["setup_client"] == "cursor"
    unmount.assert_called_once_with()
    assert finish_options == {
        CONF_DEFAULT_POLICY: "Home control",
        CONF_CONNECT_EXTERNAL_URL: "https://ha.example.com/addon",
    }


@pytest.mark.parametrize(
    ("action", "expected_step"),
    [("skip", None), ("manual", "manual")],
)
async def test_setup_timeout_can_finish_or_show_manual(
    monkeypatch: pytest.MonkeyPatch, action: str, expected_step: str | None
) -> None:
    """After the wizard times out the user can finish now or view manual setup."""
    mass, _routes = _mass_with_routes()
    finish_options: dict[str, Any] = {}

    async def finish(session: SetupSession, values: dict[str, Any]) -> dict[str, str]:
        del values
        finish_options.update(session.finish_options)
        return {"instance_id": "fastmcp_server"}

    session = _setup_session(mass, finish)
    unmount = mock.Mock()
    monkeypatch.setattr(setup_flow, "SETUP_WIZARD_TIMEOUT", 0.01)
    with (
        mock.patch.object(
            setup_flow,
            "mount_connect_wizard",
            mock.AsyncMock(return_value=unmount),
        ) as mount,
        mock.patch.object(
            setup_flow,
            "_dispatch_open_connect",
            mock.AsyncMock(return_value="http://localhost:8095/ma/mcp/v1/connect"),
        ),
    ):
        task = asyncio.create_task(setup_flow.run_setup(session))
        await _wait_for(lambda: _step_matching(session, "form", "options"))
        session.handle_submit(
            {
                setup_flow.SETUP_CLIENT_KEY: "wizard",
                CONF_DEFAULT_POLICY: "Safe queries",
                CONF_CONNECT_EXTERNAL_URL: "",
            }
        )
        await _wait_for(lambda: _step_matching(session, "external", "connect"))
        timeout_step = await _wait_for(lambda: _step_matching(session, "form", "connect_timeout"))
        action_entry = next(
            entry for entry in timeout_step.entries if entry.key == setup_flow.SETUP_ACTION_KEY
        )
        assert {option.value for option in action_entry.options} == {
            "reopen",
            "skip",
            "manual",
        }
        session.handle_submit({setup_flow.SETUP_ACTION_KEY: action})
        if expected_step is not None:
            await _wait_for(lambda: _step_matching(session, "form", expected_step))
            session.handle_submit({})
        await _wait_for(lambda: session.finished)
        await task

    mount.assert_awaited_once()
    assert mount.await_args is not None
    assert mount.await_args.kwargs["server_status_provider"]() == {"running": True}
    unmount.assert_called_once_with()
    assert finish_options == {
        CONF_DEFAULT_POLICY: "Safe queries",
        CONF_CONNECT_EXTERNAL_URL: "",
    }


async def test_setup_timeout_can_reopen_wizard(monkeypatch: pytest.MonkeyPatch) -> None:
    """Choosing reopen mounts a fresh wizard and finishes after the callback."""
    mass, routes = _mass_with_routes()
    finish_options: dict[str, Any] = {}

    async def finish(session: SetupSession, values: dict[str, Any]) -> dict[str, str]:
        del values
        finish_options.update(session.finish_options)
        return {"instance_id": "fastmcp_server"}

    session = _setup_session(mass, finish)
    unmount = mock.Mock()
    monkeypatch.setattr(setup_flow, "SETUP_WIZARD_TIMEOUT", 0.01)
    with (
        mock.patch.object(
            setup_flow,
            "mount_connect_wizard",
            mock.AsyncMock(return_value=unmount),
        ) as mount,
        mock.patch.object(
            setup_flow,
            "_dispatch_open_connect",
            mock.AsyncMock(
                side_effect=[
                    "http://localhost:8095/ma/mcp/v1/connect",
                    "http://localhost:8095/ma/mcp/v1/connect",
                ]
            ),
        ) as dispatch,
    ):
        task = asyncio.create_task(setup_flow.run_setup(session))
        await _wait_for(lambda: _step_matching(session, "form", "options"))
        session.handle_submit(
            {
                setup_flow.SETUP_CLIENT_KEY: "wizard",
                CONF_DEFAULT_POLICY: "Safe queries",
                CONF_CONNECT_EXTERNAL_URL: "",
            }
        )
        await _wait_for(lambda: _step_matching(session, "external", "connect"))
        await _wait_for(lambda: _step_matching(session, "form", "connect_timeout"))
        monkeypatch.setattr(setup_flow, "SETUP_WIZARD_TIMEOUT", 60.0)
        session.handle_submit({setup_flow.SETUP_ACTION_KEY: "reopen"})
        await _wait_for(lambda: _step_matching(session, "external", "connect"))
        assert dispatch.await_count == 2
        assert mount.await_count == 2
        unmount.assert_called_once_with()
        callback_path = f"/setup_flow/callback/{session.flow_id}"
        await routes[callback_path](make_mocked_request("GET", callback_path))
        await _wait_for(lambda: session.finished)
        await task

    assert unmount.call_count == 2
    assert finish_options == {
        CONF_DEFAULT_POLICY: "Safe queries",
        CONF_CONNECT_EXTERNAL_URL: "",
    }
