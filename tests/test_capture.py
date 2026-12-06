import threading
import time
import unittest
from collections import deque

import numpy as np

from sound_scope.capture import Capture


class RollingBufferTests(unittest.TestCase):
    def make_capture(self):
        capture = Capture.__new__(Capture)  # Skips opening the Windows audio library.
        capture.lock = threading.Lock()
        capture.channels = 2
        capture.blocks = deque([np.ones((256, 2))])
        capture.last_audio = time.monotonic()
        return capture

    def test_buffer_survives_multiple_reads_and_expires(self):
        capture = self.make_capture()
        self.assertEqual(len(capture.read()), 256)
        self.assertEqual(len(capture.read()), 256)
        capture.last_audio -= 1
        self.assertEqual(len(capture.read()), 0)


if __name__ == "__main__":
    unittest.main()
