"""Platform-independent snapshot extraction."""
import numpy as np


def snapshot(audio, rate, milliseconds, channel="Left", trigger=True):
    """Return a recent short window, optionally aligned to a rising crossing.

    Search only the preceding 50 ms so the snapshot stays recent. Stereo
    triggering uses the left channel; mono devices work in every mode.
    """
    if audio.ndim != 2 or not len(audio):
        return np.empty(0), np.empty((0, 1))
    if channel == "Stereo":
        values = audio[:, :2]
    elif channel == "Mix":
        values = audio.mean(axis=1, keepdims=True)
    else:
        index = min(1 if channel == "Right" else 0, audio.shape[1] - 1)
        values = audio[:, index:index + 1]
    count = min(len(values), max(2, round(rate * milliseconds / 1000)))
    start = len(values) - count
    if trigger and start > 0:
        lower = max(0, start - round(rate * 0.05))
        reference = values[lower:start + 1, 0]
        crossings = np.flatnonzero((reference[:-1] <= 0) & (reference[1:] > 0))
        if len(crossings):
            start = lower + int(crossings[-1]) + 1
    return np.arange(count) * 1000 / rate, values[start:start + count].copy()


def xy_snapshot(audio, rate, milliseconds):
    """Return the latest window's left and right channels, to plot against each other.

    No trigger: the XY shape doesn't depend on where the window starts. A mono device
    gives identical left and right, which draws a diagonal line.
    """
    if audio.ndim != 2 or not len(audio):
        return np.empty(0), np.empty(0)
    count = min(len(audio), max(2, round(rate * milliseconds / 1000)))
    recent = audio[-count:]
    right = 1 if audio.shape[1] > 1 else 0
    return recent[:, 0].copy(), recent[:, right].copy()


def channel_peak(audio, channel):
    """The loudest absolute value in the audio, for the channels being displayed."""
    if audio.ndim != 2 or not len(audio):
        return 0.0
    if channel == "Mix":
        values = audio.mean(axis=1)
    elif channel in ("Left", "Right"):
        values = audio[:, min(1 if channel == "Right" else 0, audio.shape[1] - 1)]
    else:
        values = audio[:, :2]
    return float(np.max(np.abs(values)))


class AutoGain:
    """Picks a gain that makes recent audio fill the view, in round steps.

    The gain is always one of STEPS (a 1-2-5 sequence), so the axis range stays a round
    number such as +-1, +-0.5 or +-0.2 and its labels change only when a step happens,
    not continuously. The tracked level jumps up to a louder peak at once, and the gain
    steps down with it, so loud passages never overflow the view. A quieter level eases
    down over a couple of seconds and must then stay quiet for HOLD_SECONDS before the gain
    steps up, so the view doesn't flip back and forth near a boundary. Near-silence
    leaves the gain alone instead of magnifying noise.
    """

    STEPS = (0.5, 1.0, 2.0, 5.0, 10.0, 20.0)
    MIN_GAIN = STEPS[0]
    MAX_GAIN = STEPS[-1]
    FIT = 1.0  # The largest step at which the peaks still fit the view.
    RELEASE_SECONDS = 2.0
    HOLD_SECONDS = 1.5
    SILENCE = 10 ** (-50 / 20)  # -50 dBFS

    def __init__(self, gain=1.0):
        self.gain = gain
        self.level = None
        self.waiting = 0.0  # Seconds the level has asked for a higher gain.

    def step_for(self, level):
        """The largest step at which a peak of this level still fits the view."""
        fitting = [step for step in self.STEPS if level * step <= self.FIT * (1 + 1e-9)]
        return fitting[-1] if fitting else self.MIN_GAIN

    def update(self, peak, elapsed):
        """Take the latest peak and the seconds since the last update; return the gain."""
        if peak < self.SILENCE:
            # Hold everything: easing the level toward silence would raise the gain to
            # its maximum and blow up the noise floor when the music stops.
            return self.gain
        first = self.level is None
        if first or peak >= self.level:
            self.level = peak
        else:
            self.level += (peak - self.level) * (1 - np.exp(-elapsed / self.RELEASE_SECONDS))
        step = self.step_for(self.level)
        if first or step < self.gain:
            self.gain = step
            self.waiting = 0.0
        elif step > self.gain:
            self.waiting += elapsed
            if self.waiting >= self.HOLD_SECONDS:
                self.gain = step
                self.waiting = 0.0
        else:
            self.waiting = 0.0
        return self.gain
