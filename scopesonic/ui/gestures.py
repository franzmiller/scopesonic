"""Mouse handling for the scope faces (the plot and the circular view)."""
from PySide6 import QtCore

WHEEL_IN = 0.8
WHEEL_OUT = 1.25


class FaceGestures(QtCore.QObject):
    """Event filter: wheel zooms in any mode; the window's chrome handles dragging and resizing."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window

    def eventFilter(self, obj, event):
        if self.window.chrome.face_event(event):
            return True
        if event.type() == QtCore.QEvent.Type.Wheel:
            factor = WHEEL_IN if event.angleDelta().y() > 0 else WHEEL_OUT
            zoom = self.window.controls.zoom
            zoom.setValue(zoom.value() * factor)
            return True
        return super().eventFilter(obj, event)
