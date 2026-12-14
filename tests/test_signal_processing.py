import unittest

import numpy as np

from scopesonic.signal_processing import AutoGain, channel_peak, snapshot, xy_snapshot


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



class XYSnapshotTests(unittest.TestCase):
    def test_latest_window_of_each_channel(self):
        audio = np.arange(2000, dtype=float).reshape(1000, 2)
        left, right = xy_snapshot(audio, 48000, 5)
        np.testing.assert_array_equal(left, audio[-240:, 0])
        np.testing.assert_array_equal(right, audio[-240:, 1])

    def test_mono_draws_a_diagonal(self):
        audio = np.linspace(-1, 1, 500).reshape(500, 1)
        left, right = xy_snapshot(audio, 48000, 5)
        np.testing.assert_array_equal(left, right)

    def test_short_and_empty_buffers(self):
        left, right = xy_snapshot(np.zeros((10, 2)), 48000, 50)
        self.assertEqual((len(left), len(right)), (10, 10))
        left, right = xy_snapshot(np.empty((0, 2)), 48000, 5)
        self.assertEqual((len(left), len(right)), (0, 0))


class ChannelPeakTests(unittest.TestCase):
    def test_peak_follows_the_displayed_channels(self):
        audio = np.array([[0.2, -0.6], [0.4, 0.1]])
        self.assertAlmostEqual(channel_peak(audio, "Left"), 0.4)
        self.assertAlmostEqual(channel_peak(audio, "Right"), 0.6)
        self.assertAlmostEqual(channel_peak(audio, "Mix"), 0.25)
        for channel in ("Stereo", "XY"):
            self.assertAlmostEqual(channel_peak(audio, channel), 0.6)
        self.assertAlmostEqual(channel_peak(audio[:, :1], "Right"), 0.4)
        self.assertEqual(channel_peak(np.empty((0, 2)), "XY"), 0.0)


class AutoGainTests(unittest.TestCase):
    def test_quiet_audio_is_scaled_to_fill_most_of_the_view(self):
        self.assertAlmostEqual(AutoGain().update(0.2, 0), 4.0)

    def test_louder_audio_takes_effect_at_once(self):
        auto = AutoGain()
        auto.update(0.1, 0)
        self.assertAlmostEqual(auto.update(0.4, 0.016), 2.0)

    def test_quieter_audio_eases_in_over_seconds(self):
        auto = AutoGain()
        auto.update(0.4, 0)
        self.assertAlmostEqual(auto.update(0.1, 0.016), 2.0, places=1)
        for _ in range(int(2 / 0.016)):
            gain = auto.update(0.1, 0.016)
        self.assertTrue(3 < gain < 6, gain)  # About halfway after one release time.
        for _ in range(int(20 / 0.016)):
            gain = auto.update(0.1, 0.016)
        self.assertAlmostEqual(gain, 8.0, places=2)

    def test_gain_stays_within_limits(self):
        self.assertEqual(AutoGain().update(1.0, 0), 0.8)
        self.assertEqual(AutoGain().update(2.0, 0), AutoGain.MIN_GAIN)
        self.assertEqual(AutoGain().update(0.01, 0), AutoGain.MAX_GAIN)

    def test_silence_keeps_the_last_gain(self):
        auto = AutoGain()
        auto.update(0.2, 0)
        for _ in range(100):
            gain = auto.update(0.0, 1)
        self.assertAlmostEqual(gain, 4.0)
        self.assertEqual(AutoGain(gain=3).update(0.0, 0), 3)
        # Music coming back at the same level picks up right where it was.
        self.assertAlmostEqual(auto.update(0.2, 0.016), 4.0)

if __name__ == "__main__":
    unittest.main()
