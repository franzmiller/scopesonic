import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from sound_scope import system_stats


class StatsTests(unittest.TestCase):
    def test_rates_use_elapsed_time_and_counter_resets_are_nonnegative(self):
        api = Mock()
        api.Error = RuntimeError
        api.cpu_percent.return_value = 23
        api.virtual_memory.return_value = SimpleNamespace(percent=51)
        api.net_io_counters.side_effect = [
            SimpleNamespace(bytes_recv=100, bytes_sent=200),
            SimpleNamespace(bytes_recv=4196, bytes_sent=2248),
            SimpleNamespace(bytes_recv=0, bytes_sent=0),
        ]
        clock = patch.object(system_stats.time, "monotonic", side_effect=[10, 12, 14])
        with patch.object(system_stats, "psutil", api), clock:
            sampler = system_stats.SystemStats()
            cpu, net = sampler.sample()
            self.assertEqual(cpu, "CPU 23% · RAM 51%")
            self.assertEqual(net, "↓ 2.0K/s  ↑ 1.0K/s")
            self.assertEqual(sampler.sample()[1], "↓ 0B/s  ↑ 0B/s")
            api.cpu_percent.assert_called_with(interval=None)

    def test_missing_dependency_is_nonfatal(self):
        with patch.object(system_stats, "psutil", None):
            self.assertIn("psutil", system_stats.SystemStats().sample()[0])
