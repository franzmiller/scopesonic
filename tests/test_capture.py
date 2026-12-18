import sys
import threading
import types
import unittest
from unittest.mock import patch

import numpy as np

from scopesonic.capture import (
    Backend,
    BackendUnavailable,
    Capture,
    Output,
    RollingBuffer,
    default_backend,
)
from scopesonic.capture.linux import LinuxBackend
from scopesonic.capture.windows import WindowsBackend


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def block(frames=256, channels=2, value=1.0):
    return np.full((frames, channels), value, dtype=np.float32)


class RollingBufferTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.buffer = RollingBuffer(self.clock)
        self.buffer.reset(48000, 2)

    def test_empty_until_audio_arrives(self):
        audio = self.buffer.read()
        self.assertEqual(audio.shape, (0, 2))

    def test_survives_multiple_reads_and_expires(self):
        self.buffer.push(block())
        self.assertEqual(len(self.buffer.read()), 256)
        self.assertEqual(len(self.buffer.read()), 256)
        self.clock.now += 1
        self.assertEqual(len(self.buffer.read()), 0)

    def test_keeps_about_a_quarter_second_and_drops_the_oldest(self):
        for i in range(100):
            self.buffer.push(block(value=i))
        audio = self.buffer.read()
        self.assertGreaterEqual(len(audio), 12000)
        self.assertLess(len(audio), 12000 + 256)
        self.assertEqual(audio[-1, 0], 99)  # The newest audio is the part kept.

    def test_reset_discards_audio_and_sets_the_format(self):
        self.buffer.push(block())
        self.buffer.reset(44100, 1)
        self.assertEqual(self.buffer.read().shape, (0, 1))
        self.buffer.push(block(channels=1))
        self.assertEqual(self.buffer.read().shape, (256, 1))


class FakeStream:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class FakeBackend(Backend):
    listening_note = "Listening to the fake"
    no_outputs_help = "Plug in a fake."

    def __init__(self):
        self.listed = [Output("a", "First", 48000, 2), Output("b", "Second", 44100, 1)]
        self.opened = []
        self.closed = False

    def outputs(self):
        return self.listed

    def default_output_id(self):
        return "b"

    def open(self, output, on_block, on_error):
        stream = FakeStream()
        self.opened.append((output, on_block, on_error, stream))
        return stream

    def close(self):
        self.closed = True


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.capture = Capture(self.backend)

    def test_passes_outputs_and_hints_through(self):
        self.assertEqual([o.name for o in self.capture.outputs()], ["First", "Second"])
        self.assertEqual(self.capture.default_output_id(), "b")
        self.assertEqual(self.capture.listening_note, "Listening to the fake")
        self.assertEqual(self.capture.no_outputs_help, "Plug in a fake.")

    def test_start_adopts_the_outputs_format_and_receives_audio(self):
        self.assertFalse(self.capture.running)
        self.capture.start(self.backend.listed[1])
        self.assertTrue(self.capture.running)
        self.assertEqual((self.capture.rate, self.capture.channels), (44100, 1))
        _, on_block, _, _ = self.backend.opened[0]
        on_block(block(channels=1))
        self.assertEqual(self.capture.read().shape, (256, 1))

    def test_switching_outputs_closes_the_old_stream_and_clears_the_buffer(self):
        self.capture.start(self.backend.listed[0])
        self.backend.opened[0][1](block())
        self.capture.start(self.backend.listed[1])
        self.assertTrue(self.backend.opened[0][3].closed)
        self.assertFalse(self.backend.opened[1][3].closed)
        self.assertEqual(len(self.capture.read()), 0)

    def test_stream_failure_is_reported_and_cleared_by_the_next_start(self):
        self.capture.start(self.backend.listed[0])
        self.backend.opened[0][2]("device unplugged")
        self.assertEqual(self.capture.error, "device unplugged")
        self.capture.start(self.backend.listed[0])
        self.assertEqual(self.capture.error, "")

    def test_failing_to_open_leaves_capture_stopped(self):
        self.backend.open = lambda *args: (_ for _ in ()).throw(OSError("busy"))
        with self.assertRaises(OSError):
            self.capture.start(self.backend.listed[0])
        self.assertFalse(self.capture.running)

    def test_close_stops_the_stream_and_releases_the_backend_once_or_twice(self):
        self.capture.start(self.backend.listed[0])
        self.capture.close()
        self.capture.close()
        self.assertTrue(self.backend.opened[0][3].closed)
        self.assertTrue(self.backend.closed)
        self.assertFalse(self.capture.running)


