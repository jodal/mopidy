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
