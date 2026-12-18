"""What every platform's audio capture must provide, and how the right one is chosen."""
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Output:
    """A playback output whose sound can be captured."""
    id: int | str
    name: str
    rate: int
    channels: int


class BackendUnavailable(RuntimeError):
    """This platform has no way to capture audio yet."""


class Backend(ABC):
    """Lists outputs and streams their audio. One subclass per platform.

    Backends know nothing about buffering: they hand each block to ``on_block`` from
    whatever thread delivers audio, as a float32 array of shape (frames, channels).
    """

    # Platform-specific hints that the window shows in its status line.
    listening_note = "Listening"
    no_outputs_help = "No outputs found."

    @abstractmethod
    def outputs(self):
        """Return the outputs that can be captured, as a list of ``Output``."""

    @abstractmethod
    def default_output_id(self):
        """Return the ``id`` of the system's default output, or None."""

    @abstractmethod
    def open(self, output, on_block, on_error):
        """Start streaming ``output``; return an object whose ``close()`` stops it.

        ``on_error(message)`` reports a failure that ended the stream.
        """

    def close(self):  # noqa: B027  (optional hook, so not abstract)
        """Release the audio library. Safe to call more than once."""


def default_backend():
    """Return the backend for this platform."""
    if sys.platform == "win32":
        from .windows import WindowsBackend
        return WindowsBackend()
    if sys.platform.startswith("linux"):
        from .linux import LinuxBackend
        return LinuxBackend()
    raise BackendUnavailable(f"No audio capture exists for {sys.platform} yet.")
