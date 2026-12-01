"""Run core with dummy playback in extension tests.

This module does not import pytest, and works with any test runner.
"""

from ._backend import DummyBackend, DummyBackendProxy
from ._mixer import DummyMixer
from ._playback import DummyPlayback
from ._server import DummyServer

__all__ = [
    "DummyBackend",
    "DummyBackendProxy",
    "DummyMixer",
    "DummyPlayback",
    "DummyServer",
]
