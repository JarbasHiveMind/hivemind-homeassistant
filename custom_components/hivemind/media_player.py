
import logging
from datetime import datetime
from typing import Any

from hivemind_bus_client.client import HiveMessageBusClient
from hivemind_bus_client.message import HiveMessage, HiveMessageType
from homeassistant.components import media_source
from homeassistant.components.media_player import (
    MediaPlayerEnqueue,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
)
from homeassistant.components.media_player.browse_media import (
    async_process_play_media_url,  #, BrowseMedia, SearchMediaQuery, SearchMedia
)
from homeassistant.components.media_player.const import (
    MediaPlayerState,
    MediaType,
    RepeatMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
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

from .entity import HiveMindEntity

mapping = {
    MediaType.MUSIC.value: OCPMediaType.MUSIC,
    MediaType.TVSHOW.value: OCPMediaType.VIDEO_EPISODES,
    MediaType.EPISODE.value: OCPMediaType.VIDEO_EPISODES,
    MediaType.MOVIE.value: OCPMediaType.MOVIE,
    MediaType.CHANNEL.value: OCPMediaType.TV,
    MediaType.GAME.value: OCPMediaType.GAME,
    MediaType.VIDEO.value: OCPMediaType.VIDEO

}


_LOGGER = logging.getLogger(__name__)
SUPPORT_HIVEMIND = (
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
      #  | MediaPlayerEntityFeature.BROWSE_MEDIA
        | MediaPlayerEntityFeature.CLEAR_PLAYLIST
        | MediaPlayerEntityFeature.MEDIA_ENQUEUE
      #  | MediaPlayerEntityFeature.GROUPING
      #  | MediaPlayerEntityFeature.SELECT_SOUND_MODE
      #  | MediaPlayerEntityFeature.SELECT_SOURCE
      #  | MediaPlayerEntityFeature.TURN_ON
      #  | MediaPlayerEntityFeature.TURN_OFF
)


class HiveMindMediaPlayer(HiveMindEntity, MediaPlayerEntity):
    def __init__(self, bus: HiveMessageBusClient, site_id: str, name: str, **kwargs) -> None:
        """Initialize the service."""
        super().__init__(bus, site_id, name, **kwargs)

        self._state = MediaPlayerState.IDLE
        self._volume_level = 0.5
        self._is_muted = False
        self._is_shuffle = False
        self._repeat = RepeatMode.OFF

        self._track_len = 0
        self._playback_pos = 0
        self._position_updated_at = None
        self._track = None  # (title, uri) of the last track_info answer
        self._track_title = ""
        self._track_artist = ""
        self._track_album = ""
        self._image = ""
        self._uri = ""

        self._media_content_type = MediaType.MUSIC

    def _set_state(self, state: MediaPlayerState) -> None:
        # a card counts on from the time of the position, which must not
        # include the time when nothing played
        if (state == MediaPlayerState.PLAYING and self._state != state
                and self._position_updated_at):
            self._position_updated_at = dt_util.utcnow()
        self._state = state

    def handle_ocp_track_state(self, message: Message):
        _LOGGER.debug(f"track data: {message.data}")

    def handle_ocp_media_state(self, message: Message):
        _LOGGER.debug(f"media state: {message.data}")
        state = message.data.get("state")
        if state == MediaState.END_OF_MEDIA:
            self._state = MediaPlayerState.IDLE
            self.schedule_update_ha_state()

    def handle_ocp_player_state(self, message: Message):
        _LOGGER.debug(f"player state: {message.data}")
        state = message.data.get("state")
        if state == PlayerState.PAUSED:
            self._set_state(MediaPlayerState.PAUSED)
        elif state == PlayerState.PLAYING:
            self._set_state(MediaPlayerState.PLAYING)
        elif state == PlayerState.STOPPED:
            self._set_state(MediaPlayerState.IDLE)
        self.schedule_update_ha_state()

    def handle_volume_update(self, message: Message):
        _LOGGER.debug(f"volume state: {message.data}")
        self._volume_level = message.data.get("percent", self._volume_level)
        self._is_muted = message.data.get("muted", self._is_muted)
        self.schedule_update_ha_state()

    def handle_track_info(self, message: Message):
        _LOGGER.debug(f"track info: {message.data}")
        self._track_title = message.data.get("title") or message.data.get("track")
        self._track_artist = message.data.get("artist")
        self._track_album = message.data.get("album")
        self._image = message.data.get("image")
        self._uri = message.data.get("uri")
        track = (self._track_title, self._uri)
        if self._track and self._track != track:
            # unknown until the next position answer
            self._playback_pos = None
            self._position_updated_at = None
        self._track = track
        self.schedule_update_ha_state()

    def handle_track_len(self, message: Message):
        _LOGGER.debug(f"track info: {message.data}")
        # OCP/ovos-media report track length in milliseconds; HA's
        # media_duration contract is seconds, so convert at this boundary.
        if "length" in message.data:
            self._track_len = message.data["length"] / 1000
        self.schedule_update_ha_state()

    def handle_track_pos(self, message: Message):
        _LOGGER.debug(f"track info: {message.data}")
        # OCP/ovos-media report track position in milliseconds; HA's
        # media_position contract is seconds, so convert at this boundary.
        if "position" in message.data:
            position = message.data["position"] / 1000
            # a new time for an unchanged position of a player that does not
            # play would change the state on every poll
            if (position != self._playback_pos
                    or self._position_updated_at is None
                    or self._state == MediaPlayerState.PLAYING):
                self._position_updated_at = dt_util.utcnow()
            self._playback_pos = position
        if "length" in message.data:
            self._track_len = message.data["length"] / 1000
        self.schedule_update_ha_state()

    def handle_status(self, message: Message):
        _LOGGER.debug(f"OCP status: {message.data}")
        # bridges both stacks until flag day: legacy OCP answers
        # 'ovos.common_play.player.status' with {state, repeat}, ovos-media
        # answers 'ovos.common_play.status' with {player_state, loop_state} -
        # both encode the same LoopState/PlayerState values, so a fallback
        # read is enough, no separate decoding path needed.
        player = message.data.get("player_state", message.data.get("state"))
        media = message.data.get("media_state")
        repeat = message.data.get("loop_state", message.data.get("repeat"))
        self._is_shuffle = message.data.get("shuffle", self._is_shuffle)

        if repeat == LoopState.REPEAT:
            self._repeat = RepeatMode.ALL
        elif repeat == LoopState.REPEAT_TRACK:
            self._repeat = RepeatMode.ONE
        else:
            self._repeat = RepeatMode.OFF

        if player == PlayerState.PAUSED:
            self._set_state(MediaPlayerState.PAUSED)
        elif player == PlayerState.PLAYING:
            self._set_state(MediaPlayerState.PLAYING)
        elif player == PlayerState.STOPPED:
            self._set_state(MediaPlayerState.IDLE)

        if media == MediaState.END_OF_MEDIA:
            self._state = MediaPlayerState.IDLE
            self._playback_pos = self._track_len

        self.schedule_update_ha_state()

    def _subscribe(self):
        self._register("ovos.common_play.track_info.response", self.handle_track_info)
        self._register("ovos.common_play.get_track_length.response", self.handle_track_len)
        self._register("ovos.common_play.get_track_position.response", self.handle_track_pos)
        self._register("mycroft.volume.get.response", self.handle_volume_update)
        self._register("ovos.common_play.playback_time", self.handle_track_pos)
        self._register("ovos.common_play.track.state", self.handle_ocp_track_state)
        self._register("ovos.common_play.player.state", self.handle_ocp_player_state)
        self._register("ovos.common_play.media.state", self.handle_ocp_media_state)
        self._register("ovos.common_play.status.response", self.handle_status)
        self._register("ovos.common_play.player.status.response", self.handle_status)

    async def async_update(self):
        if not self.available:
            # the position is as old as the gap: do not count on from it
            self._position_updated_at = None
        else:
            self.send_to_ovos(Message("mycroft.volume.get"))
            self.send_to_ovos(Message("ovos.common_play.track_info"))
            self.send_to_ovos(Message("ovos.common_play.get_track_length"))
            self.send_to_ovos(Message("ovos.common_play.get_track_position"))
            # queried on both topics: the legacy OCP audio service only
            # answers 'ovos.common_play.player.status', ovos-media only
            # answers 'ovos.common_play.status' - no stack serves both, so
            # this is safe until legacy OCP is retired.
            self.send_to_ovos(Message("ovos.common_play.status"))
            self.send_to_ovos(Message("ovos.common_play.player.status"))

    @property
    def name(self):
        """Name of the entity."""
        return f"OCP Player ({self._name})"

    @property
    def unique_id(self) -> str | None:
        """Return a unique ID for this entity."""
        return self._uid("ocp")

    def send_to_ovos(self, message: Message):
        payload = HiveMessage(HiveMessageType.BUS, message)
        try:
            _LOGGER.debug("HiveMind Message: %s", payload)
            self.bus.emit(payload)
        except Exception as err:
            raise HomeAssistantError(f"Message not sent to HiveMind: {err}") from err

    ######

    @property
    def app_name(self) -> str:
        """Name of the current running app."""
        return "OCP"

    @property
    def state(self) -> MediaPlayerState:
        if not self.bus.handshake_event.is_set():
            return MediaPlayerState.OFF
        return self._state

    @property
    def volume_level(self) -> float:
        """via ovos-PHAL-plugin-alsa"""
        return self._volume_level

    @property
    def is_volume_muted(self) -> bool:
        """via ovos-PHAL-plugin-alsa"""
        return self._is_muted

    @property
    def shuffle(self) -> bool:
        """True if shuffle is enabled."""
        return self._is_shuffle

    @property
    def repeat(self) -> RepeatMode:
        """Current repeat mode."""
        return self._repeat

    @property
    def media_album_name(self) -> str:
        """Album name of current playing media, music track only."""
        return self._track_album

    @property
    def media_artist(self) -> str:
        """Artist of current playing media, music track only."""
        return self._track_artist

    @property
    def media_channel(self) -> str:
        """Channel currently playing."""
        return self._track_title

    @property
    def media_content_id(self) -> str:
        """Content ID of current playing media.."""
        return self._uri

    @property
    def media_content_type(self) -> MediaType:
        """Content type of current playing media."""
        return self._media_content_type

    @property
    def media_duration(self) ->int:
        """Duration of current playing media in seconds."""
        return self._track_len

    @property
    def media_episode(self) -> str:
        """Episode of current playing media, TV show only."""
        return self._track_title

    @property
    def media_image_remotely_accessible(self) -> bool:
        """True if property media_image_url is accessible outside of the home network."""
        return False

    @property
    def media_image_url(self) -> str:
        """	Image URL of current playing media."""
        return self._image

    @property
    def media_playlist(self) -> str:
        """	Title of Playlist currently playing."""
        return "OCP Now Playing"

    @property
    def media_position(self) -> int:
        """Position of current playing media in seconds."""
        return self._playback_pos

    @property
    def media_position_updated_at(self) -> datetime | None:
        """When the position was read; a card counts on from there."""
        return self._position_updated_at

    @property
    def media_season(self) -> str:
        """Season of current playing media, TV show only."""
        return ""

    @property
    def media_series_title(self) -> str:
        """Title of series of current playing media, TV show only."""
        return self._track_title

    @property
    def media_title(self) -> str:
        """Title of current playing media."""
        return self._track_title

    @property
    def media_track(self) -> int:
        """Track number of current playing media, music track only."""
        return 0

    @property
    def supported_features(self):
        return SUPPORT_HIVEMIND

    async def async_play_media(
            self,
            media_type: str,
            media_id: str,
            enqueue: MediaPlayerEnqueue | None = None,
            announce: bool | None = None, **kwargs: Any
    ) -> None:
        """Play a piece of media."""
        if media_source.is_media_source_id(media_id):
            media_type = MediaType.MUSIC
            play_item = await media_source.async_resolve_media(self.hass, media_id, self.entity_id)
            # play_item returns a relative URL if it has to be resolved on the Home Assistant host
            # This call will turn it into a full URL
            media_id = async_process_play_media_url(self.hass, play_item.url)

        # Replace this with calling your media player play media function.
        #await self._media_player.play_url(media_id)
        _LOGGER.debug(f"media_type: {media_type}")
        _LOGGER.debug(f"media_id: {media_id}")
        _LOGGER.debug(f"enqueue: {enqueue}")
        _LOGGER.debug(f"announce: {announce}")

        if enqueue == MediaPlayerEnqueue.ADD:
            m = "ovos.common_play.playlist.queue"
        else: # REPLACE / PLAY / NEXT
            m = "ovos.common_play.play"

        self._uri = media_id
        entry = MediaEntry(
            uri=media_id,
            title="",
            artist="",
            length=0,
            match_confidence=100,
            skill_id="homeassistant.hivemind",
            skill_icon="https://raw.githubusercontent.com/home-assistant/brands/refs/heads/master/core_integrations/music_assistant/icon.png",
            image="",
            status=TrackState.QUEUED_AUDIO,
            media_type=mapping.get(media_type, OCPMediaType.MUSIC),
            playback=PlaybackType.AUDIO,
        )
        message = Message(m, {"media": entry.as_dict})
        self.send_to_ovos(message)


    async def async_media_play(self):
        """Send play command."""
        self._set_state(MediaPlayerState.PLAYING)
        message = Message('ovos.common_play.resume')
        _LOGGER.debug("play")
        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_media_pause(self):
        self._state = MediaPlayerState.PAUSED
        _LOGGER.debug("pause")
        message = Message('ovos.common_play.pause')

        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_media_stop(self):
        self._state = MediaPlayerState.IDLE
        _LOGGER.debug("stop")
        message = Message('ovos.common_play.stop')

        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_set_volume_level(self, volume):
        """via ovos-PHAL-plugin-alsa"""
        self._volume_level = volume
        _LOGGER.debug(f"volume: {volume}")
        message = Message("mycroft.volume.set",
                          {"percent": volume})

        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_volume_up(self):
        """via ovos-PHAL-plugin-alsa"""
        self._volume_level += 0.1
        self._volume_level = min(self._volume_level, 1.0)
        _LOGGER.debug(f"volume: {self._volume_level}")
        message = Message("mycroft.volume.increase")

        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_volume_down(self):
        """via ovos-PHAL-plugin-alsa"""
        self._volume_level -= 0.1
        self._volume_level = max(self._volume_level, 0)
        _LOGGER.debug(f"volume: {self._volume_level}")
        message = Message("mycroft.volume.decrease")

        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_mute_volume(self, mute):
        """via ovos-PHAL-plugin-alsa"""
        self._is_muted = mute
        _LOGGER.debug(f"set mute: {mute}")
        if mute:
            message = Message("mycroft.volume.mute")
        else:
            message = Message("mycroft.volume.unmute")

        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_media_previous_track(self) -> None:
        """Send previous track command."""
        message = Message('ovos.common_play.previous')
        _LOGGER.debug("previous track")
        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_media_next_track(self) -> None:
        """Send next track command."""
        _LOGGER.debug("next track")

        message = Message('ovos.common_play.next')
        self.send_to_ovos(message)
        self.async_write_ha_state()

    async def async_media_seek(self, position: float) -> None:
        """Send seek command."""
        # HA passes 'position' in seconds; OCP/ovos-media's
        # set_track_position takes milliseconds.
        message = Message('ovos.common_play.set_track_position',
                          {"position": int(position * 1000)})
        self.send_to_ovos(message)
        _LOGGER.debug(f"seek: {position}")
        self._playback_pos = position
        self._position_updated_at = dt_util.utcnow()
        self.async_write_ha_state()

    async def async_clear_playlist(self) -> None:
        """Clear players playlist."""
        message = Message('ovos.common_play.playlist.clear')
        self.send_to_ovos(message)
        _LOGGER.debug("clear playlist")
        self.async_write_ha_state()

    async def async_set_shuffle(self, shuffle: bool) -> None:
        """Enable/disable shuffle mode."""
        if shuffle:
            message = Message('ovos.common_play.shuffle.set')
        else:
            message = Message('ovos.common_play.shuffle.unset')

        _LOGGER.debug(f"set shuffle: {shuffle}")
        self.send_to_ovos(message)
        self._is_shuffle = shuffle
        self.async_write_ha_state()

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        """Set repeat mode."""
        if repeat == RepeatMode.OFF: # no repeat
            message = Message('ovos.common_play.repeat.unset')
        else:
            # ovos-media exposes no repeat-track verb - 'repeat.set' only
            # reaches LoopState.REPEAT (playlist loop), never REPEAT_TRACK
            # (see handle_set_repeat in ovos_media/player/__init__.py) -
            # so RepeatMode.ONE falls back to playlist-loop until ovos-media
            # grows a repeat-track bus verb.
            message = Message('ovos.common_play.repeat.set')

        _LOGGER.debug(f"set repeat: {repeat}")
        self._repeat = repeat
        self.send_to_ovos(message)
        self.async_write_ha_state()

async def async_setup_entry(
        hass: HomeAssistant,
        entry: ConfigEntry,
        async_add_entities
):
    """Set up notify service from a config entry."""
    # Get config values
    name = entry.data.get("name", "unnamed device")
    site_id = entry.data.get("site_id", "unknown")

    # Create the connection button entity
    connection_button = HiveMindMediaPlayer(
        bus=entry.hm_bus,
        name=name,
        site_id=site_id,
    )

    # Add it to Home Assistant
    async_add_entities([connection_button])
