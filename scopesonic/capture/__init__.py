"""Audio capture: a rolling buffer fed by a per-platform backend."""
from .backend import Backend, BackendUnavailable, Output, default_backend
from .buffer import RollingBuffer
from .core import Capture

__all__ = ["Backend", "BackendUnavailable", "Capture", "Output", "RollingBuffer",
           "default_backend"]
