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
    def test_changing_mode_keeps_the_center(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.resize(300, 300)
        # Centered on the 800 x 800 test screen, so even Studio fits without shifting.
        widget.move(250, 250)
        center = widget.geometry().center()
        for mode in ("Compact", "Circular", "Studio", "Compact"):
            widget.controls.mode.setCurrentText(mode)
            self.assertLessEqual(
                (widget.geometry().center() - center).manhattanLength(), 2, mode)

    def test_switching_modes_back_and_forth_does_not_drift(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        # An odd size difference would round the same way each time and creep.
        widget.resize(281, 281)
        widget.controls.mode.setCurrentText("Studio")
        widget.move(30, 250)
        studio_position = widget.pos()
        for _ in range(5):
            widget.controls.mode.setCurrentText("Circular")
            widget.controls.mode.setCurrentText("Studio")
        self.assertEqual(widget.pos(), studio_position)

    def test_moving_between_changes_centers_on_the_new_spot(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.move(400, 300)
        center = widget.geometry().center()
        widget.controls.mode.setCurrentText("Compact")
        self.assertLessEqual((widget.geometry().center() - center).manhattanLength(), 2)

    def test_a_larger_mode_shifts_only_enough_to_stay_on_screen(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        area = widget.screen().availableGeometry()
        widget.move(area.right() - widget.width() + 1, area.top() + 20)
        widget.controls.mode.setCurrentText("Studio")
        # Centered, the taller and wider Studio would poke past the right and top edges.
        self.assertEqual(widget.frameGeometry().right(), area.right())
        self.assertEqual(widget.y(), area.top())

    def test_position_is_restored_in_any_mode(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.move(140, 110)
        widget.close()
        restored = self.make_window()
        self.assertEqual(restored.active_mode, "Circular")
        self.assertEqual(restored.pos(), QtCore.QPoint(140, 110))


class SharedFaceSizeTests(WindowTestCase):
    def size_in(self, widget, mode):
        widget.controls.mode.setCurrentText(mode)
        return widget.size()

    def test_circular_size_carries_over_to_compact_and_back(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.resize(420, 420)
        self.assertEqual(self.size_in(widget, "Compact"), QtCore.QSize(420, 210))
        widget.resize(180, 100)
        self.assertEqual(self.size_in(widget, "Circular"), QtCore.QSize(180, 180))

    def test_compact_never_goes_below_its_minimum_height(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.resize(170, 170)
        self.assertEqual(self.size_in(widget, "Compact"), QtCore.QSize(170, 100))

    def test_a_custom_compact_height_is_not_kept(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        widget.resize(400, 300)
        self.size_in(widget, "Circular")
        self.assertEqual(self.size_in(widget, "Compact"), QtCore.QSize(400, 200))

    def test_the_shared_size_survives_a_trip_through_studio(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.resize(420, 420)
        studio = self.size_in(widget, "Studio")
        self.assertNotEqual(studio, QtCore.QSize(420, 420))
        self.assertEqual(self.size_in(widget, "Compact"), QtCore.QSize(420, 210))

    def test_studio_keeps_its_own_size(self):
        widget = self.make_window()
        widget.resize(700, 320)
        self.size_in(widget, "Circular")
        widget.resize(200, 200)
        self.assertEqual(self.size_in(widget, "Studio"), QtCore.QSize(700, 320))

    def test_the_shared_size_is_remembered_after_restarting(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.resize(420, 420)
        widget.controls.mode.setCurrentText("Studio")
        widget.close()
        restored = self.make_window()
        self.assertEqual(self.size_in(restored, "Compact"), QtCore.QSize(420, 210))

    def test_first_use_starts_at_medium(self):
        widget = self.make_window()
        self.assertEqual(self.size_in(widget, "Compact"), QtCore.QSize(280, 140))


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


def mouse_event(kind, position, button=QtCore.Qt.MouseButton.NoButton):
    point = QtCore.QPointF(position)
    return QtGui.QMouseEvent(kind, point, point, button, button,
                             QtCore.Qt.KeyboardModifier.NoModifier)


class StudioResizeTests(WindowTestCase):
    Edge = QtCore.Qt.Edge
    Cursor = QtCore.Qt.CursorShape

    def hover(self, widget, x, y):
        widget.mouseMoveEvent(mouse_event(QtCore.QEvent.Type.MouseMove, QtCore.QPoint(x, y)))
        return widget.cursor().shape()

    def test_every_edge_and_corner_shows_its_resize_cursor(self):
        widget = self.make_window()
        right, bottom = widget.width() - 1, widget.height() - 1
        middle_x, middle_y = widget.width() // 2, widget.height() // 2
        for (x, y), cursor in (
                ((0, middle_y), self.Cursor.SizeHorCursor),
                ((right, middle_y), self.Cursor.SizeHorCursor),
                ((middle_x, 0), self.Cursor.SizeVerCursor),
                ((middle_x, bottom), self.Cursor.SizeVerCursor),
                ((0, 0), self.Cursor.SizeFDiagCursor),
                ((right, bottom), self.Cursor.SizeFDiagCursor),
                ((right, 0), self.Cursor.SizeBDiagCursor),
                ((0, bottom), self.Cursor.SizeBDiagCursor),
                # Along an edge but close to a corner still grabs the corner.
                ((right - 10, bottom), self.Cursor.SizeFDiagCursor)):
            self.assertEqual(self.hover(widget, x, y), cursor, (x, y))

    def test_moving_off_the_border_restores_the_normal_cursor(self):
        widget = self.make_window()
        self.hover(widget, 0, widget.height() // 2)
        self.assertEqual(self.hover(widget, 7, widget.height() // 2), self.Cursor.ArrowCursor)
        self.hover(widget, 0, widget.height() // 2)
        widget.leaveEvent(QtCore.QEvent(QtCore.QEvent.Type.Leave))
        self.assertEqual(widget.cursor().shape(), self.Cursor.ArrowCursor)

    def test_controls_do_not_inherit_a_resize_cursor(self):
        widget = self.make_window()
        self.hover(widget, 0, widget.height() // 2)
        self.assertEqual(widget.controls.cursor().shape(), self.Cursor.ArrowCursor)

    def test_pressing_the_border_starts_a_system_resize(self):
        widget = self.make_window()
        corner = QtCore.QPoint(widget.width() - 1, widget.height() - 1)
        with patch.object(QtGui.QWindow, "startSystemResize", return_value=True) as resize:
            widget.mousePressEvent(mouse_event(QtCore.QEvent.Type.MouseButtonPress, corner,
                                               QtCore.Qt.MouseButton.LeftButton))
        resize.assert_called_once_with(self.Edge.RightEdge | self.Edge.BottomEdge)
        self.assertIsNone(widget.drag_origin)

    def test_title_strip_still_drags_below_the_top_border(self):
        widget = self.make_window()
        with patch.object(QtGui.QWindow, "startSystemResize") as resize:
            widget.mousePressEvent(mouse_event(
                QtCore.QEvent.Type.MouseButtonPress, QtCore.QPoint(100, 20),
                QtCore.Qt.MouseButton.LeftButton))
        resize.assert_not_called()
        self.assertIsNotNone(widget.drag_origin)

    def test_only_studio_has_a_resize_border(self):
        widget = self.make_window()
        for mode in ("Compact", "Circular"):
            widget.controls.mode.setCurrentText(mode)
            self.assertFalse(widget.resize_edges(QtCore.QPoint(0, 0)), mode)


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
