"""Linux output capture: records the monitor of a PulseAudio or PipeWire output."""
import threading

from .backend import Backend, BackendUnavailable, Output

SAMPLE_RATE = 48000  # The sound server resamples a monitor to whatever rate we ask for.
BLOCK_FRAMES = 512  # About 10 ms of audio per block.
STOP_TIMEOUT_SECONDS = 2


class LinuxBackend(Backend):
    listening_note = "Listening to the system output"
    no_outputs_help = "No monitor sources found. Check that PipeWire or PulseAudio is running."

    def __init__(self):
        # Imported here so the rest of the app, and its tests, don't need the library or
        # a running sound server. Loading it fails with OSError if libpulse is missing.
        try:
            import soundcard
        except (ImportError, OSError) as exc:
            raise BackendUnavailable(
                f"Audio capture needs the soundcard library and libpulse ({exc}).") from exc
        self.sc = soundcard

    def outputs(self):
        return [Output(mic.id, mic.name, SAMPLE_RATE, int(mic.channels))
                for mic in self.sc.all_microphones(include_loopback=True) if mic.isloopback]

    def default_output_id(self):
        # The monitor of an output is named after it, with ".monitor" added.
        try:
            monitor_id = self.sc.default_speaker().id + ".monitor"
        except (OSError, IndexError, RuntimeError):
            return None
        return monitor_id if any(o.id == monitor_id for o in self.outputs()) else None

    def open(self, output, on_block, on_error):
        microphone = self.sc.get_microphone(output.id, include_loopback=True)
        stream = _Stream(microphone, output, on_block, on_error)
        stream.start()
        return stream


class _Stream:
    """Reads blocks from a monitor on its own thread until closed."""

    def __init__(self, microphone, output, on_block, on_error):
        self.microphone = microphone
        self.output = output
        self.on_block = on_block
        self.on_error = on_error
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.run, name="scopesonic-capture", daemon=True)

    def start(self):
        self.thread.start()

    def run(self):
        try:
            with self.microphone.recorder(samplerate=self.output.rate,
                                          channels=self.output.channels,
                                          blocksize=BLOCK_FRAMES) as recorder:
                while not self.stopping.is_set():
                    self.on_block(recorder.record(numframes=BLOCK_FRAMES))
        except Exception as exc:
            if not self.stopping.is_set():  # Closing may interrupt a read; that's no error.
                self.on_error(str(exc))

    def close(self):
        self.stopping.set()
        self.thread.join(STOP_TIMEOUT_SECONDS)
