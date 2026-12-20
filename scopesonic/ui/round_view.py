"""Circular scope face: a time/amplitude waveform, or an XY shape, inside a circle."""
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from ..themes import DEFAULT_THEME, PRESETS


class RoundView(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.values = np.empty((0, 1))
        self.xy = None
        self.theme = PRESETS[DEFAULT_THEME]
        self.trace_colors = (self.theme.left, self.theme.right)
        self.caption = ""
        self.stats_lines = ()

    def set_trace(self, values, caption):
        self.values = values
        self.xy = None
        self.caption = caption
        self.update()

    def set_xy(self, left, right, caption):
        """Draw the right channel against the left inside the circle."""
        self.values = np.empty((0, 1))
        self.xy = (left, right)
        self.caption = caption
        self.update()

    def set_theme(self, theme, trace_colors):
        self.theme = theme
        self.trace_colors = trace_colors
        self.update()

    def set_stats(self, lines, visible):
        self.stats_lines = lines if visible else ()
        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        size = min(self.width(), self.height())
        face = QtCore.QRectF((self.width() - size) / 2 + 3,
                             (self.height() - size) / 2 + 3, size - 6, size - 6)
        painter.setBrush(QtGui.QColor(self.theme.background))
        painter.setPen(QtGui.QPen(QtGui.QColor(self.theme.outline_color), 2))
        painter.drawEllipse(face)
        clip = QtGui.QPainterPath()
        clip.addEllipse(face.adjusted(3, 3, -3, -3))
        painter.setClipPath(clip)
        radius = face.width() / 2
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        self._paint_traces(painter, face, radius)
        painter.setPen(QtGui.QColor(self.theme.left))
        painter.drawText(face.adjusted(0, radius * 1.45, 0, -radius * 0.2),
                         QtCore.Qt.AlignmentFlag.AlignCenter, self.caption)
        if self.stats_lines:
            font = painter.font()
            font.setPixelSize(max(8, min(11, int(size / 23))))
            painter.setFont(font)
            painter.drawText(self.stats_rect(face, radius), QtCore.Qt.AlignmentFlag.AlignCenter,
                             "\n".join(self.stats_lines))

    @staticmethod
    def stats_rect(face, radius):
        """Just inside the top rim, clear of the trace's middle, mirroring the caption."""
        return QtCore.QRectF(face.left() + radius * 0.4, face.top() + radius * 0.13,
                             radius * 1.2, radius * 0.3)

    def _paint_traces(self, painter, face, radius):
        center = face.center()
        if self.xy is not None:
            left, right = (np.clip(channel, -2, 2) * radius * 0.8 for channel in self.xy)
            self._paint_path(painter, center.x() + left, center.y() - right,
                             self.trace_colors[0])
            return
        if len(self.values) <= 1:
            return
        xs = face.left() + face.width() * np.arange(len(self.values)) / (len(self.values) - 1)
        for channel in range(self.values.shape[1]):
            ys = center.y() - np.clip(self.values[:, channel], -2, 2) * radius * 0.8
            self._paint_path(painter, xs, ys, self.trace_colors[channel])

    @staticmethod
    def _paint_path(painter, xs, ys, color):
        if len(xs) <= 1:
            return
        path = QtGui.QPainterPath(QtCore.QPointF(float(xs[0]), float(ys[0])))
        for x, y in zip(xs[1:], ys[1:]):
            path.lineTo(float(x), float(y))
        color = QtGui.QColor(color)
        glow = QtGui.QColor(color)
        glow.setAlpha(45)
        painter.setPen(QtGui.QPen(glow, 7))
        painter.drawPath(path)
        painter.setPen(QtGui.QPen(color, 1.7))
        painter.drawPath(path)
