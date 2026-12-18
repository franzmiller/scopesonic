"""Captures what an output is playing into a rolling buffer, on any platform."""
from .backend import default_backend
from .buffer import RollingBuffer


class Capture:
    """The window's one view of audio capture: outputs, start/stop, and recent audio."""

    def __init__(self, backend=None):
        self.backend = backend or default_backend()
        self.buffer = RollingBuffer()
        self.stream = None
        self.rate = 48000
        self.channels = 2
        self.error = ""

    @property
    def running(self):
        return self.stream is not None

    @property
    def listening_note(self):
        return self.backend.listening_note

    @property
    def no_outputs_help(self):
        return self.backend.no_outputs_help

    def outputs(self):
        return self.backend.outputs()

    def default_output_id(self):
        return self.backend.default_output_id()

    def start(self, output):
        self.stop()
        self.rate = output.rate
        self.channels = output.channels
        self.error = ""
        self.buffer.reset(output.rate, output.channels)
        self.stream = self.backend.open(output, self.buffer.push, self.fail)

    def fail(self, message):
        """Called from the audio thread when the stream dies."""
        self.error = message

    def read(self):
        """Return the buffered audio, or nothing if capture has stopped delivering."""
        return self.buffer.read()

    def stop(self):
        stream, self.stream = self.stream, None
        if stream is not None:
            stream.close()

    def close(self):
        try:
            self.stop()
        finally:
            self.backend.close()
