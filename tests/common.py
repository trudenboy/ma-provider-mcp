"""Minimal standalone copies of Music Assistant server test helpers."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from types import MethodType
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

from music_assistant_models.auth import User, UserRole
from music_assistant_models.config_entries import PlayerConfig
from music_assistant_models.enums import (
    ContentType,
    IdentifierType,
    PlayerFeature,
    PlayerType,
    ProtocolRole,
    ProviderFeature,
    ProviderType,
)
from music_assistant_models.player import DeviceInfo
from music_assistant_models.player import Player as PlayerState

from music_assistant.constants import CONF_ENTRY_ANNOUNCE_VOLUME_STRATEGY
from music_assistant.controllers.players.controller import PlayerController
from music_assistant.controllers.webserver.helpers.auth_middleware import (
    current_user,
    sendspin_player_id,
)
from music_assistant.models.player import Player
from music_assistant.models.player_protocol import (
    PlayableFormat,
    PlayerProtocol,
    playable_formats_for,
)
from music_assistant.models.player_provider import PlayerProvider

if TYPE_CHECKING:
    from music_assistant.mass import MusicAssistant


def mock_player_mass() -> MagicMock:
    """Return a mocked MusicAssistant for tests of players and protocols without a server."""
    mass = MagicMock()
    mass.closing = False
    mass.streams.audio_analysis.shown_stream_metadata = MagicMock(
        side_effect=lambda streamdetails: streamdetails.stream_metadata
    )
    config = mass.config
    config.get = MagicMock(side_effect=lambda _key, default=None: default)
    config.get_player_value = MagicMock(side_effect=lambda _player_id, _key, default=None: default)
    config.get_protocol_value = MagicMock(
        side_effect=lambda _protocol_id, _key, default=None: default
    )
    config.get_protocol_record = MagicMock(return_value=None)
    config.get_protocol_ids_of_player = MagicMock(return_value=[])
    config.get_primary_protocol_id = MagicMock(return_value=None)
    mass.player_queues.get = MagicMock(return_value=None)
    use_player_registry(mass)
    return mass


def use_player_registry(mass: MagicMock | MusicAssistant) -> MagicMock:
    """Give a mass a mocked players controller that looks players and protocols up for real."""
    players = MagicMock()
    players.mass = mass
    players._players = {}
    players._protocols = {}
    players._legacy_ids = {}
    for lookup in (
        "get_player",
        "resolve_player_id",
        "get_protocol",
        "get_player_by_protocol",
        "get_player_or_protocol_player",
        "get_output_protocol",
        "iter_players",
        "iter_protocols",
        "get_audio_source_owner",
        "get_audio_source_shown_owner",
        "get_audio_source_name",
        "may_use_audio_source",
    ):
        setattr(players, lookup, MethodType(getattr(PlayerController, lookup), players))
    players.get_audio_source_session = MagicMock(return_value=None)
    players.is_live_audio_source = MagicMock(return_value=False)
    players.get_player_control = MagicMock(return_value=None)
    players.player_controls = MagicMock(return_value=[])
    players.get_default_announcement_volume_strategy = MagicMock(
        return_value=CONF_ENTRY_ANNOUNCE_VOLUME_STRATEGY.default_value
    )
    players.scale_volume_from_device = MagicMock(side_effect=lambda _player_id, volume: volume)
    mass.players = players
    return players


@contextmanager
def as_user(
    player_filter: list[str],
    role: UserRole = UserRole.USER,
    client_player_id: str | None = None,
) -> Iterator[None]:
    """Run the block as a user limited to the given players."""
    token = current_user.set(
        User(user_id="user_1", username="limited", role=role, player_filter=player_filter)
    )
    client_token = sendspin_player_id.set(client_player_id)
    try:
        yield
    finally:
        sendspin_player_id.reset(client_token)
        current_user.reset(token)


class MockProvider:
    """Mock player provider for testing."""

    def __init__(
        self, domain: str, instance_id: str = "test_instance", mass: MagicMock | None = None
    ) -> None:
        """Initialize the mock provider."""
        self.domain = domain
        self.instance_id = instance_id
        self.name = f"Mock {domain.title()}"
        self.manifest = MagicMock()
        self.manifest.name = f"Mock {domain} Provider"
        self.mass = mass or MagicMock()
        self.dashboards = MagicMock()
        self.logger = logging.getLogger(f"test.{domain}")
        self.unloading = False
        self.translation_owner = f"provider.{domain}"
        self.type = ProviderType.PLAYER
        self.available = True
        self.supported_features: set[ProviderFeature] = set()

    protocols = PlayerProvider.protocols
    get_protocol = PlayerProvider.get_protocol


class MockProtocol(PlayerProtocol):
    """Mock protocol object of a player provider for testing."""

    declared_sample_rates: list[tuple[int, int]] | None = None

    def __init__(
        self,
        provider: MockProvider,
        protocol_id: str,
        name: str,
        role: ProtocolRole = ProtocolRole.NATIVE,
        identifiers: dict[IdentifierType, str] | None = None,
        player_type: PlayerType = PlayerType.PLAYER,
    ) -> None:
        """Initialize the mock protocol; use attach_mock() to get one attached to a player."""
        if isinstance(provider.mass.config, MagicMock):
            provider.mass.config.get_base_protocol_config.return_value = PlayerConfig(
                values={}, provider=provider.instance_id, player_id=protocol_id, default_name=name
            )
        super().__init__(provider, protocol_id)  # type: ignore[arg-type]
        self._attr_name = name
        self._attr_role = role
        self._attr_type = player_type
        self._attr_available = True
        self._attr_powered = True
        self._attr_supported_features = {PlayerFeature.VOLUME_SET}
        self._attr_device_info = DeviceInfo(
            model="Test Model",
            manufacturer="Test Manufacturer",
        )
        if identifiers:
            for conn_type, value in identifiers.items():
                self._attr_device_info.add_identifier(conn_type, value)

    @property
    def playable_formats(self) -> list[PlayableFormat]:
        """Return WAV, FLAC and MP3 in the declared sample rates, else the default formats."""
        if self.declared_sample_rates is None:
            return super().playable_formats
        return playable_formats_for(
            (ContentType.WAV, ContentType.FLAC, ContentType.MP3), self.declared_sample_rates
        )

    @property
    def declares_supported_sample_rates(self) -> bool:
        """Return whether the test declared the sample rates of the protocol."""
        return self.declared_sample_rates is not None

    async def set_members(
        self,
        player_ids_to_add: list[str] | None = None,
        player_ids_to_remove: list[str] | None = None,
    ) -> None:
        """Mock implementation of set_members."""
        current_members = set(self._attr_group_members)
        if player_ids_to_add:
            current_members.update(player_ids_to_add)
        if player_ids_to_remove:
            current_members.difference_update(player_ids_to_remove)
        if current_members:
            self._attr_group_members = [self.protocol_id] + [
                pid for pid in current_members if pid != self.protocol_id
            ]
        else:
            self._attr_group_members = []
        self._cache.clear()

    async def stop(self) -> None:
        """Stop playback - required abstract method."""


def attach_mock(
    provider: MockProvider,
    protocol_id: str,
    name: str | None = None,
    *,
    role: ProtocolRole = ProtocolRole.NATIVE,
    player: Player | None = None,
    player_id: str | None = None,
    identifiers: dict[IdentifierType, str] | None = None,
    player_type: PlayerType = PlayerType.PLAYER,
    protocol_class: type[MockProtocol] = MockProtocol,
) -> tuple[Player, MockProtocol]:
    """Return a player and a mock protocol attached to it, without what register() awaits."""
    controller = provider.mass.players
    protocol = protocol_class(
        provider, protocol_id, name or protocol_id, role, identifiers, player_type
    )
    if player is None:
        player_id = player_id or f"pl_{protocol_id}"
        player = Player(
            provider.mass,
            player_id,
            PlayerConfig(
                values={},
                provider=provider.instance_id,
                player_id=player_id,
                default_name=name or protocol_id,
                player_type=player_type,
            ),
        )
        controller._players[player_id] = player
        player.set_initialized()
    controller._protocols[protocol_id] = protocol
    player.add_protocol(protocol, role)
    protocol.set_player(player)
    return player, protocol


def make_player_state(player_id: str = "player_1", **values: Any) -> PlayerState:
    """Return the published state of an idle, available player."""
    defaults: dict[str, Any] = {
        "provider": "test_prov",
        "type": PlayerType.PLAYER,
        "name": player_id,
        "available": True,
        "device_info": DeviceInfo(),
    }
    return PlayerState(player_id=player_id, **(defaults | values))
