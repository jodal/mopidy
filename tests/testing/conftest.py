import pytest

from mopidy.testing import DummyServer
from tests.testing import EventRecorder


@pytest.fixture
def server():
    with DummyServer() as server:
        yield server


@pytest.fixture
def recorder():
    ref = EventRecorder.start()
    yield ref.proxy()
    ref.stop()