class WindowsBackendTests(unittest.TestCase):
    """Runs the Windows backend against a stand-in for PyAudioWPatch."""

    def setUp(self):
        self.stream = FakeStream()
        self.stream.stop_stream = lambda: setattr(self.stream, "stopped", True)
        outer = self

        class PyAudio:
            terminated = False
            opened = None

            def get_loopback_device_info_generator(self):
                yield {"index": 7, "name": "Speakers [Loopback]", "defaultSampleRate": 48000.0,
                       "maxInputChannels": 2}

            def get_default_wasapi_loopback(self):
                return {"index": 7}

            def open(self, **kwargs):
                PyAudio.opened = kwargs
                return outer.stream

            def terminate(self):
                PyAudio.terminated = True

        self.PyAudio = PyAudio
        module = types.SimpleNamespace(PyAudio=PyAudio, paFloat32=1, paContinue=0, paAbort=2)
        patcher = patch.dict(sys.modules, {"pyaudiowpatch": module})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.backend = WindowsBackend()

    def test_lists_loopback_outputs_as_plain_records(self):
        self.assertEqual(self.backend.outputs(), [Output(7, "Speakers [Loopback]", 48000, 2)])
        self.assertEqual(self.backend.default_output_id(), 7)

    def test_default_output_is_none_when_windows_has_no_loopback(self):
        self.backend.api.get_default_wasapi_loopback = lambda: (_ for _ in ()).throw(OSError())
        self.assertIsNone(self.backend.default_output_id())

    def test_stream_delivers_float_blocks_and_reports_failures(self):
        blocks, errors = [], []
        output = self.backend.outputs()[0]
        stream = self.backend.open(output, blocks.append, errors.append)
        opened = self.PyAudio.opened
        self.assertEqual((opened["channels"], opened["rate"], opened["input_device_index"]),
                         (2, 48000, 7))
        callback = opened["stream_callback"]
        data = np.arange(8, dtype=np.float32).tobytes()
        self.assertEqual(callback(data, 4, None, 0), (None, 0))
        self.assertEqual(blocks[0].shape, (4, 2))
        self.assertEqual(callback(b"123", 1, None, 0), (None, 2))  # Not a whole float.
        self.assertEqual(len(errors), 1)
        stream.close()
        self.assertTrue(self.stream.stopped and self.stream.closed)

    def test_close_terminates_the_library_once(self):
        self.backend.close()
        self.backend.close()
        self.assertTrue(self.PyAudio.terminated)
        self.assertIsNone(self.backend.api)


class FakeMicrophone:
    def __init__(self, id, name, isloopback=True, channels=2):
        self.id, self.name, self.isloopback, self.channels = id, name, isloopback, channels
        self.recorded = []  # (samplerate, channels, blocksize) of each recorder opened
        self.fail_after = None  # Raise on this many-th read, to simulate a dying stream.
        self.exited = threading.Event()

    def recorder(self, samplerate, channels=None, blocksize=None):
        self.recorded.append((samplerate, channels, blocksize))
        return FakeRecorder(self)


class FakeRecorder:
    def __init__(self, microphone):
        self.microphone = microphone
        self.reads = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.microphone.exited.set()

    def record(self, numframes):
        self.reads += 1
        if self.microphone.fail_after is not None and self.reads > self.microphone.fail_after:
            raise OSError("server went away")
        threading.Event().wait(0.002)  # Real reads block until audio arrives.
        return np.full((numframes, self.microphone.channels), 0.5, dtype=np.float32)


