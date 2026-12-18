"""Windows output capture through a WASAPI loopback stream."""
import numpy as np

from .backend import Backend, Output

FRAMES_PER_BUFFER = 256


class WindowsBackend(Backend):
    listening_note = "Listening to Windows output · ASIO-only audio may bypass this"
    no_outputs_help = "No loopback outputs found. Enable a Windows playback device."

    def __init__(self):
        # Imported here because the library only exists on Windows, and the rest of
        # the app (and its tests) must stay importable elsewhere.
        import pyaudiowpatch as pa
        self.pa = pa
        self.api = pa.PyAudio()

    def outputs(self):
        return [Output(int(device["index"]), device["name"],
                       int(device["defaultSampleRate"]), int(device["maxInputChannels"]))
                for device in self.api.get_loopback_device_info_generator()]

    def default_output_id(self):
        try:
            return int(self.api.get_default_wasapi_loopback()["index"])
        except OSError:
            return None

    def open(self, output, on_block, on_error):
        pa = self.pa
        channels = output.channels

        def callback(data, frame_count, time_info, status):
            """Runs on PortAudio's thread."""
            try:
                on_block(np.frombuffer(data, dtype=np.float32).reshape(-1, channels).copy())
                return None, pa.paContinue
            except Exception as exc:
                on_error(str(exc))
                return None, pa.paAbort

        stream = self.api.open(
            format=pa.paFloat32, channels=channels, rate=output.rate, input=True,
            input_device_index=output.id, frames_per_buffer=FRAMES_PER_BUFFER,
            stream_callback=callback,
        )
        return _Stream(stream)

    def close(self):
        if self.api is not None:
            api, self.api = self.api, None
            api.terminate()


class _Stream:
    def __init__(self, stream):
        self.stream = stream

    def close(self):
        try:
            self.stream.stop_stream()
        finally:
            self.stream.close()
