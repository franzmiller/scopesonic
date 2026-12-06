"""Mouse handling for the scope faces (the plot and the circular view)."""
from PySide6 import QtCore

from .controls import MODE_CIRCULAR, MODE_STUDIO

MIN_FACE_WIDTH = 160
MIN_FACE_HEIGHT = 100
WHEEL_IN = 0.8
WHEEL_OUT = 1.25


class FaceGestures(QtCore.QObject):
    """Event filter: wheel zooms in any mode; frameless modes also drag and resize."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.drag_origin = None
        self.resize_origin = None

    def eventFilter(self, obj, event):
        kind = event.type()
        if self.window.active_mode != MODE_STUDIO and self._handle_frameless(event, kind):
            return True
        if kind == QtCore.QEvent.Type.Wheel:
            factor = WHEEL_IN if event.angleDelta().y() > 0 else WHEEL_OUT
            zoom = self.window.controls.zoom
            zoom.setValue(zoom.value() * factor)
            return True
        return super().eventFilter(obj, event)

    def _handle_frameless(self, event, kind):
        if kind == QtCore.QEvent.Type.ContextMenu:
            self.window.contextMenuEvent(event)
        elif (kind == QtCore.QEvent.Type.MouseButtonPress
              and event.button() == QtCore.Qt.MouseButton.LeftButton):
            position = event.globalPosition().toPoint()
            if event.modifiers() & QtCore.Qt.KeyboardModifier.ShiftModifier:
                self.resize_origin = (position, self.window.size())
            else:
                self.drag_origin = position - self.window.pos()
        elif kind == QtCore.QEvent.Type.MouseMove:
            self._handle_move(event.globalPosition().toPoint())
        elif kind == QtCore.QEvent.Type.MouseButtonRelease:
            self.drag_origin = self.resize_origin = None
        else:
            return False
        return True

    def _handle_move(self, position):
        if self.resize_origin is not None:
            origin, size = self.resize_origin
            delta = position - origin
            width = max(MIN_FACE_WIDTH, size.width() + delta.x())
            circular = self.window.active_mode == MODE_CIRCULAR
            height = width if circular else max(MIN_FACE_HEIGHT, size.height() + delta.y())
            self.window.resize(width, height)
        elif self.drag_origin is not None:
            self.window.move(position - self.drag_origin)
