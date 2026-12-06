"""Test doubles shared across test modules."""
import numpy as np


class FakeCapture:
    """Stands in for Capture, producing a full-scale 440 Hz stereo tone."""

    rate = 48000
    channels = 2
    error = ""
    stream = None

    def __init__(self):
        self.read_count = 0

    def devices(self):
        return [{"name": "Synthetic", "index": 0}]

    def default_index(self):
        return 0

    def start(self, device):
        self.stream = True

    def stop(self):
        self.stream = None

    def read(self):
        self.read_count += 1
        tone = np.sin(2 * np.pi * 440 * np.arange(12000) / self.rate)
        return np.column_stack((tone, -tone))

    def close(self):
        self.stream = None
