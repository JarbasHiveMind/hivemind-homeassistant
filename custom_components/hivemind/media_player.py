"""Media player: the OCP player of the device."""

from dataclasses import dataclass
from functools import partial
from typing import Any

from homeassistant.components import media_source
from homeassistant.components.media_player import (
    MediaPlayerEnqueue,
    MediaPlayerEntity,
    MediaPlayerEntityDescription,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    RepeatMode,
)
from homeassistant.components.media_player.browse_media import (
    async_process_play_media_url,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util
from ovos_bus_client.message import Message
from ovos_utils.ocp import (
    LoopState,
    MediaEntry,
    MediaState,
    PlaybackType,
    PlayerState,
    TrackState,
)
from ovos_utils.ocp import MediaType as OCPMediaType

from . import HiveMindConfigEntry
from .entity import AUDIO, BusFields, HiveMindEntity, add_described

STATES = {
    PlayerState.STOPPED: MediaPlayerState.IDLE,
    PlayerState.PLAYING: MediaPlayerState.PLAYING,
    PlayerState.PAUSED: MediaPlayerState.PAUSED,
}

REPEAT_MODES = {
    LoopState.REPEAT: RepeatMode.ALL,
    LoopState.REPEAT_TRACK: RepeatMode.ONE,
}

MEDIA_TYPES = {
    MediaType.MUSIC: OCPMediaType.MUSIC,
    MediaType.TVSHOW: OCPMediaType.VIDEO_EPISODES,
    MediaType.EPISODE: OCPMediaType.VIDEO_EPISODES,
    MediaType.MOVIE: OCPMediaType.MOVIE,
    MediaType.CHANNEL: OCPMediaType.TV,
    MediaType.GAME: OCPMediaType.GAME,
    MediaType.VIDEO: OCPMediaType.VIDEO,
}

POLLS = (
    "mycroft.volume.get",
    "ovos.common_play.track_info",
    "ovos.common_play.get_track_length",
    "ovos.common_play.get_track_position",
    # ovos-media answers the first, the older OCP audio plugin only the second
    "ovos.common_play.status",
    "ovos.common_play.player.status",
)


@dataclass(frozen=True, kw_only=True)
class HiveMindMediaPlayerDescription(BusFields, MediaPlayerEntityDescription):
    """A player of the device."""


PLAYERS = (
    HiveMindMediaPlayerDescription(key="ocp", name="OCP Player", device_types=AUDIO),
)


class HiveMindMediaPlayer(HiveMindEntity, MediaPlayerEntity):
    """The OCP player. OVOS counts track times in milliseconds, Home Assistant in seconds."""

    _attr_supported_features = (
        MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.REPEAT_SET
        | MediaPlayerEntityFeature.SHUFFLE_SET
        | MediaPlayerEntityFeature.SEEK
        | MediaPlayerEntityFeature.CLEAR_PLAYLIST
        | MediaPlayerEntityFeature.MEDIA_ENQUEUE
    )
    _attr_app_name = "OCP"
    _attr_media_content_type = MediaType.MUSIC
    _attr_media_playlist = "OCP Now Playing"
    _attr_state = MediaPlayerState.IDLE
    _attr_volume_level = 0.5
    _attr_is_volume_muted = False
    _attr_shuffle = False
    _attr_repeat = RepeatMode.OFF
    _attr_media_duration = 0
    _attr_media_position = 0

    _track = None  # (title, uri) of the last track_info answer

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        for message_type, handler in {
            "mycroft.volume.get.response": self._on_volume,
            "ovos.common_play.track_info.response": self._on_track,
            "ovos.common_play.get_track_length.response": self._on_times,
            "ovos.common_play.get_track_position.response": self._on_times,
            "ovos.common_play.playback_time": self._on_times,
            "ovos.common_play.player.state": self._on_player_state,
            "ovos.common_play.media.state": self._on_media_state,
            "ovos.common_play.status.response": self._on_status,
            "ovos.common_play.player.status.response": self._on_status,
        }.items():
            self._listen(message_type, partial(self._handle, handler))

    def _handle(self, handler, message: Message) -> None:
        handler(message.data)
        self.schedule_update_ha_state()

    async def async_update(self) -> None:
        if not self.available:
            # the position is as old as the gap: do not count on from it
            self._attr_media_position_updated_at = None
            return
        for message_type in POLLS:
            self._send(message_type)

    # -- messages of the device, on the thread of the client

    def _on_volume(self, data: dict) -> None:
        self._attr_volume_level = data.get("percent", self._attr_volume_level)
        self._attr_is_volume_muted = data.get("muted", self._attr_is_volume_muted)

    def _on_track(self, data: dict) -> None:
        title = data.get("title") or data.get("track")
        self._attr_media_title = title
        self._attr_media_artist = data.get("artist")
        self._attr_media_album_name = data.get("album")
        self._attr_media_image_url = data.get("image")
        self._attr_media_content_id = data.get("uri")
        track = (title, data.get("uri"))
        if self._track and self._track != track:
            # unknown until the next position answer
            self._attr_media_position = None
            self._attr_media_position_updated_at = None
        self._track = track

    def _on_times(self, data: dict) -> None:
        if "length" in data:
            self._attr_media_duration = data["length"] / 1000
        if "position" in data:
            position = data["position"] / 1000
            # a new time for an unchanged position of a player that does not
            # play would change the state on every poll
            if (
                position != self._attr_media_position
                or self._attr_media_position_updated_at is None
                or self._attr_state == MediaPlayerState.PLAYING
            ):
                self._attr_media_position_updated_at = dt_util.utcnow()
            self._attr_media_position = position

    def _on_player_state(self, data: dict) -> None:
        self._set_state(STATES.get(data.get("state"), self._attr_state))

    def _on_media_state(self, data: dict) -> None:
        if data.get("state") == MediaState.END_OF_MEDIA:
            self._attr_state = MediaPlayerState.IDLE

    def _on_status(self, data: dict) -> None:
        # ovos-media names the fields player_state and loop_state, the older
        # OCP audio plugin state and repeat, with the same values
        player = data.get("player_state", data.get("state"))
        repeat = data.get("loop_state", data.get("repeat"))
        self._attr_shuffle = data.get("shuffle", self._attr_shuffle)
        self._attr_repeat = REPEAT_MODES.get(repeat, RepeatMode.OFF)
        self._set_state(STATES.get(player, self._attr_state))
        if data.get("media_state") == MediaState.END_OF_MEDIA:
            self._attr_state = MediaPlayerState.IDLE
            self._attr_media_position = self._attr_media_duration

    def _set_state(self, state: MediaPlayerState) -> None:
        # a card counts on from the time of the position, which must not
        # include the time when nothing played
        if (
            state == MediaPlayerState.PLAYING != self._attr_state
            and self._attr_media_position_updated_at
        ):
            self._attr_media_position_updated_at = dt_util.utcnow()
        self._attr_state = state

    # -- commands. The new state shows at once, and the next poll corrects it.

    async def async_play_media(
        self,
        media_type: str,
        media_id: str,
        enqueue: MediaPlayerEnqueue | None = None,
        **kwargs: Any,
    ) -> None:
        if media_source.is_media_source_id(media_id):
            media_type = MediaType.MUSIC
            media = await media_source.async_resolve_media(
                self.hass, media_id, self.entity_id
            )
            media_id = async_process_play_media_url(self.hass, media.url)
        entry = MediaEntry(
            uri=media_id,
            match_confidence=100,
            skill_id="homeassistant.hivemind",
            skill_icon="https://raw.githubusercontent.com/home-assistant/brands/refs/heads/master/core_integrations/music_assistant/icon.png",
            status=TrackState.QUEUED_AUDIO,
            media_type=MEDIA_TYPES.get(media_type, OCPMediaType.MUSIC),
            playback=PlaybackType.AUDIO,
        )
        add = enqueue == MediaPlayerEnqueue.ADD
        self._send(
            "ovos.common_play.playlist.queue" if add else "ovos.common_play.play",
            {"media": entry.as_dict},
        )
        self._attr_media_content_id = media_id

    async def async_media_play(self) -> None:
        self._send("ovos.common_play.resume")
        self._set_state(MediaPlayerState.PLAYING)

    async def async_media_pause(self) -> None:
        self._send("ovos.common_play.pause")
        self._set_state(MediaPlayerState.PAUSED)

    async def async_media_stop(self) -> None:
        self._send("ovos.common_play.stop")
        self._set_state(MediaPlayerState.IDLE)

    async def async_media_previous_track(self) -> None:
        self._send("ovos.common_play.previous")

    async def async_media_next_track(self) -> None:
        self._send("ovos.common_play.next")

    async def async_media_seek(self, position: float) -> None:
        self._send(
            "ovos.common_play.set_track_position", {"position": int(position * 1000)}
        )
        self._attr_media_position = position
        self._attr_media_position_updated_at = dt_util.utcnow()

    async def async_clear_playlist(self) -> None:
        self._send("ovos.common_play.playlist.clear")

    async def async_set_volume_level(self, volume: float) -> None:
        self._send("mycroft.volume.set", {"percent": volume})
        self._attr_volume_level = volume

    async def async_volume_up(self) -> None:
        self._send("mycroft.volume.increase")
        self._attr_volume_level = min(self._attr_volume_level + 0.1, 1.0)

    async def async_volume_down(self) -> None:
        self._send("mycroft.volume.decrease")
        self._attr_volume_level = max(self._attr_volume_level - 0.1, 0.0)

    async def async_mute_volume(self, mute: bool) -> None:
        self._send("mycroft.volume.mute" if mute else "mycroft.volume.unmute")
        self._attr_is_volume_muted = mute

    async def async_set_shuffle(self, shuffle: bool) -> None:
        self._send(f"ovos.common_play.shuffle.{'set' if shuffle else 'unset'}")
        self._attr_shuffle = shuffle

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        # OVOS has no message to repeat one track: `set` repeats the playlist
        off = repeat == RepeatMode.OFF
        self._send(f"ovos.common_play.repeat.{'unset' if off else 'set'}")
        self._attr_repeat = repeat


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HiveMindConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    add_described(HiveMindMediaPlayer, PLAYERS, entry, async_add_entities)
