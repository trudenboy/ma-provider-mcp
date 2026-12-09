"""Standalone live-sources test fixture mirrored from Music Assistant server tests."""

from __future__ import annotations

from unittest.mock import MagicMock, Mock

from music_assistant_models.enums import PlayerType, ProviderFeature
from music_assistant_models.media_items import AudioSource, ProviderMapping
from music_assistant_models.player import PlayerSource

from music_assistant.controllers.music import MusicController
from music_assistant.controllers.players import PlayerController
from music_assistant.models.plugin import PluginProvider
from tests.common import MockProvider, attach_mock, mock_player_mass


def _source(
    provider: str, item_id: str, name: str, owner: str | None, can_initiate: bool = True
) -> AudioSource:
    """Return a live source as its provider delivers it."""
    return AudioSource(
        item_id=item_id,
        provider=provider,
        name=name,
        provider_mappings={
            ProviderMapping(item_id=item_id, provider_domain=provider, provider_instance=provider)
        },
        can_initiate=can_initiate,
        owner_player_id=owner,
    )


LINE_IN = _source("sendspin", "lr", "Line-in", "proto_living_room")
RECORD_PLAYER = _source("sendspin", "rp", "Record player", "proto_record_player")
SPOTIFY = _source("spotify_connect", "kitchen", "Spotify Connect", "kitchen")
AIRPLAY = _source("airplay_receiver", "kitchen", "AirPlay Receiver", "kitchen", can_initiate=False)
VBAN = _source("vban", "main", "VBAN Receiver", None)
TV = PlayerSource(id="hdmi", name="TV", is_input=True)


class _SourcePlugin(PluginProvider):
    """A provider of live sources, bound to players or listed as inputs of their devices."""

    def __init__(
        self,
        instance_id: str,
        sources: list[AudioSource],
        bound: dict[str, list[AudioSource]] | None = None,
        inputs: dict[str, list[AudioSource]] | None = None,
    ) -> None:
        self.manifest = Mock()
        self.manifest.domain = instance_id
        self.config = Mock(instance_id=instance_id)
        self.config.name = instance_id
        self._supported_features = {ProviderFeature.AUDIO_SOURCE}
        self._sources = sources
        self._bound = bound
        self._inputs = inputs or {}

    async def get_audio_sources(self) -> list[AudioSource]:
        """Return all sources of the provider."""
        return self._sources

    def get_player_audio_sources(self, player_id: str) -> list[AudioSource] | None:
        """Return the sources bound to the player, None for a provider that binds none."""
        return None if self._bound is None else self._bound.get(player_id, [])

    def get_player_input_sources(self, player_id: str) -> list[AudioSource]:
        """Return the sources that are inputs of the device of the player."""
        return self._inputs.get(player_id, [])


class _Home:
    """A players controller with Living Room, Kitchen and a record player."""

    def __init__(self) -> None:
        """Create the players and the providers of the sources."""
        self.mass = mock_player_mass()
        self.mass.config.get_raw_core_config_value = MagicMock(return_value="GLOBAL")
        self.players = PlayerController(self.mass)
        self.mass.players = self.players
        self.music = MusicController.__new__(MusicController)
        self.music.mass = self.mass
        self.mass.music = self.music
        providers = {
            "sendspin": _SourcePlugin(
                "sendspin",
                [LINE_IN, RECORD_PLAYER],
                inputs={"proto_living_room": [LINE_IN], "proto_record_player": [RECORD_PLAYER]},
            ),
            "spotify_connect": _SourcePlugin(
                "spotify_connect", [SPOTIFY], bound={"kitchen": [SPOTIFY]}
            ),
            "airplay_receiver": _SourcePlugin(
                "airplay_receiver", [AIRPLAY], bound={"kitchen": [AIRPLAY]}
            ),
            "vban": _SourcePlugin("vban", [VBAN]),
        }
        self.mass.get_provider = MagicMock(side_effect=providers.get)
        self.mass.get_providers_supporting_feature = MagicMock(
            side_effect=lambda feature, **_: (
                list(providers.values()) if feature == ProviderFeature.AUDIO_SOURCE else []
            )
        )
        provider = MockProvider("test", instance_id="test", mass=self.mass)
        _, self.living_room_protocol = attach_mock(
            provider, "proto_living_room", "Living Room", player_id="living_room"
        )
        self.living_room_protocol._attr_source_list = [
            TV,
            PlayerSource(id="optical", name="Optical", is_input=True, passive=True),
            PlayerSource(id="tunein", name="TuneIn"),
        ]
        _, kitchen_protocol = attach_mock(provider, "proto_kitchen", "Kitchen", player_id="kitchen")
        kitchen_protocol._attr_source_list = [
            PlayerSource(id="line_in", name="Line-in", is_input=True)
        ]
        attach_mock(
            provider,
            "proto_record_player",
            "Record player",
            player_id="record_player",
            player_type=PlayerType.SOURCE,
        )
        self.refresh()

    def refresh(self) -> None:
        """Derive the state of every player."""
        for player in list(self.players._players.values()):
            player.refresh_state(signal_event=False)
