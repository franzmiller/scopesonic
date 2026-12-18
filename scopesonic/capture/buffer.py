"""A thread-safe rolling buffer holding the most recent audio."""
import threading
import time
from collections import deque

import numpy as np

BUFFER_SECONDS = 0.25
STALE_AFTER_SECONDS = 0.5


class RollingBuffer:
    """Filled from an audio thread with ``push``; read from the UI thread with ``read``."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.rate = 48000
        self.channels = 2
        self.blocks = deque()
        self.frames = 0
        self.last_audio = None

    def reset(self, rate, channels):
        """Empty the buffer and set the format of the audio about to arrive."""
        with self.lock:
            self.rate = rate
            self.channels = channels
            self.blocks.clear()
            self.frames = 0
            self.last_audio = None

    def push(self, block):
        """Add a block of shape (frames, channels), dropping blocks that are now too old."""
        limit = int(self.rate * BUFFER_SECONDS)
        with self.lock:
            self.blocks.append(block)
            self.last_audio = self.clock()
            self.frames += len(block)
            while len(self.blocks) > 1 and self.frames - len(self.blocks[0]) >= limit:
                self.frames -= len(self.blocks.popleft())

    def read(self):
        """Return the buffered audio, or nothing if audio has stopped arriving."""
        with self.lock:
            fresh = (self.last_audio is not None
                     and self.clock() - self.last_audio < STALE_AFTER_SECONDS)
            blocks = list(self.blocks) if fresh else []
            channels = self.channels
        return np.concatenate(blocks) if blocks else np.empty((0, channels))
