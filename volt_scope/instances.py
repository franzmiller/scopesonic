"""Numbered slots that let several copies of the widget run side by side."""
from PySide6 import QtCore

from . import APP_ID

MAX_SLOTS = 16


def claim_slot(directory=None):
    """Return ``(slot, lock)`` for the lowest free slot.

    Keep ``lock`` alive for the life of the process. The OS doesn't clear lock files,
    but Qt treats one as free once the process that wrote it has died, so a crash
    doesn't use up a slot. If no slot can be claimed, returns ``(0, None)``: running
    with shared settings beats refusing to start.
    """
    folder = QtCore.QDir(directory or QtCore.QDir.tempPath())
    for slot in range(MAX_SLOTS):
        lock = QtCore.QLockFile(folder.filePath(f"{APP_ID}-instance-{slot}.lock"))
        lock.setStaleLockTime(0)  # Only a dead owner makes a lock stale, never its age.
        if lock.tryLock(0):
            return slot, lock
    return 0, None
