"""Test doubles shared across test modules."""
import numpy as np

from scopesonic.capture import Output
from scopesonic.capture.windows import WindowsBackend


class FakeCapture:
    """Stands in for Capture, producing a full-scale 440 Hz stereo tone."""

    rate = 48000
    channels = 2
    error = ""
    running = False
    # The real status texts, because their length sets the window's minimum width.
    listening_note = WindowsBackend.listening_note
    no_outputs_help = WindowsBackend.no_outputs_help

    def __init__(self):
        self.read_count = 0

    def outputs(self):
        return [Output(0, "Synthetic", self.rate, self.channels)]

    def default_output_id(self):
        return 0

    def start(self, output):
        self.running = True

    def stop(self):
        self.running = False

    def read(self):
        self.read_count += 1
        tone = np.sin(2 * np.pi * 440 * np.arange(12000) / self.rate)
        return np.column_stack((tone, -tone))

    def close(self):
        self.running = False
