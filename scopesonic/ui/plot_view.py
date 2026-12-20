"""Rectangular scope face, with labeled axes in the Studio mode."""
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

TRACE_WIDTH = 1.7
GLOW_WIDTH = 7
GLOW_ALPHA = 42


class PlotView(pg.PlotWidget):
    stats_label = None  # pyqtgraph calls resizeEvent from inside its constructor.

    def __init__(self):
        super().__init__()
        self.setMenuEnabled(False)
        self.setMouseEnabled(x=False, y=False)
        self.hideButtons()
        self.showGrid(x=True, y=True, alpha=0.15)
        self.xy = False
        self.auto_scaled = False
        self._label_axes()
        # Otherwise pyqtgraph rescales small ranges and relabels them, e.g. "mms".
        for axis in ("bottom", "left"):
            self.getAxis(axis).enableAutoSIPrefix(False)
        self.setYRange(-1, 1, padding=0)
        self.glows = [self.plot(), self.plot()]
        self.curves = [self.plot(), self.plot()]
        self.stats_label = QtWidgets.QLabel(self.viewport())
        self.stats_label.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.stats_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight)

    def set_trace(self, x, values, window_ms, gain):
        """Plot true signal values; gain zooms the view, so the axis stays accurate."""
        self._set_xy(False)
        for i in range(2):
            y = values[:, i] if i < values.shape[1] else np.empty(0)
            for curve in (self.curves[i], self.glows[i]):
                curve.setData(x if len(y) else np.empty(0), y)
        self.setXRange(0, window_ms, padding=0)
        self.setYRange(-1 / gain, 1 / gain, padding=0)

    def set_xy(self, left, right, gain):
        """Plot the right channel against the left, on equal square scales."""
        self._set_xy(True)
        for curve in (self.curves[0], self.glows[0]):
            curve.setData(left, right)
        for curve in (self.curves[1], self.glows[1]):
            curve.setData(np.empty(0), np.empty(0))
        self.setXRange(-1 / gain, 1 / gain, padding=0)
        self.setYRange(-1 / gain, 1 / gain, padding=0)

    def _set_xy(self, xy):
        if xy == self.xy:
            return
        self.xy = xy
        # Equal scales keep a circle in the audio round; the square sits centered.
        self.setAspectLocked(xy)
        self._label_axes()

    def set_auto_scaled(self, auto_scaled):
        """Say in the axis titles when Auto gain is moving the amplitude scale."""
        if auto_scaled == self.auto_scaled:
            return
        self.auto_scaled = auto_scaled
        self._label_axes()

    def _label_axes(self):
        # The title must fit the short Studio plot, so Amplitude is shortened when auto.
        auto = self.auto_scaled
        self._set_title("bottom", ("Left (FS, auto)" if auto else "Left (FS)") if self.xy
                        else "Time (ms)")
        self._set_title("left", ("Right (FS, auto)" if auto else "Right (FS)") if self.xy
                        else ("Amp (FS, auto)" if auto else "Amplitude (FS)"))

    def _set_title(self, axis, text):
        # Not PlotItem.setLabel: it also shows the axis, which Compact keeps hidden.
        self.getPlotItem().getAxis(axis).setLabel(text)

    def set_theme(self, theme, trace_colors):
        self.setBackground(theme.background)
        self.stats_label.setStyleSheet(f"background: {theme.background}; color: {theme.left}; "
                                       "font-size: 10px; padding: 2px;")
        for i, color in enumerate(trace_colors):
            self.curves[i].setPen(pg.mkPen(color, width=TRACE_WIDTH))
            glow = QtGui.QColor(color)
            glow.setAlpha(GLOW_ALPHA)
            self.glows[i].setPen(pg.mkPen(glow, width=GLOW_WIDTH))

    def set_axes_visible(self, visible):
        self.getPlotItem().showAxis("left", visible)
        self.getPlotItem().showAxis("bottom", visible)

    def set_stats(self, lines, visible):
        self.stats_label.setText("\n".join(lines))
        self.stats_label.adjustSize()
        self.stats_label.setVisible(visible)
        self._place_stats()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_stats()

    def _place_stats(self):
        if self.stats_label is None:
            return
        x = max(2, self.viewport().width() - self.stats_label.width() - 8)
        self.stats_label.move(x, 6)
        self.stats_label.raise_()
