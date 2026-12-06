import unittest

import numpy as np

from sound_scope.signal_processing import snapshot


class SnapshotTests(unittest.TestCase):
    def test_two_cycles_and_trigger(self):
        rate = 48000
        tone = np.sin(2 * np.pi * 1000 * np.arange(12000) / rate + 0.7)
        audio = np.column_stack((tone, -tone))
        x, y = snapshot(audio, rate, 2, "Stereo")
        self.assertEqual(y.shape, (96, 2))
        self.assertAlmostEqual(x[-1], 95 / 48)
        self.assertGreater(y[0, 0], 0)
        self.assertLess(y[0, 0], 0.14)
        np.testing.assert_allclose(y[:, 0], -y[:, 1])
        np.testing.assert_allclose(y[:48], y[48:], atol=1e-12)

    def test_untriggered_uses_latest_samples(self):
        audio = np.arange(2000).reshape(1000, 2)
        _, y = snapshot(audio, 48000, 5, "Right", False)
        np.testing.assert_array_equal(y[:, 0], audio[-240:, 1])

    def test_silence_short_buffer_and_mono(self):
        for channel in ["Left", "Right", "Mix", "Stereo"]:
            x, y = snapshot(np.zeros((10, 1)), 48000, 50, channel)
            self.assertEqual(len(x), 10)
            self.assertEqual(y.shape, (10, 1))
            self.assertTrue(np.isfinite(y).all())
        x, y = snapshot(np.empty((0, 2)), 48000, 5)
        self.assertEqual(len(x), 0)
        self.assertEqual(len(y), 0)


if __name__ == "__main__":
    unittest.main()
