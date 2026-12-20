"""The widget's window: connects capture, controls and the scope faces."""
import math
import time

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from .. import APP_NAME
from ..signal_processing import AutoGain, channel_peak, snapshot, xy_snapshot
from ..system_stats import SystemStats
from ..themes import CUSTOM_THEME, DEFAULT_THEME, PRESETS, Theme
from .chrome import MIN_FACE_HEIGHT, MIN_FACE_WIDTH, default_chrome
from .color_dialog import ColorDialog, open_in_front
from .controls import (CHANNEL_XY, MODE_CIRCULAR, MODE_COMPACT, MODE_STUDIO, MODES,
                       ControlsPanel)
from .gestures import FaceGestures
from .plot_view import PlotView
from .round_view import RoundView

STATS_INTERVAL_MS = 2000
# Compact and Circular's shared width before either has been sized: Medium.
DEFAULT_FACE_WIDTH = 280
NEW_INSTANCE_OFFSET = 40
FRAME_SETTLE_MS = 150
STYLE_SHEET = """
    QWidget { background: #101721; color: #dce8f5; font-size: 12px; }
    QComboBox, QPushButton, QDoubleSpinBox { background: #202d3d;
        border: 1px solid #35465c; border-radius: 4px; padding: 4px; }
    QPushButton:checked { background: #395375; }
    QWidget:disabled { color: #5d6b7c; }
"""


