"""The window's frame: its flags, its background, and how it is moved and resized.

ScopeWindow asks a Chrome for everything about its frame and keeps the rest (shape, modes,
the tray) to itself. `default_chrome()` is the only platform check, the way
`default_backend()` is for audio capture. FramelessChrome draws its own header and handles
its own moving and resizing (Windows). NativeChrome (Linux) gives Studio the desktop's own
title bar and borders, and keeps the small faces frameless.
"""
import sys

from PySide6 import QtCore, QtGui, QtWidgets

from .controls import MODE_CIRCULAR, MODE_STUDIO

MIN_FACE_WIDTH = 160
MIN_FACE_HEIGHT = 100
TITLE_STRIP_HEIGHT = 48
# Studio's resize border, inside its 9 px layout margin, and how far from a corner the
# border still grabs that corner.
RESIZE_BORDER = 6
RESIZE_CORNER = 16
_EDGE = QtCore.Qt.Edge
_CURSOR = QtCore.Qt.CursorShape
RESIZE_CURSORS = {
    _EDGE.LeftEdge.value: _CURSOR.SizeHorCursor,
    _EDGE.RightEdge.value: _CURSOR.SizeHorCursor,
    _EDGE.TopEdge.value: _CURSOR.SizeVerCursor,
    _EDGE.BottomEdge.value: _CURSOR.SizeVerCursor,
    (_EDGE.TopEdge | _EDGE.LeftEdge).value: _CURSOR.SizeFDiagCursor,
    (_EDGE.BottomEdge | _EDGE.RightEdge).value: _CURSOR.SizeFDiagCursor,
    (_EDGE.TopEdge | _EDGE.RightEdge).value: _CURSOR.SizeBDiagCursor,
    (_EDGE.BottomEdge | _EDGE.LeftEdge).value: _CURSOR.SizeBDiagCursor,
}


class Chrome:
    """What a window frame must provide. ScopeWindow forwards its frame events here."""

    # Whether the operating system draws Studio's title, minimize and close, so the
    # window's own header leaves them out.
    native_title = False
    studio_margin = 9  # Studio's inner margin, in pixels.

    def __init__(self, window):
        self.window = window

    def window_flags(self, mode):
        """The flags the window is created with in this mode (stay-on-top is added or
        removed later)."""
        raise NotImplementedError

    def prepare(self):
        """Window attributes that must be set before the first show."""

    def apply_mode(self, mode):
        """Give the window the frame this mode needs; it may have to be re-shown."""

    def paint(self):
        """Paint the window's own background, if the frame needs that."""

    def mouse_press(self, event):
        """A left-button press on the window itself (not on a face)."""

    def mouse_move(self, event):
        """The mouse moved over the window itself."""

    def mouse_release(self, event):
        """The mouse was released over the window itself."""

    def leave(self):
        """The mouse left the window."""

    def face_event(self, event):
        """Mouse events on a scope face; return True if the chrome handled the event."""
        return False


