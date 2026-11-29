import contextlib
import subprocess
import sys
import threading
from collections.abc import Iterable
from pathlib import Path
from typing import Any, ClassVar

import pykka
import pytest
from pykka.typing import proxy_method

from mopidy import backend, exceptions
from mopidy.config import Config
from mopidy.models import Track
from mopidy.testing import DummyBackend, DummyServer
from mopidy.types import Uri, UriScheme
from tests.testing import TRACK_A, TRACK_B, play


def test_wait_for_core_puts_core_events_in_the_inbox_of_listeners(recorder):
    lookup_started = threading.Event()
    release_lookup = threading.Event()

    class BlockingLibraryProvider(backend.LibraryProvider):
        def lookup_many(self, uris: Iterable[Uri]) -> dict[Uri, list[Track]]:
            lookup_started.set()
            release_lookup.wait()
            return {uri: [] for uri in uris}

    class BlockingLookupBackend(DummyBackend):
        def __init__(self, config: Config) -> None:
            super().__init__(config)
            self.library = BlockingLibraryProvider(backend=self)

    with DummyServer(backend=BlockingLookupBackend) as server:
        server.core.tracklist.add(uris=["dummy:a"])
        lookup_started.wait()
        server.core.tracklist.set_consume(value=True)
        release_lookup.set()

        server.wait_for_core()

        assert recorder.get_event_names().get() == ["options_changed"]


def test_exit_stops_all_actors_after_an_exception():
    before = set(pykka.ActorRegistry.get_all())

    started = set()

    with contextlib.suppress(RuntimeError), DummyServer() as server:
        play(server, TRACK_A)
        started = set(pykka.ActorRegistry.get_all()) - before
        raise RuntimeError

    assert started
    assert set(pykka.ActorRegistry.get_all()) == before


def test_enter_failure_stops_the_started_actors():
    class FailingBackend(DummyBackend):
        def __init__(self, config: Config) -> None:
            super().__init__(config)
            raise RuntimeError

    before = set(pykka.ActorRegistry.get_all())

    with pytest.raises(RuntimeError), DummyServer(extra_backends=[FailingBackend]):
        pass

    assert set(pykka.ActorRegistry.get_all()) == before


def test_exit_deletes_the_data_dir():
    with DummyServer() as server:
        data_dir = Path(server.config["core"]["data_dir"])
        assert data_dir.is_dir()

    assert not data_dir.exists()


def test_config_is_merged_over_the_core_defaults():
    with DummyServer(
        config={"core": {"max_tracklist_length": 1}, "dummy": {"x": 1}}
    ) as server:
        server.backend.add_tracks(TRACK_A, TRACK_B).get()

        with pytest.raises(exceptions.TracklistFull):
            server.core.tracklist.add(uris=[TRACK_A.uri, TRACK_B.uri]).get()

        assert server.config["core"]["max_tracklist_length"] == 1
        assert server.config["core"]["restore_state"] is False
        assert server.config["dummy"] == {"x": 1}


def test_config_is_read_only(server):
    with pytest.raises(TypeError):
        server.config["core"]["restore_state"] = True  # pyright: ignore[reportIndexIssue]


class ConfigBackend(DummyBackend):
    uri_schemes: ClassVar[list[UriScheme]] = [UriScheme("config")]

    def __init__(self, config: Config) -> None:
        super().__init__(config)
        self.config = config

    def get_config(self) -> Config:
        return self.config


class ConfigBackendProxy(backend.BackendProxy):
    get_config = proxy_method(ConfigBackend.get_config)


def test_backends_get_the_merged_config():
    with DummyServer[ConfigBackendProxy](
        backend=ConfigBackend, config={"core": {"x": 1}}
    ) as server:
        assert server.backend.get_config().get() == server.config


def test_backends_lists_the_first_backend_first():
    with DummyServer(backend=ConfigBackend, extra_backends=[DummyBackend]) as server:
        schemes = [b.uri_schemes.get() for b in server.backends]

        assert schemes == [["config"], ["dummy"]]
        assert server.core.get_uri_schemes().get() == ["config", "dummy"]


def test_backend_that_takes_audio_gives_a_deprecation_warning():
    class OldBackend(DummyBackend):
        def __init__(self, config: Config, audio: Any) -> None:
            super().__init__(config)

    with (
        pytest.warns(DeprecationWarning, match="OldBackend"),
        DummyServer(backend=OldBackend),
    ):
        pass


def test_add_tracks_replaces_a_track_with_the_same_uri(server):
    new_track = Track(uri=TRACK_A.uri, name="new")

    server.backend.add_tracks(TRACK_A).get()
    server.backend.add_tracks(new_track).get()

    assert server.core.library.lookup(uris=[TRACK_A.uri]).get() == {
        TRACK_A.uri: [new_track]
    }


def test_mixer_volume_and_mute_start_as_unknown(server):
    assert server.core.mixer.get_volume().get() is None
    assert server.core.mixer.get_mute().get() is None


def test_mixer_changes_give_core_events(server, recorder):
    server.mixer.set_volume(30).get()
    server.mixer.set_mute(True).get()
    server.wait_for_core()

    assert server.core.mixer.get_volume().get() == 30
    assert server.core.mixer.get_mute().get() is True
    assert recorder.get_event_names().get() == ["volume_changed", "mute_changed"]


def test_core_has_no_mixer_if_mixer_is_false():
    with DummyServer(mixer=False) as server:
        assert server.core.mixer.set_volume(50).get() is False
        assert server.core.mixer.set_mute(True).get() is False
        assert server.core.mixer.get_volume().get() is None
        assert server.core.mixer.get_mute().get() is None


def test_mixer_attribute_raises_if_mixer_is_false():
    with (
        DummyServer(mixer=False) as server,
        pytest.raises(RuntimeError, match="no mixer"),
    ):
        server.mixer  # noqa: B018


def test_mopidy_testing_does_not_import_pytest():
    code = "import sys, mopidy.testing; assert 'pytest' not in sys.modules"

    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603
