"""Application startup and shutdown."""
import sys

import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets

from . import APP_NAME
from .capture import Capture
from .instances import claim_slot
from .settings import migrate_legacy_settings, open_settings
from .ui.main_window import ScopeWindow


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
            migrate_legacy_settings()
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
