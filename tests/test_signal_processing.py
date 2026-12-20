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
    def test_gain_is_always_a_round_step(self):
        auto = AutoGain()
        for peak in (0.03, 0.07, 0.15, 0.2, 0.33, 0.45, 0.6, 0.99, 1.0, 1.7):
            auto.level = None
            self.assertIn(auto.update(peak, 0), AutoGain.STEPS, peak)

    def test_picks_the_largest_step_where_the_peak_still_fits(self):
        for peak, gain in ((0.2, 5.0), (0.21, 2.0), (0.5, 2.0), (0.51, 1.0), (1.0, 1.0),
                           (1.01, 0.5), (0.1, 10.0)):
            self.assertEqual(AutoGain().update(peak, 0), gain, peak)

    def test_louder_audio_steps_down_at_once(self):
        auto = AutoGain()
        self.assertEqual(auto.update(0.1, 0), 10.0)
        self.assertEqual(auto.update(0.4, 0.016), 2.0)

    def test_quieter_audio_steps_up_only_after_it_stays_quiet(self):
        auto = AutoGain()
        auto.update(0.4, 0)
        self.assertEqual(auto.gain, 2.0)
        asked_at = stepped_at = None
        for tick in range(1, 2000):
            elapsed = tick * 0.016
            gain = auto.update(0.1, 0.016)
            if asked_at is None and auto.step_for(auto.level) > 2.0:
                asked_at = elapsed
            if stepped_at is None and gain > 2.0:
                stepped_at = elapsed
        self.assertIsNotNone(asked_at)
        self.assertGreater(asked_at, 1.0)  # The level itself eases down over seconds.
        self.assertGreaterEqual(stepped_at - asked_at, AutoGain.HOLD_SECONDS - 0.05)
        self.assertEqual(gain, 5.0)

    def test_a_brief_dip_does_not_step_up(self):
        auto = AutoGain()
        auto.update(0.4, 0)
        for _ in range(500):  # Loud, with short quiet gaps that never last the hold time.
            auto.update(0.4, 0.016)
            for _ in range(3):
                auto.update(0.05, 0.016)
        self.assertEqual(auto.gain, 2.0)

    def test_a_loud_peak_cancels_a_pending_step_up(self):
        auto = AutoGain()
        auto.update(0.4, 0)
        auto.level = 0.1  # As if the audio had just gone quiet.
        auto.update(0.1, 1.0)
        self.assertEqual(auto.gain, 2.0)
        auto.update(0.4, 0.016)
        auto.level = 0.1
        auto.update(0.1, 1.0)
        self.assertEqual(auto.gain, 2.0)  # The wait started over.

    def test_starts_on_a_step_even_from_a_hand_set_gain(self):
        self.assertEqual(AutoGain(gain=7.33).update(0.3, 0), 2.0)

    def test_gain_stays_within_limits(self):
        self.assertEqual(AutoGain().update(2.0, 0), AutoGain.MIN_GAIN)
        self.assertEqual(AutoGain().update(0.01, 0), AutoGain.MAX_GAIN)

    def test_silence_keeps_the_last_gain(self):
        auto = AutoGain()
        auto.update(0.2, 0)
        for _ in range(100):
            gain = auto.update(0.0, 1)
        self.assertEqual(gain, 5.0)
        self.assertEqual(AutoGain(gain=3).update(0.0, 0), 3)
        # Music coming back at the same level picks up right where it was.
        self.assertEqual(auto.update(0.2, 0.016), 5.0)


if __name__ == "__main__":
    unittest.main()
