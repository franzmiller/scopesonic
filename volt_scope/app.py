"""Application startup and shutdown."""
import sys

import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets

from . import APP_NAME, SETTINGS_APP, SETTINGS_ORG
from .capture import Capture
from .instances import claim_slot
from .ui.main_window import ScopeWindow


def open_settings(slot):
    """Open the settings for an instance slot.

    The first instance uses the top level, so settings saved by older versions still
    load. Additional instances keep their own group, so several widgets can each
    remember their own skin and position.
    """
    settings = QtCore.QSettings(SETTINGS_ORG, SETTINGS_APP)
    if slot:
        settings.beginGroup(f"instance{slot}")
    return settings


def main():
    if sys.platform != "win32":
        raise SystemExit(f"{APP_NAME} currently requires Windows (WASAPI loopback capture).")
    app = QtWidgets.QApplication(sys.argv)
    # Hiding to the tray must not quit, and Tool windows don't count as "last window"
    # for Qt anyway, so the app quits only through ScopeWindow.closed.
    app.setQuitOnLastWindowClosed(False)
    pg.setConfigOptions(antialias=True)
    slot, lock = claim_slot()
    try:
        try:
            window = ScopeWindow(Capture(), open_settings(slot), slot)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(None, f"{APP_NAME} startup error", str(exc))
            return 1
        window.closed.connect(app.quit, QtCore.Qt.ConnectionType.QueuedConnection)
        window.show()
        return app.exec()
    finally:
        if lock is not None:
            lock.unlock()
