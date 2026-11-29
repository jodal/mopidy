from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pykka

    from ._audio import DummyAudio


class DummyPlayback:
    """Hooks for the events that come from playback.

    Use the instance at [DummyServer.playback][mopidy.testing.DummyServer.playback].
    When a hook returns, each message that it causes to core is in the inbox
    of core, so a later call to core gets the result. To read the result from
    something that is not core, first call
    [DummyServer.wait_for_core][mopidy.testing.DummyServer.wait_for_core].
    """

    def __init__(self, audio: pykka.ActorProxy[DummyAudio]) -> None:
        self._audio = audio

    def fail_uri(self, uri: str) -> None:
        """Make each later play of a URI give a stream error.

        When core plays a track with this URI as the target, core continues
        as for a real stream error: it marks the track as unplayable, and
        tries the next track. When the current stream ends and the next track
        has this URI as the target, playback stops.

        The stream that plays when you call this method continues to play.

        Args:
            uri: The playback target URI. This is the URI that
                [PlaybackProvider.translate_uri][mopidy.backend.PlaybackProvider.translate_uri]
                gives for the track. By default, it is the track URI.
        """
        self._audio.fail_uri(uri).get()

    def end_stream(self) -> None:
        """Make the current stream reach its end.

        Core continues with the next track, as at the end of a real stream.
        """
        callback = self._audio.begin_end_of_stream().get()
        if callback is not None:
            # Core changes the track through the backend, which calls the
            # audio actor. This must run outside of the audio actor.
            callback()
        self._audio.finish_end_of_stream().get()

    def set_stream_metadata(self, *, title: str | None = None) -> None:
        """Make the current stream report this stream metadata.

        Args:
            title: The stream title. Core sends the
                [stream_title_changed][mopidy.core.CoreListener.stream_title_changed]
                event, as for a real stream. `None` clears the stream title.
        """
        self._audio.set_stream_title(title).get()
