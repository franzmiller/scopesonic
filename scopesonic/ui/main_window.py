"""The widget's window: connects capture, controls and the scope faces."""
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from .. import APP_NAME
from ..signal_processing import snapshot
from ..system_stats import SystemStats
from ..themes import CUSTOM_THEME, DEFAULT_THEME, PRESETS, Theme
from .color_dialog import ColorDialog, open_in_front
from .controls import MODE_CIRCULAR, MODE_COMPACT, MODE_STUDIO, MODES, ControlsPanel
from .gestures import MIN_FACE_HEIGHT, MIN_FACE_WIDTH, FaceGestures
from .plot_view import PlotView
from .round_view import RoundView

STATS_INTERVAL_MS = 2000
TITLE_STRIP_HEIGHT = 48
NEW_INSTANCE_OFFSET = 40
STYLE_SHEET = """
    QWidget { background: #101721; color: #dce8f5; font-size: 12px; }
    QComboBox, QPushButton, QDoubleSpinBox { background: #202d3d;
        border: 1px solid #35465c; border-radius: 4px; padding: 4px; }
    QPushButton:checked { background: #395375; }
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
        self.drag_origin = None
        self.shut_down = False
        self.active_mode = MODE_STUDIO
        self.studio_geometry = None
        self.mode_geometries = {
            name: settings.value(f"geometry_{name}") for name in (MODE_COMPACT, MODE_CIRCULAR)
        }
        self.custom_theme = Theme(*(settings.value(f"color{i}", color)
                                    for i, color in enumerate(PRESETS[DEFAULT_THEME])))

        self.setWindowTitle(self.title)
        self.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint |
                            QtCore.Qt.WindowType.Tool |
                            QtCore.Qt.WindowType.WindowStaysOnTopHint)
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
        self._header_button("—", header).clicked.connect(self.hide_to_tray)
        self._header_button("×", header).clicked.connect(self.close)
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
        self.status = QtWidgets.QLabel("Select a Windows playback output")
        footer.addWidget(self.status, 1)
        footer.addWidget(QtWidgets.QSizeGrip(self))
        layout.addWidget(self.footer_widget)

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
        self.tray.setToolTip(f"{self.title} — double-click to show")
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
        if self.capture.stream is None:
            return
        audio = self.capture.read()
        self.held = audio
        self.render()
        if not len(audio):
            self.status.setText("No audio frames · play Windows audio, or reselect the output")
        else:
            peak = float(np.max(np.abs(audio)))
            db = 20 * np.log10(max(peak, 1e-8))
            self.status.setText(f"{self.capture.rate:,} Hz · peak {db:.1f} dBFS · "
                                f"{self.controls.fps.currentText()} · wheel = time zoom")

    def render(self, *_):
        controls = self.controls
        window_ms = controls.zoom.value()
        gain = controls.gain.value()
        x, values = snapshot(self.held, self.capture.rate, window_ms,
                             controls.channel.currentText(), controls.trigger.isChecked())
        self.plot_view.set_trace(x, values, window_ms, gain)
        self.round_view.set_trace(values * gain,
                                  f"{window_ms:g} ms · {controls.fps.currentText()}")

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
        preferred = previous["name"] if previous else self.settings.value("device", "")
        combo.blockSignals(True)
        combo.clear()
        try:
            devices = self.capture.devices()
            default = self.capture.default_index()
            selected = 0
            for i, device in enumerate(devices):
                combo.addItem(device["name"], device)
                if int(device["index"]) == default:
                    selected = i
            for i, device in enumerate(devices):
                if device["name"] == preferred:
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
        device = self.controls.device.currentData()
        if device is None:
            self.capture.stop()
            self.status.setText("No loopback outputs found. Enable a Windows playback device.")
            return
        try:
            self.capture.start(device)
            self.status.setText("Listening to Windows output · ASIO-only audio may bypass this")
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
        """Each mode remembers its size, but the window stays where it is."""
        position = self.pos()
        if self.active_mode == MODE_STUDIO:
            self.studio_geometry = self.saveGeometry()
        else:
            self.mode_geometries[self.active_mode] = self.saveGeometry()
        self.active_mode = name
        studio = name == MODE_STUDIO
        circular = name == MODE_CIRCULAR
        self.clearMask()
        self.layout().setContentsMargins(*((9, 9, 9, 9) if studio else (0, 0, 0, 0)))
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
        if studio and self.studio_geometry is not None:
            self.restoreGeometry(self.studio_geometry)
        elif circular:
            self.resize(280, 280)
        elif not studio:
            self.resize(360, 160)
        if not studio and self.mode_geometries.get(name) is not None:
            self.restoreGeometry(self.mode_geometries[name])
        self.move(self._on_screen(position))
        self.update_mask()

    def _on_screen(self, position):
        """Keep the top-left corner where asked, shifting only to fit on screen."""
        screen = QtGui.QGuiApplication.screenAt(position) or self.screen()
        area = screen.availableGeometry()
        x = max(area.left(), min(position.x(), area.right() - self.width() + 1))
        y = max(area.top(), min(position.y(), area.bottom() - self.height() + 1))
        return QtCore.QPoint(x, y)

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
        if reason == QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_from_tray()

    # Qt events -------------------------------------------------------------------------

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
        for label, control in (("Stay on top", controls.pin), ("Freeze", self.freeze),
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
        """Drag the Studio mode by its title strip; other modes use FaceGestures."""
        if (event.button() == QtCore.Qt.MouseButton.LeftButton
                and event.position().y() < TITLE_STRIP_HEIGHT):
            self.drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.drag_origin is not None:
            self.move(event.globalPosition().toPoint() - self.drag_origin)

    def mouseReleaseEvent(self, event):
        self.drag_origin = None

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
        studio_geometry = (self.saveGeometry() if self.active_mode == MODE_STUDIO
                           else self.studio_geometry)
        self.settings.setValue("geometry", studio_geometry)
        for name, geometry in self.mode_geometries.items():
            if geometry is not None:
                self.settings.setValue(f"geometry_{name}", geometry)
        for i, color in enumerate(self.custom_theme):
            self.settings.setValue(f"color{i}", color)
        self.controls.save(self.settings)
        self.settings.sync()  # The process exits right after this.
