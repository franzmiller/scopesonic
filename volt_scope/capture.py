"""Windows output capture: a rolling buffer fed by a WASAPI loopback stream."""
import threading
import time
from collections import deque

import numpy as np

BUFFER_SECONDS = 0.25
STALE_AFTER_SECONDS = 0.5
FRAMES_PER_BUFFER = 256


class Capture:
    def __init__(self):
        # Imported here because the library only exists on Windows, and the rest of
        # the app (and its tests) must stay importable elsewhere.
        import pyaudiowpatch as pa
        self.pa = pa
        self.api = pa.PyAudio()
        self.stream = None
        self.lock = threading.Lock()
        self.blocks = deque()
        self.frames = 0
        self.rate = 48000
        self.channels = 2
        self.error = ""
        self.last_audio = 0

    def devices(self):
        return list(self.api.get_loopback_device_info_generator())

    def default_index(self):
        try:
            return int(self.api.get_default_wasapi_loopback()["index"])
        except OSError:
            return None

    def start(self, device):
        self.stop()
        self.rate = int(device["defaultSampleRate"])
        self.channels = int(device["maxInputChannels"])
        self.error = ""
        with self.lock:
            self.blocks.clear()
            self.frames = 0
            self.last_audio = 0
        self.stream = self.api.open(
            format=self.pa.paFloat32, channels=self.channels, rate=self.rate,
            input=True, input_device_index=int(device["index"]),
            frames_per_buffer=FRAMES_PER_BUFFER, stream_callback=self.callback,
        )

    def callback(self, data, frame_count, time_info, status):
        """Runs on PortAudio's thread."""
        try:
            block = np.frombuffer(data, dtype=np.float32).reshape(-1, self.channels).copy()
            limit = int(self.rate * BUFFER_SECONDS)
            with self.lock:
                self.blocks.append(block)
                self.last_audio = time.monotonic()
                self.frames += len(block)
                while len(self.blocks) > 1 and self.frames - len(self.blocks[0]) >= limit:
                    self.frames -= len(self.blocks.popleft())
            return None, self.pa.paContinue
        except Exception as exc:
            self.error = str(exc)
            return None, self.pa.paAbort

    def read(self):
        """Return the buffered audio, or nothing if capture has stopped delivering."""
        with self.lock:
            fresh = time.monotonic() - self.last_audio < STALE_AFTER_SECONDS
            blocks = list(self.blocks) if fresh else []
        return np.concatenate(blocks) if blocks else np.empty((0, self.channels))

    def stop(self):
        if self.stream is not None:
            try:
                self.stream.stop_stream()
            finally:
                self.stream.close()
                self.stream = None

    def close(self):
        if self.api is None:
            return
        try:
            self.stop()
        finally:
            self.api.terminate()
            self.api = None
