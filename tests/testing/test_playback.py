from mopidy.types import PlaybackState
from tests.testing import TRACK_A, TRACK_B, play


def test_end_stream_plays_the_next_track(server):
    play(server, TRACK_A, TRACK_B)
    assert server.core.playback.get_current_track().get() == TRACK_A

    server.playback.end_stream()

    assert server.core.playback.get_current_track().get() == TRACK_B
    assert server.core.playback.get_state().get() == PlaybackState.PLAYING


def test_end_stream_of_the_last_track_stops_playback(server, recorder):
    play(server, TRACK_A)

    server.playback.end_stream()
    server.wait_for_core()

    assert server.core.playback.get_current_track().get() is None
    assert server.core.playback.get_state().get() == PlaybackState.STOPPED
    assert "track_playback_ended" in recorder.get_event_names().get()


def test_fail_uri_makes_core_skip_to_the_next_track(server, recorder):
    server.playback.fail_uri(TRACK_A.uri)

    play(server, TRACK_A, TRACK_B)

    assert server.core.playback.get_current_track().get() == TRACK_B
    assert server.core.playback.get_state().get() == PlaybackState.PLAYING
    assert recorder.get_event_names().get() == [
        "tracklist_changed",
        "playback_state_changed",
        "track_playback_started",
    ]


def test_fail_uri_lets_the_stream_that_plays_pause_and_resume(server):
    play(server, TRACK_A, TRACK_B)
    server.playback.fail_uri(TRACK_A.uri)

    server.core.playback.pause().get()

    assert server.core.playback.get_state().get() == PlaybackState.PAUSED

    server.core.playback.resume().get()

    assert server.core.playback.get_current_track().get() == TRACK_A
    assert server.core.playback.get_state().get() == PlaybackState.PLAYING


def test_fail_uri_makes_a_later_play_of_the_stream_that_plays_fail(server):
    play(server, TRACK_A, TRACK_B)
    server.playback.fail_uri(TRACK_A.uri)

    tl_track_a = server.core.tracklist.get_tl_tracks().get()[0]
    server.core.playback.play(tlid=tl_track_a.tlid).get()

    assert server.core.playback.get_current_track().get() == TRACK_B


def test_end_stream_into_a_failed_uri_stops_playback(server, recorder):
    play(server, TRACK_A, TRACK_B)
    server.playback.fail_uri(TRACK_B.uri)

    server.playback.end_stream()
    server.wait_for_core()

    assert server.core.playback.get_current_track().get() is None
    assert server.core.playback.get_state().get() == PlaybackState.STOPPED
    assert recorder.get_event_names().get()[-2:] == [
        "playback_state_changed",
        "track_playback_ended",
    ]