class FramelessChrome(Chrome):
    """No operating-system frame: Studio has its own header and border, and the other modes
    drag and resize by their whole face.
    """

    # Compositing Linux window managers (Marco, for one) draw a drop shadow around a shaped
    # window's whole rectangle, which shows as dark corners around Circular. They don't
    # shadow a window with an alpha channel, so Linux asks for one. Windows is left alone.
    translucent = sys.platform.startswith("linux")

    def __init__(self, window):
        super().__init__(window)
        self.drag_origin = None  # Studio's title strip, or a face dragged by its whole area.
        self.resize_origin = None  # A face resized with Shift held.

    def window_flags(self, mode):
        return (QtCore.Qt.WindowType.FramelessWindowHint | QtCore.Qt.WindowType.Tool |
                QtCore.Qt.WindowType.WindowStaysOnTopHint)

    def prepare(self):
        if self.translucent:
            self.window.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)

    def paint(self):
        """A translucent window doesn't fill itself, so paint the style sheet's color."""
        window = self.window
        if not window.testAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground):
            return
        if window.active_mode == MODE_CIRCULAR:
            # The circular view draws its own face. Leaving the rest transparent is what
            # shapes the window under Wayland, where a mask only limits where clicks land.
            return
        option = QtWidgets.QStyleOption()
        option.initFrom(window)
        painter = QtGui.QPainter(window)
        window.style().drawPrimitive(QtWidgets.QStyle.PrimitiveElement.PE_Widget, option,
                                     painter, window)

    # Studio: its own border and title strip ---------------------------------------------

    def resize_edges(self, position):
        """Which window edges a point in Studio's border grabs; empty when it grabs none.

        Studio is frameless, so it draws no Windows border to resize by. Its layout margin
        leaves a strip around the edge that no child widget covers; the outer part of that
        strip acts as the border. Near a corner, the grab area along each edge is longer,
        so the corner is easy to hit.
        """
        edges = QtCore.Qt.Edge(0)
        window = self.window
        if window.active_mode != MODE_STUDIO:
            return edges
        x, y = position.x(), position.y()
        width, height = window.width(), window.height()
        if not (0 <= x < width and 0 <= y < height):
            return edges
        near_left, near_right = x < RESIZE_CORNER, x >= width - RESIZE_CORNER
        near_top, near_bottom = y < RESIZE_CORNER, y >= height - RESIZE_CORNER
        on_left, on_right = x < RESIZE_BORDER, x >= width - RESIZE_BORDER
        on_top, on_bottom = y < RESIZE_BORDER, y >= height - RESIZE_BORDER
        if on_left or ((on_top or on_bottom) and near_left):
            edges |= QtCore.Qt.Edge.LeftEdge
        if on_right or ((on_top or on_bottom) and near_right):
            edges |= QtCore.Qt.Edge.RightEdge
        if on_top or ((on_left or on_right) and near_top):
            edges |= QtCore.Qt.Edge.TopEdge
        if on_bottom or ((on_left or on_right) and near_bottom):
            edges |= QtCore.Qt.Edge.BottomEdge
        return edges

    def mouse_press(self, event):
        """Resize Studio by its border or drag it by its title strip.

        Other modes use face_event.
        """
        if event.button() != QtCore.Qt.MouseButton.LeftButton:
            return
        window = self.window
        edges = self.resize_edges(event.position().toPoint())
        if edges:
            # The window system runs the resize, the same as for a normal window border.
            window.windowHandle().startSystemResize(edges)
        elif event.position().y() < TITLE_STRIP_HEIGHT:
            self.drag_origin = event.globalPosition().toPoint() - window.frameGeometry().topLeft()

    def mouse_move(self, event):
        if self.drag_origin is not None:
            self.window.move(event.globalPosition().toPoint() - self.drag_origin)
            return
        edges = self.resize_edges(event.position().toPoint())
        cursor = RESIZE_CURSORS.get(edges.value)
        if cursor is None:
            self.window.unsetCursor()
        else:
            self.window.setCursor(cursor)

    def mouse_release(self, event):
        self.drag_origin = None

    def leave(self):
        self.window.unsetCursor()

    # Compact and Circular: drag or Shift+drag anywhere on the face -------------------------

    def face_event(self, event):
        if self.window.active_mode == MODE_STUDIO:
            return False
        kind = event.type()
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
            self._move_face(event.globalPosition().toPoint())
        elif kind == QtCore.QEvent.Type.MouseButtonRelease:
            self.drag_origin = self.resize_origin = None
        else:
            return False
        return True

    def _move_face(self, position):
        window = self.window
        if self.resize_origin is not None:
            origin, size = self.resize_origin
            delta = position - origin
            width = max(MIN_FACE_WIDTH, size.width() + delta.x())
            circular = window.active_mode == MODE_CIRCULAR
            height = width if circular else max(MIN_FACE_HEIGHT, size.height() + delta.y())
            window.resize(width, height)
        elif self.drag_origin is not None:
            window.move(position - self.drag_origin)


class NativeChrome(FramelessChrome):
    """Studio is a normal desktop window: native title bar, borders, resizing, and a taskbar
    entry. Compact and Circular stay frameless (Circular's round shape needs it), but move
    through the window system, which also works where an app may not place its own windows.
    """

    native_title = True
    studio_margin = 6

    def window_flags(self, mode):
        return self._flags(mode, QtCore.Qt.WindowType.WindowStaysOnTopHint)

    @staticmethod
    def _flags(mode, on_top):
        if mode == MODE_STUDIO:
            return QtCore.Qt.WindowType.Window | on_top
        return QtCore.Qt.WindowType.FramelessWindowHint | QtCore.Qt.WindowType.Tool | on_top

    def apply_mode(self, mode):
        window = self.window
        current = window.windowFlags()
        wanted = self._flags(mode, current & QtCore.Qt.WindowType.WindowStaysOnTopHint)
        frame = QtCore.Qt.WindowType.WindowType_Mask | QtCore.Qt.WindowType.FramelessWindowHint
        if (current & frame) == (wanted & frame):
            return
        # Changing window flags hides the window, so show it again if it was showing.
        visible = window.isVisible()
        window.setWindowFlags(wanted)
        if visible:
            window.show()

    # Studio's border and title bar belong to the window system.

    def mouse_press(self, event):
        pass

    def mouse_move(self, event):
        pass

    def face_event(self, event):
        window = self.window
        if (window.active_mode != MODE_STUDIO
                and event.type() == QtCore.QEvent.Type.MouseButtonPress
                and event.button() == QtCore.Qt.MouseButton.LeftButton
                and not event.modifiers() & QtCore.Qt.KeyboardModifier.ShiftModifier):
            handle = window.windowHandle()
            if handle is not None and handle.startSystemMove():
                return True
        # Shift-resize, the context menu, and moving by hand if the system can't.
        return super().face_event(event)


def default_chrome(window):
    """The frame for this platform: native Studio on Linux, frameless everywhere else."""
    if sys.platform.startswith("linux"):
        return NativeChrome(window)
    return FramelessChrome(window)
