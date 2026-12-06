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
