"""The Studio mode's settings panel, and the saved settings behind it."""
from PySide6 import QtWidgets

from ..themes import CUSTOM_THEME, DEFAULT_THEME, PRESETS

MODE_STUDIO = "Studio"
MODE_COMPACT = "Compact"
MODE_CIRCULAR = "Circular"
MODES = (MODE_STUDIO, MODE_COMPACT, MODE_CIRCULAR)
FRAME_RATES = (1, 5, 10, 20, 30, 60)
CHANNELS = ("Left", "Right", "Mix", "Stereo")


class ControlsPanel(QtWidgets.QWidget):
    """Holds the controls; the window connects them to behavior.

    The mode is the exception to loading saved values here: it changes the window's
    geometry, so the window applies it once it's ready.
    """

    def __init__(self, settings):
        super().__init__()
        grid = QtWidgets.QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)

        self.device = QtWidgets.QComboBox()
        self.refresh = QtWidgets.QPushButton("Refresh outputs")
        grid.addWidget(self.device, 0, 0, 1, 5)
        grid.addWidget(self.refresh, 0, 5)

        self.zoom = QtWidgets.QDoubleSpinBox()
        self.zoom.setRange(0.5, 50)
        self.zoom.setDecimals(2)
        self.zoom.setSuffix(" ms")
        self.zoom.setValue(float(settings.value("zoom", 5)))
        self.zoom.setToolTip("Visible duration; mouse wheel over graph also adjusts zoom")
        self.gain = QtWidgets.QDoubleSpinBox()
        self.gain.setRange(0.1, 100)
        self.gain.setSuffix(" × gain")
        self.gain.setValue(float(settings.value("gain", 1)))
        self.gain.setToolTip("Vertical zoom only; does not change playback volume. "
                             "The amplitude axis always shows the true signal level.")
        self.channel = QtWidgets.QComboBox()
        self.channel.addItems(CHANNELS)
        self.channel.setCurrentText(settings.value("channel", "Stereo"))
        self.trigger = QtWidgets.QCheckBox("Trigger")
        self.trigger.setChecked(settings.value("trigger", True, type=bool))
        self.theme = QtWidgets.QComboBox()
        self.theme.addItems([*PRESETS, CUSTOM_THEME])
        self.theme.setCurrentText(settings.value("theme", DEFAULT_THEME))
        self.colors = QtWidgets.QPushButton("Colors…")
        for column, widget in enumerate([self.zoom, self.gain, self.channel,
                                         self.trigger, self.theme, self.colors]):
            grid.addWidget(widget, 1, column)

        self.mode = QtWidgets.QComboBox()
        self.mode.addItems(MODES)
        self.fps = QtWidgets.QComboBox()
        self.fps.addItems([f"{rate} FPS" for rate in FRAME_RATES])
        self.fps.setCurrentText(settings.value("fps", "1 FPS"))
        self.pin = QtWidgets.QCheckBox("Stay on top")
        self.pin.setChecked(settings.value("pin", True, type=bool))
        grid.addWidget(self.mode, 2, 0, 1, 2)
        grid.addWidget(self.fps, 2, 2, 1, 2)
        grid.addWidget(self.pin, 2, 4, 1, 2)

        self.show_stats = QtWidgets.QCheckBox("System stats (2 s)")
        self.show_stats.setChecked(settings.value("show_stats", True, type=bool))
        grid.addWidget(self.show_stats, 3, 0, 1, 6)

    def frame_interval_ms(self):
        return round(1000 / int(self.fps.currentText().split()[0]))

    def save(self, settings):
        for key, value in {
            "zoom": self.zoom.value(),
            "gain": self.gain.value(),
            "channel": self.channel.currentText(),
            "trigger": self.trigger.isChecked(),
            "theme": self.theme.currentText(),
            "mode": self.mode.currentText(),
            "fps": self.fps.currentText(),
            "pin": self.pin.isChecked(),
            "show_stats": self.show_stats.isChecked(),
            "device": (self.device.currentData() or {}).get("name", ""),
        }.items():
            settings.setValue(key, value)
