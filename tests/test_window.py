"""Offscreen GUI checks with synthetic audio; no Windows driver required."""
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

from scopesonic.themes import Theme
from scopesonic.ui.main_window import ScopeWindow
from tests.fakes import FakeCapture


class WindowTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings = QtCore.QSettings(directory.name + "/settings.ini",
                                         QtCore.QSettings.Format.IniFormat)

    def make_window(self, slot=0, show=True):
        window = ScopeWindow(FakeCapture(), self.settings, slot)
        self.addCleanup(window.close)
        if show:
            window.show()
        return window


class ModeAndSettingsTests(WindowTestCase):
    def test_modes_live_rate_freeze_and_settings(self):
        widget = self.make_window()
        controls = widget.controls
        self.assertTrue(widget.windowFlags() & QtCore.Qt.WindowType.Tool)
        widget.hide()
        widget.show_from_tray()
        self.assertTrue(widget.isVisible())
        controls.fps.setCurrentText("60 FPS")
        self.assertEqual(widget.timer.interval(), 17)
        self.assertEqual(widget.stats_timer.interval(), 2000)
        with patch.object(widget.stats_sampler, "sample",
                          return_value=("CPU 12% · RAM 48%", "↓ 2M/s  ↑ 3K/s")):
            widget.tick_stats()
        self.assertIn("CPU 12%", widget.plot_view.stats_label.text())
        controls.zoom.setValue(50)
        widget.tick()
        self.assertEqual(len(widget.round_view.values), 2400)
        held = widget.held
        widget.freeze.setChecked(True)
        widget.tick()
        self.assertIs(widget.held, held)
        controls.pin.setChecked(False)
        self.assertFalse(widget.windowFlags() & QtCore.Qt.WindowType.WindowStaysOnTopHint)
        for name in ("Compact", "Circular", "Studio", "Circular"):
            controls.mode.setCurrentText(name)
            self.app.processEvents()
            self.assertFalse(widget.grab().isNull())
            self.assertEqual(widget.round_view.isVisible(), name == "Circular")
        widget.resize(320, 320)
        controls.mode.setCurrentText("Studio")
        controls.mode.setCurrentText("Circular")
        self.assertEqual(widget.size(), QtCore.QSize(320, 320))
        controls.show_stats.setChecked(False)
        widget.close()

        restored = self.make_window()
        self.assertEqual(restored.active_mode, "Circular")
        self.assertEqual(restored.size(), QtCore.QSize(320, 320))
        self.assertEqual(restored.controls.fps.currentText(), "60 FPS")
        self.assertFalse(restored.controls.pin.isChecked())
        self.assertFalse(restored.controls.show_stats.isChecked())

    def test_new_instance_does_not_open_on_top_of_the_first(self):
        first = self.make_window(slot=0)
        second = self.make_window(slot=1)
        self.assertNotEqual(first.pos(), second.pos())
        self.assertEqual(first.windowTitle(), "scopesonic")
        self.assertEqual(second.windowTitle(), "scopesonic #2")

    def test_close_signals_once(self):
        widget = self.make_window()
        emitted = []
        widget.closed.connect(lambda: emitted.append(True))
        widget.close()
        widget.close()
        self.assertEqual(len(emitted), 1)


