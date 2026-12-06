"""Circular scope face; keeps the normal time/amplitude waveform coordinates."""
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from ..themes import DEFAULT_THEME, PRESETS


class RoundView(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.values = np.empty((0, 1))
        self.theme = PRESETS[DEFAULT_THEME]
        self.trace_colors = (self.theme.left, self.theme.right)
        self.caption = ""
        self.stats_lines = ()

    def set_trace(self, values, caption):
        self.values = values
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
        painter.setPen(QtGui.QPen(QtGui.QColor(self.theme.left), 2))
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
            painter.drawText(QtCore.QRectF(face.left() + radius * 0.2,
                                           face.top() + radius * 0.35,
                                           radius * 1.6, radius * 0.5),
                             QtCore.Qt.AlignmentFlag.AlignCenter,
                             "\n".join(self.stats_lines))

    def _paint_traces(self, painter, face, radius):
        if len(self.values) <= 1:
            return
        center_y = face.center().y()
        for channel in range(self.values.shape[1]):
            path = QtGui.QPainterPath()
            for i, value in enumerate(self.values[:, channel]):
                point = QtCore.QPointF(face.left() + face.width() * i / (len(self.values) - 1),
                                       center_y - float(np.clip(value, -2, 2)) * radius * 0.8)
                if i == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)
            color = QtGui.QColor(self.trace_colors[channel])
            glow = QtGui.QColor(color)
            glow.setAlpha(45)
            painter.setPen(QtGui.QPen(glow, 7))
            painter.drawPath(path)
            painter.setPen(QtGui.QPen(color, 1.7))
            painter.drawPath(path)