class ScopeWindow(QtWidgets.QWidget):
    closed = QtCore.Signal()
    def __init__(self, capture, settings, slot=0):
        super().__init__()
        self.capture = capture
        self.settings = settings
        self.title = f"{APP_NAME} #{slot + 1}" if slot else APP_NAME
        self.color_dialog = None
        self.stats_lines = ("CPU — · RAM —", "↓ —  ↑ —")
        self.stats_sampler = SystemStats()
        self.held = np.empty((0, 2))
        self.auto = AutoGain()
        self.auto_updated_at = None
        self.shut_down = False
        self.active_mode = MODE_STUDIO
        self.studio_geometry = None
        # The exact center of the last mode change and the geometry that change produced.
        # While the window stays put, later changes reuse this center, so going back and
        # forth between modes doesn't drift by a pixel when sizes differ by an odd amount.
        self.mode_center = None
        self.mode_placed_geometry = None
        self.mode_geometries = {
            name: settings.value(f"geometry_{name}") for name in (MODE_COMPACT, MODE_CIRCULAR)
        }
        # Compact and Circular share one size: the circle's diameter is Compact's width.
        # None until one of them has been used; older settings fall back to each mode's
        # own saved geometry.
        face_width = settings.value("face_width")
        self.face_width = int(face_width) if face_width is not None else None
        self.custom_theme = self._load_custom_theme(settings)

        self.setWindowTitle(self.title)
        self.chrome = default_chrome(self)
        saved_mode = settings.value("mode", MODE_STUDIO)
        self.setWindowFlags(self.chrome.window_flags(saved_mode if saved_mode in MODES
                                                     else MODE_STUDIO))
        self.chrome.prepare()
        self.resize(740, 340)
        self.setStyleSheet(STYLE_SHEET)

        self._build_layout()
        self._build_timers()
        self._connect_signals()

        self.apply_theme()
        self._restore_position(slot)
        self.refresh_devices()
        self.change_fps()
        self.change_pin(self.controls.pin.isChecked())
        self.controls.mode.setCurrentText(settings.value("mode", MODE_STUDIO))
        self._restore_mode_geometry()
        self._build_tray()
        self.update_stats_display()

    # Construction ----------------------------------------------------------------------

    def _build_layout(self):
        layout = QtWidgets.QVBoxLayout(self)
        # change_mode sets this on every switch, but not for the mode a window starts in.
        margin = self.chrome.studio_margin
        layout.setContentsMargins(margin, margin, margin, margin)

        self.header_widget = QtWidgets.QWidget()
        header = QtWidgets.QHBoxLayout(self.header_widget)
        header.setContentsMargins(0, 0, 0, 0)
        title = QtWidgets.QLabel(self.title)
        title.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        header.addWidget(title)
        header.addStretch()
        self.freeze = self._header_button("Freeze", header, checkable=True)
        self.controls_button = self._header_button("Controls", header, checkable=True)
        self.controls_button.setChecked(True)
        minimize = self._header_button("—", header)
        minimize.clicked.connect(self.hide_to_tray)
        close = self._header_button("×", header)
        close.clicked.connect(self.close)
        if self.chrome.native_title:
            # The window system's title bar already shows the title and has these buttons.
            for widget in (title, minimize, close):
                widget.hide()
        layout.addWidget(self.header_widget)

        gestures = FaceGestures(self)
        self.plot_view = PlotView()
        self.plot_view.viewport().installEventFilter(gestures)
        layout.addWidget(self.plot_view, 1)
        self.round_view = RoundView()
        self.round_view.installEventFilter(gestures)
        self.round_view.hide()
        layout.addWidget(self.round_view, 1)

        self.controls = ControlsPanel(self.settings)
        layout.addWidget(self.controls)

        self.footer_widget = QtWidgets.QWidget()
        footer = QtWidgets.QHBoxLayout(self.footer_widget)
        footer.setContentsMargins(0, 0, 0, 0)
        self.status = QtWidgets.QLabel("Select a playback output")
        footer.addWidget(self.status, 1)
        layout.addWidget(self.footer_widget)

        # Hovering the border sets a resize cursor on the window. Children would inherit
        # it if the mouse moved straight onto them, so give each its own normal cursor.
        self.setMouseTracking(True)
        for child in (self.header_widget, self.plot_view, self.round_view, self.controls,
                      self.footer_widget):
            child.setCursor(QtCore.Qt.CursorShape.ArrowCursor)

    @staticmethod
    def _load_custom_theme(settings):
        """The saved custom colors; an older save has no ring color, which means "left"."""
        colors = [settings.value(f"color{i}", color)
                  for i, color in enumerate(PRESETS[DEFAULT_THEME][:3])]
        outline = settings.value("color3")
        return Theme(*colors, outline if isinstance(outline, str) and outline else None)

    @staticmethod
    def _header_button(text, layout, checkable=False):
        button = QtWidgets.QPushButton(text)
        button.setCheckable(checkable)
        layout.addWidget(button)
        return button

    def _build_timers(self):
        """Both timers run only while the window is shown; see showEvent and hideEvent."""
        self.timer = QtCore.QTimer(self)
        self.timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.stats_timer = QtCore.QTimer(self)
        self.stats_timer.setInterval(STATS_INTERVAL_MS)
        self.stats_timer.timeout.connect(self.tick_stats)

    def _connect_signals(self):
        controls = self.controls
        self.controls_button.toggled.connect(controls.setVisible)
        controls.refresh.clicked.connect(self.refresh_devices)
        controls.colors.clicked.connect(self.edit_colors)
        controls.show_stats.toggled.connect(self.update_stats_display)
        controls.theme.currentTextChanged.connect(self.apply_theme)
        controls.channel.currentTextChanged.connect(self.apply_theme)
        controls.device.currentIndexChanged.connect(self.select_device)
        controls.fps.currentTextChanged.connect(self.change_fps)
        controls.pin.toggled.connect(self.change_pin)
        controls.mode.currentTextChanged.connect(self.change_mode)
        controls.auto_gain.toggled.connect(self.toggle_auto_gain)
        for signal in (controls.zoom.valueChanged, controls.gain.valueChanged,
                       controls.channel.currentTextChanged, controls.trigger.toggled):
            signal.connect(self.render)

    def _restore_position(self, slot):
        geometry = self.settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        elif slot:
            # A new instance shouldn't open exactly on top of an existing one.
            screen = QtGui.QGuiApplication.primaryScreen().availableGeometry().topLeft()
            offset = NEW_INSTANCE_OFFSET * slot
            self.move(screen + QtCore.QPoint(offset, offset))

    def _restore_mode_geometry(self):
        """The last-used mode saved where the window was when it closed; go back there."""
        geometry = self.mode_geometries.get(self.active_mode)
        if geometry is not None:
            self.restoreGeometry(geometry)

    def _build_tray(self):
        self.tray = QtWidgets.QSystemTrayIcon(self)
        icon = self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_ComputerIcon)
        self.tray.setIcon(icon)
        self.tray.setToolTip(f"{self.title} — click to show or hide")
        self.tray_toggled_at = float("-inf")
        menu = QtWidgets.QMenu(self)
        menu.addAction("Show scope").triggered.connect(self.show_from_tray)
        menu.addAction("Hide scope").triggered.connect(self.hide_to_tray)
        menu.addSeparator()
        menu.addAction("Quit").triggered.connect(self.close)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_activated)
        if QtWidgets.QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    # Audio and rendering ---------------------------------------------------------------

    def tick(self):
        if self.freeze.isChecked():
            return
        if self.capture.error:
            self.status.setText(f"Capture error: {self.capture.error}")
            return
        if not self.capture.running:
            return
        audio = self.capture.read()
        self.held = audio
        if self.controls.auto_gain.isChecked():
            self.update_auto_gain()
        self.render()
        if not len(audio):
            self.status.setText("No audio frames · play some audio, or reselect the output")
        else:
            peak = float(np.max(np.abs(audio)))
            db = 20 * np.log10(max(peak, 1e-8))
            if self.controls.channel.currentText() != CHANNEL_XY:
                hint = "wheel = time zoom"
            elif audio.ndim == 2 and audio.shape[1] < 2:
                hint = "mono output: XY draws a diagonal line"
            else:
                hint = "wheel = trace length"
            self.status.setText(f"{self.capture.rate:,} Hz · peak {db:.1f} dBFS · "
                                f"{self.controls.fps.currentText()} · {hint}")

    def update_auto_gain(self):
        now = time.monotonic()
        elapsed = 0 if self.auto_updated_at is None else now - self.auto_updated_at
        self.auto_updated_at = now
        peak = channel_peak(self.held, self.controls.channel.currentText())
        self.controls.show_auto_gain(self.auto.update(peak, elapsed))

    def render(self, *_):
        controls = self.controls
        window_ms = controls.zoom.value()
        gain = controls.gain.value()
        self.plot_view.set_auto_scaled(controls.auto_gain.isChecked())
        caption = f"{window_ms:g} ms · {controls.fps.currentText()}"
        if controls.channel.currentText() == CHANNEL_XY:
            left, right = xy_snapshot(self.held, self.capture.rate, window_ms)
            self.plot_view.set_xy(left, right, gain)
            self.round_view.set_xy(left * gain, right * gain, caption)
            return
        x, values = snapshot(self.held, self.capture.rate, window_ms,
                             controls.channel.currentText(), controls.trigger.isChecked())
        self.plot_view.set_trace(x, values, window_ms, gain)
        self.round_view.set_trace(values * gain, caption)

    def tick_stats(self):
        self.stats_lines = self.stats_sampler.sample()
        self.update_stats_display()

    def update_stats_display(self, *_):
        visible = self.controls.show_stats.isChecked()
        self.plot_view.set_stats(self.stats_lines, visible)
        self.round_view.set_stats(self.stats_lines, visible)

    # Devices ---------------------------------------------------------------------------

    def refresh_devices(self):
        combo = self.controls.device
        previous = combo.currentData()
        preferred = previous.name if previous else self.settings.value("device", "")
        combo.blockSignals(True)
        combo.clear()
        try:
            outputs = self.capture.outputs()
            default = self.capture.default_output_id()
            selected = 0
            for i, output in enumerate(outputs):
                combo.addItem(output.name, output)
                if output.id == default:
                    selected = i
            for i, output in enumerate(outputs):
                if output.name == preferred:
                    selected = i
            combo.setCurrentIndex(selected)
        except Exception as exc:
            self.status.setText(f"Cannot list outputs: {exc}")
        finally:
            combo.blockSignals(False)
        self.select_device()

    def select_device(self, *_):
        self.held = np.empty((0, 2))
        self.render()
        output = self.controls.device.currentData()
        if output is None:
            self.capture.stop()
            self.status.setText(self.capture.no_outputs_help)
            return
        try:
            self.capture.start(output)
            self.status.setText(self.capture.listening_note)
        except Exception as exc:
            self.status.setText(f"Capture failed: {exc}")
            self.status.setToolTip(str(exc))

    # Display settings ------------------------------------------------------------------

    def current_theme(self):
        return PRESETS.get(self.controls.theme.currentText(), self.custom_theme)

    def apply_theme(self, *_):
        theme = self.current_theme()
        trace_colors = theme.trace_colors(self.controls.channel.currentText())
        self.plot_view.set_theme(theme, trace_colors)
        self.round_view.set_theme(theme, trace_colors)

    def edit_colors(self):
        if self.color_dialog is not None:
            self.color_dialog.raise_()
            self.color_dialog.activateWindow()
            return
        stay_on_top = self.controls.pin.isChecked()
        self.color_dialog = ColorDialog(self.current_theme(), self, stay_on_top)
        self.color_dialog.finished.connect(self.colors_finished)
        open_in_front(self.color_dialog, stay_on_top)

    def colors_finished(self, result):
        dialog, self.color_dialog = self.color_dialog, None
        if result == QtWidgets.QDialog.DialogCode.Accepted:
            self.custom_theme = dialog.theme()
            self.controls.theme.setCurrentText(CUSTOM_THEME)
            self.apply_theme()
        dialog.deleteLater()

    def toggle_auto_gain(self, auto):
        if auto:
            # Start from the current audio, not from wherever Auto left off last time.
            self.auto = AutoGain(self.controls.gain.value())
            self.auto_updated_at = None
            self.update_auto_gain()
        self.render()

    def change_fps(self, *_):
        self.timer.setInterval(self.controls.frame_interval_ms())
        self.render()

    def change_pin(self, enabled):
        # Changing window flags hides the window, so show it again if it was showing.
        visible = self.isVisible()
        self.setWindowFlag(QtCore.Qt.WindowType.WindowStaysOnTopHint, enabled)
        if visible:
            self.show()

    def change_mode(self, name):
        """Center the new mode where the old one was.

        Studio keeps its own size; Compact and Circular share theirs.
        """
        if self.mode_placed_geometry == self.geometry():
            center = self.mode_center
        else:
            # The client area's center, so a title bar added or removed by the new mode
            # doesn't shift the window.
            area = self.geometry()
            center = QtCore.QPointF(area.x() + area.width() / 2, area.y() + area.height() / 2)
        if self.active_mode == MODE_STUDIO:
            self.studio_geometry = self.saveGeometry()
        else:
            self.mode_geometries[self.active_mode] = self.saveGeometry()
            self.face_width = self.width()
        self.active_mode = name
        # First, so the frame sizes used to place the window below are this mode's own.
        self.chrome.apply_mode(name)
        studio = name == MODE_STUDIO
        circular = name == MODE_CIRCULAR
        self.clearMask()
        margin = self.chrome.studio_margin if studio else 0
        self.layout().setContentsMargins(margin, margin, margin, margin)
        self.header_widget.setVisible(studio)
        self.footer_widget.setVisible(studio)
        self.controls.setVisible(studio and self.controls_button.isChecked())
        self.plot_view.setVisible(not circular)
        self.round_view.setVisible(circular)
        self.plot_view.set_axes_visible(studio)
        if studio:
            # No fixed minimum: the layout then allows only sizes that fit the controls.
            self.setMinimumSize(0, 0)
        else:
            self.setMinimumSize(MIN_FACE_WIDTH, MIN_FACE_HEIGHT)
        # Apply that minimum now, so the geometry code below sees the final size limits.
        self.layout().invalidate()
        self.layout().activate()
        if studio:
            if self.studio_geometry is not None:
                self.restoreGeometry(self.studio_geometry)
        elif self.face_width is not None:
            self.resize(self.face_size(name, self.face_width))
        elif self.mode_geometries.get(name) is not None:
            self.restoreGeometry(self.mode_geometries[name])
        else:
            self.resize(self.face_size(name, DEFAULT_FACE_WIDTH))
        position = QtCore.QPoint(math.floor(center.x() - self.width() / 2 + 0.5),
                                 math.floor(center.y() - self.height() / 2 + 0.5))
        self.setGeometry(QtCore.QRect(self._on_screen(position), self.size()))
        self.update_mask()
        self.mode_center = center
        self.mode_placed_geometry = self.geometry()
        if self.chrome.native_title:
            # A window system tells the app its frame size a moment after showing the window.
            QtCore.QTimer.singleShot(FRAME_SETTLE_MS, self._fit_frame_on_screen)

    @staticmethod
    def face_size(mode, width):
        """Compact or Circular's size for a shared width, as in the right-click Size menu."""
        if mode == MODE_CIRCULAR:
            return QtCore.QSize(width, width)
        return QtCore.QSize(width, max(MIN_FACE_HEIGHT, width // 2))

    def _on_screen(self, position):
        """Keep the top-left corner where asked, shifting only to fit on screen.

        The window's frame (a native title bar and borders) has to stay on screen too, so
        the client area keeps clear of the screen edge by the frame's width.
        """
        middle = position + QtCore.QPoint(self.width() // 2, self.height() // 2)
        screen = QtGui.QGuiApplication.screenAt(middle) or self.screen()
        area = screen.availableGeometry()
        frame, client = self.frameGeometry(), self.geometry()
        x = max(area.left() + client.left() - frame.left(),
                min(position.x(), area.right() - (frame.right() - client.right())
                    - self.width() + 1))
        y = max(area.top() + client.top() - frame.top(),
                min(position.y(), area.bottom() - (frame.bottom() - client.bottom())
                    - self.height() + 1))
        return QtCore.QPoint(x, y)

    def _fit_frame_on_screen(self):
        """Nudge the window back if its frame ended up past a screen edge.

        The frame's size is known only after the window system has shown the window, which
        is after change_mode placed it.
        """
        if not self.isVisible() or self.isMinimized():
            return
        screen = self.screen()
        area = screen.availableGeometry()
        frame = self.frameGeometry()
        dx = (max(0, area.left() - frame.left()) or min(0, area.right() - frame.right()))
        dy = (max(0, area.top() - frame.top()) or min(0, area.bottom() - frame.bottom()))
        if dx or dy:
            self.move(self.pos() + QtCore.QPoint(dx, dy))

    def update_mask(self):
        if self.active_mode == MODE_CIRCULAR:
            self.setMask(QtGui.QRegion(self.rect(), QtGui.QRegion.RegionType.Ellipse))
        else:
            self.clearMask()

    def open_settings(self):
        self.controls_button.setChecked(True)
        self.controls.mode.setCurrentText(MODE_STUDIO)

    # Tray ------------------------------------------------------------------------------

    def hide_to_tray(self):
        if self.tray.isVisible():
            self.hide()
        else:
            self.showMinimized()

    def show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def tray_activated(self, reason):
        """A left-click toggles the scope between shown and hidden."""
        if reason != QtWidgets.QSystemTrayIcon.ActivationReason.Trigger:
            return
        # Windows can report a double-click as click, double-click, click, which would
        # toggle twice and undo itself. So a click that follows a toggle within the
        # system's double-click time is part of the same gesture and is ignored.
        now = time.monotonic()
        if now - self.tray_toggled_at < QtWidgets.QApplication.doubleClickInterval() / 1000:
            return
        self.tray_toggled_at = now
        if self.isVisible() and not self.isMinimized():
            self.hide_to_tray()
        else:
            self.show_from_tray()

    # Qt events -------------------------------------------------------------------------

    def paintEvent(self, event):
        self.chrome.paint()

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start()
        self.stats_timer.start()
        self.tick()  # Don't show a stale trace for up to a second at low frame rates.

    def hideEvent(self, event):
        """Also runs on minimize. Capture keeps running, so resuming is instant."""
        super().hideEvent(event)
        self.timer.stop()
        self.stats_timer.stop()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_mask()

    def contextMenuEvent(self, event):
        controls = self.controls
        menu = QtWidgets.QMenu(self)
        modes = menu.addMenu("Mode")
        for name in MODES:
            action = modes.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == self.active_mode)
            action.triggered.connect(lambda checked=False, n=name: controls.mode.setCurrentText(n))
        channels = menu.addMenu("Channel")
        for i in range(controls.channel.count()):
            text = controls.channel.itemText(i)
            action = channels.addAction(text)
            action.setCheckable(True)
            action.setChecked(text == controls.channel.currentText())
            action.triggered.connect(
                lambda checked=False, t=text: controls.channel.setCurrentText(t))
        rates = menu.addMenu("Refresh rate")
        for i in range(controls.fps.count()):
            text = controls.fps.itemText(i)
            action = rates.addAction(text)
            action.setCheckable(True)
            action.setChecked(text == controls.fps.currentText())
            action.triggered.connect(lambda checked=False, t=text: controls.fps.setCurrentText(t))
        themes = menu.addMenu("Colors")
        for name in PRESETS:
            themes.addAction(name).triggered.connect(
                lambda checked=False, n=name: controls.theme.setCurrentText(n))
        custom_action = themes.addAction("Custom colors…")
        for label, control in (("Auto gain", controls.auto_gain),
                               ("Stay on top", controls.pin), ("Freeze", self.freeze),
                               ("System stats", controls.show_stats)):
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(control.isChecked())
            action.toggled.connect(control.setChecked)
        if self.active_mode != MODE_STUDIO:
            sizes = menu.addMenu("Size")
            for label, width in (("Small", 180), ("Medium", 280), ("Large", 420)):
                sizes.addAction(label).triggered.connect(
                    lambda checked=False, w=width: self.resize(
                        w, w if self.active_mode == MODE_CIRCULAR else w // 2))
            menu.addAction("All settings (Studio)").triggered.connect(self.open_settings)
            hint = menu.addAction("Drag to move · Shift+drag to resize")
            hint.setEnabled(False)
        menu.addSeparator()
        menu.addAction("Close").triggered.connect(self.close)
        selected = menu.exec(event.globalPos())
        menu.deleteLater()
        if selected == custom_action:
            # Let the popup release its mouse grab before opening another window.
            QtCore.QTimer.singleShot(0, self.edit_colors)

    def mousePressEvent(self, event):
        self.chrome.mouse_press(event)

    def mouseMoveEvent(self, event):
        self.chrome.mouse_move(event)

    def mouseReleaseEvent(self, event):
        self.chrome.mouse_release(event)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.chrome.leave()

    def closeEvent(self, event):
        if self.shut_down:
            event.accept()
            return
        self.shut_down = True
        self.timer.stop()
        self.stats_timer.stop()
        try:
            if self.color_dialog is not None:
                self.color_dialog.reject()
            self.tray.hide()
            self._save_settings()
            self.capture.close()
        finally:
            # Always emit: the app quits on this signal, and without it the process
            # would keep running with no window or tray icon.
            event.accept()
            self.closed.emit()

    def _save_settings(self):
        if self.active_mode != MODE_STUDIO:
            self.mode_geometries[self.active_mode] = self.saveGeometry()
            self.face_width = self.width()
        if self.face_width is not None:
            self.settings.setValue("face_width", self.face_width)
        studio_geometry = (self.saveGeometry() if self.active_mode == MODE_STUDIO
                           else self.studio_geometry)
        self.settings.setValue("geometry", studio_geometry)
        for name, geometry in self.mode_geometries.items():
            if geometry is not None:
                self.settings.setValue(f"geometry_{name}", geometry)
        for i, color in enumerate(self.custom_theme[:3]):
            self.settings.setValue(f"color{i}", color)
        if self.custom_theme.outline:
            self.settings.setValue("color3", self.custom_theme.outline)
        else:
            self.settings.remove("color3")
        self.controls.save(self.settings)
        self.settings.sync()  # The process exits right after this.