class PositionTests(WindowTestCase):
    def test_changing_mode_keeps_the_position_and_each_modes_size(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        widget.resize(400, 200)
        widget.controls.mode.setCurrentText("Circular")
        widget.resize(300, 300)
        widget.move(30, 90)
        for mode, size in (("Compact", (400, 200)), ("Circular", (300, 300)),
                           ("Studio", None), ("Compact", (400, 200))):
            widget.controls.mode.setCurrentText(mode)
            self.assertEqual(widget.pos(), QtCore.QPoint(30, 90), mode)
            if size:
                self.assertEqual(widget.size(), QtCore.QSize(*size), mode)

    def test_a_larger_mode_shifts_only_enough_to_stay_on_screen(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        area = widget.screen().availableGeometry()
        widget.move(area.right() - widget.width() + 1, 20)
        widget.controls.mode.setCurrentText("Studio")
        self.assertEqual(widget.frameGeometry().right(), area.right())
        self.assertEqual(widget.y(), 20)

    def test_position_is_restored_in_any_mode(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.move(140, 110)
        widget.close()
        restored = self.make_window()
        self.assertEqual(restored.active_mode, "Circular")
        self.assertEqual(restored.pos(), QtCore.QPoint(140, 110))


class ControlsFitTests(WindowTestCase):
    def assert_controls_fit(self, widget):
        self.app.processEvents()
        panel = widget.controls
        for control in panel.findChildren(QtWidgets.QAbstractButton):
            self.assertGreaterEqual(control.width(), control.sizeHint().width(), control.text())
        for control in (panel.zoom, panel.gain, panel.theme, panel.channel):
            self.assertGreaterEqual(control.width(), control.sizeHint().width())

    def test_studio_cannot_shrink_enough_to_cut_off_controls(self):
        widget = self.make_window()
        widget.resize(100, 100)
        self.assert_controls_fit(widget)

    def test_controls_fit_after_returning_from_a_small_mode(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        widget.resize(160, 100)
        widget.controls.mode.setCurrentText("Studio")
        widget.resize(100, 100)
        self.assert_controls_fit(widget)

    def test_hiding_the_controls_lets_studio_get_smaller(self):
        widget = self.make_window()
        widget.resize(100, 100)
        self.app.processEvents()
        with_controls = widget.size()
        widget.controls_button.setChecked(False)
        self.app.processEvents()
        widget.resize(100, 100)
        self.app.processEvents()
        self.assertLess(widget.width(), with_controls.width())
        self.assertLess(widget.height(), with_controls.height())

    def test_small_modes_can_still_shrink(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        widget.resize(160, 100)
        self.assertEqual(widget.size(), QtCore.QSize(160, 100))


class ChannelColorTests(WindowTestCase):
    def pen_color(self, widget, index):
        return widget.plot_view.curves[index].opts["pen"].color().name()

    def test_each_channel_uses_its_own_color_in_every_view(self):
        widget = self.make_window()
        widget.controls.theme.setCurrentText("Ice")
        theme = widget.current_theme()
        for channel, color in (("Left", theme.left), ("Right", theme.right), ("Mix", theme.mix)):
            widget.controls.channel.setCurrentText(channel)
            widget.tick()
            self.assertEqual(self.pen_color(widget, 0), color, channel)
            self.assertEqual(widget.round_view.trace_colors, (color,), channel)
        widget.controls.channel.setCurrentText("Stereo")
        self.assertEqual(self.pen_color(widget, 0), theme.left)
        self.assertEqual(self.pen_color(widget, 1), theme.right)
        self.assertEqual(widget.round_view.trace_colors, (theme.left, theme.right))

    def test_custom_colors_follow_the_channel_too(self):
        widget = self.make_window()
        widget.custom_theme = Theme("#000000", "#ff0000", "#0000ff")
        widget.controls.theme.setCurrentText("Custom")
        widget.controls.channel.setCurrentText("Right")
        self.assertEqual(self.pen_color(widget, 0), "#0000ff")
        widget.controls.channel.setCurrentText("Mix")
        self.assertEqual(self.pen_color(widget, 0), "#7f007f")

    def test_every_channel_paints_in_the_circular_view(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        for channel in ("Left", "Right", "Mix", "Stereo"):
            widget.controls.channel.setCurrentText(channel)
            widget.tick()
            self.assertFalse(widget.grab().isNull())


class AxisTests(WindowTestCase):
    def setUp(self):
        super().setUp()
        pg.setConfigOptions(antialias=True)

    def test_time_axis_stays_in_milliseconds_at_short_windows(self):
        widget = self.make_window()
        axis = widget.plot_view.getAxis("bottom")
        for window_ms in (0.5, 0.9, 1, 5, 50):
            widget.controls.zoom.setValue(window_ms)
            self.app.processEvents()
            self.assertIn("Time (ms)", axis.labelString())
            self.assertEqual(axis.autoSIPrefixScale, 1)

    def test_gain_zooms_the_axis_and_leaves_values_true(self):
        widget = self.make_window()
        widget.controls.gain.setValue(4)
        widget.tick()
        _, plotted = widget.plot_view.curves[0].getData()
        self.assertAlmostEqual(float(np.max(np.abs(plotted))), 1.0, places=2)
        y_range = widget.plot_view.getPlotItem().getViewBox().viewRange()[1]
        np.testing.assert_allclose(y_range, [-0.25, 0.25])

    def test_gain_still_magnifies_the_circular_face(self):
        widget = self.make_window()
        widget.controls.gain.setValue(4)
        widget.tick()
        self.assertAlmostEqual(float(np.max(np.abs(widget.round_view.values))), 4.0, places=1)


class HiddenWindowTests(WindowTestCase):
    def test_hiding_stops_rendering_and_showing_resumes(self):
        widget = self.make_window()
        self.assertTrue(widget.timer.isActive())
        self.assertTrue(widget.stats_timer.isActive())
        widget.hide()
        self.assertFalse(widget.timer.isActive())
        self.assertFalse(widget.stats_timer.isActive())
        reads = widget.capture.read_count
        with patch.object(widget.plot_view, "set_trace") as set_trace:
            deadline = QtCore.QDeadlineTimer(150)
            while not deadline.hasExpired():
                self.app.processEvents()
            set_trace.assert_not_called()
        self.assertEqual(widget.capture.read_count, reads)
        widget.show_from_tray()
        self.assertTrue(widget.timer.isActive())
        self.assertTrue(widget.stats_timer.isActive())
        self.assertGreater(widget.capture.read_count, reads)

    def test_settings_changes_while_hidden_do_not_restart_rendering(self):
        widget = self.make_window()
        widget.hide()
        widget.controls.fps.setCurrentText("60 FPS")
        widget.controls.pin.setChecked(False)
        self.assertFalse(widget.timer.isActive())
        self.assertFalse(widget.isVisible())


class ColorTests(WindowTestCase):
    def test_color_windows_match_the_stay_on_top_setting(self):
        on_top = QtCore.Qt.WindowType.WindowStaysOnTopHint
        for pinned in (True, False):
            widget = self.make_window()
            widget.controls.pin.setChecked(pinned)
            widget.edit_colors()
            dialog = widget.color_dialog
            self.assertEqual(bool(dialog.windowFlags() & on_top), pinned)
            self.assertTrue(dialog.isVisible())
            dialog.choose(0)
            self.assertEqual(bool(dialog.picker.windowFlags() & on_top), pinned)
            self.assertTrue(dialog.picker.isVisible())
            dialog.picker.reject()
            dialog.reject()

    def test_context_colors_accept_cancel_and_reopen_in_all_modes(self):
        class CustomMenu(QtWidgets.QMenu):
            def exec(self, position):
                colors_menu = next(a.menu() for a in self.actions() if a.text() == "Colors")
                return next(a for a in colors_menu.actions() if a.text() == "Custom colors…")

        widget = self.make_window()
        for mode in ("Studio", "Compact", "Circular"):
            widget.controls.mode.setCurrentText(mode)
            event = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                            QtCore.QPoint(20, 20), QtCore.QPoint(20, 20))
            with patch.object(QtWidgets, "QMenu", CustomMenu):
                widget.contextMenuEvent(event)
            self.assertIsNone(widget.color_dialog)
            self.app.processEvents()
            dialog = widget.color_dialog
            self.assertIsNotNone(dialog)
            dialog.choose(0)
            picker = dialog.picker
            self.assertTrue(picker.testOption(
                QtWidgets.QColorDialog.ColorDialogOption.DontUseNativeDialog))
            picker.setCurrentColor(QtGui.QColor("#123456"))
            picker.accept()
            dialog.accept()
            self.assertEqual(widget.custom_theme.background, "#123456")
            self.assertIsNone(widget.color_dialog)
            widget.edit_colors()
            dialog = widget.color_dialog
            dialog.choose(1)
            dialog.picker.reject()
            self.assertIsNone(dialog.picker)
            dialog.set_color(0, QtGui.QColor("#abcdef"))
            dialog.reject()
            self.assertEqual(widget.custom_theme.background, "#123456")
            widget.tick()


if __name__ == "__main__":
    unittest.main()