class LinuxBackendTests(unittest.TestCase):
    """Runs the Linux backend against a stand-in for the soundcard library."""

    def setUp(self):
        self.monitor = FakeMicrophone("sink_a.monitor", "Monitor of Speakers")
        self.other = FakeMicrophone("sink_b.monitor", "Monitor of HDMI", channels=6)
        self.input = FakeMicrophone("alsa_input.mic", "Microphone", isloopback=False)
        self.speaker = types.SimpleNamespace(id="sink_a")
        self.microphones = [self.monitor, self.other, self.input]
        self.errors = []
        module = types.SimpleNamespace(
            all_microphones=lambda include_loopback: self.microphones,
            default_speaker=lambda: self.speaker,
            get_microphone=lambda id, include_loopback: next(
                m for m in self.microphones if m.id == id))
        patcher = patch.dict(sys.modules, {"soundcard": module})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.backend = LinuxBackend()

    def test_lists_only_monitors_at_a_fixed_rate(self):
        self.assertEqual(self.backend.outputs(), [
            Output("sink_a.monitor", "Monitor of Speakers", 48000, 2),
            Output("sink_b.monitor", "Monitor of HDMI", 48000, 6)])

    def test_default_output_is_the_monitor_of_the_default_speaker(self):
        self.assertEqual(self.backend.default_output_id(), "sink_a.monitor")

    def test_default_output_is_none_without_a_matching_monitor(self):
        self.speaker = types.SimpleNamespace(id="sink_gone")
        self.assertIsNone(self.backend.default_output_id())

    def test_default_output_is_none_without_any_speaker(self):
        def no_speaker():
            raise IndexError("no speakers")
        sys.modules["soundcard"].default_speaker = no_speaker
        self.assertIsNone(self.backend.default_output_id())

    def test_stream_delivers_blocks_until_closed(self):
        got = threading.Event()
        blocks = []

        def on_block(block):
            blocks.append(block)
            got.set()

        stream = self.backend.open(self.backend.outputs()[0], on_block, self.fail)
        self.assertTrue(got.wait(2))
        stream.close()
        self.assertTrue(self.monitor.exited.is_set())
        self.assertFalse(stream.thread.is_alive())
        self.assertEqual(blocks[0].shape, (512, 2))
        self.assertEqual(blocks[0].dtype, np.float32)
        self.assertEqual(self.monitor.recorded, [(48000, 2, 512)])
        self.assertEqual(self.errors, [])

    def test_a_dying_stream_reports_its_error(self):
        self.monitor.fail_after = 3
        failed = threading.Event()
        stream = self.backend.open(self.backend.outputs()[0], lambda block: None,
                                   lambda message: (self.errors.append(message), failed.set()))
        self.assertTrue(failed.wait(2))
        stream.close()
        self.assertEqual(self.errors, ["server went away"])

    def fail(self, message):
        self.errors.append(message)


class LinuxBackendUnavailableTests(unittest.TestCase):
    def test_missing_library_is_reported_as_unavailable(self):
        with patch.dict(sys.modules, {"soundcard": None}):  # None makes the import fail.
            with self.assertRaisesRegex(BackendUnavailable, "soundcard"):
                LinuxBackend()

    def test_library_that_cannot_load_libpulse_is_reported_as_unavailable(self):
        real_import = __import__

        def failing_import(name, *args, **kwargs):
            if name == "soundcard":
                raise OSError("libpulse.so.0: cannot open shared object file")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", failing_import):
            with self.assertRaisesRegex(BackendUnavailable, "libpulse"):
                LinuxBackend()


class DefaultBackendTests(unittest.TestCase):
    def test_linux_gets_the_linux_backend(self):
        module = types.SimpleNamespace()
        with patch.object(sys, "platform", "linux"), patch.dict(sys.modules, {"soundcard": module}):
            self.assertIsInstance(default_backend(), LinuxBackend)

    def test_unsupported_platform_says_so(self):
        with patch.object(sys, "platform", "plan9"):
            with self.assertRaisesRegex(BackendUnavailable, "plan9"):
                default_backend()


if __name__ == "__main__":
    unittest.main()
