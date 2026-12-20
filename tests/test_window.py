"""Offscreen GUI checks with synthetic audio; no Windows driver required."""
import math
import re
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

from scopesonic.themes import PRESETS, Theme
from scopesonic.ui.chrome import (
    MIN_FACE_HEIGHT,
    MIN_FACE_WIDTH,
    FramelessChrome,
    NativeChrome,
    default_chrome,
)
from scopesonic.ui.color_dialog import ColorDialog
from scopesonic.ui.icon import SIZES
from scopesonic.ui.main_window import ScopeWindow
from scopesonic.ui.round_view import RoundView
from tests.fakes import FakeCapture


class WindowTestCase(unittest.TestCase):
    # The frame under test. Tests run against the frameless one unless a class says
    # otherwise, so they behave the same on every platform.
    chrome_class = FramelessChrome

    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        chrome = patch("scopesonic.ui.main_window.default_chrome",
                       lambda window: self.chrome_class(window))
        chrome.start()
        self.addCleanup(chrome.stop)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings = QtCore.QSettings(directory.name + "/settings.ini",
                                         QtCore.QSettings.Format.IniFormat)

    def dispose(self, window):
        """Close a window and delete it now, rather than whenever it is garbage collected.

        A closed window still has queued events (pyqtgraph's graphics scene posts some),
        and deleting it later, in the middle of another test's processEvents(), can crash.
        """
        window.close()
        window.deleteLater()
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)

    def make_window(self, slot=0, show=True):
        window = ScopeWindow(FakeCapture(), self.settings, slot)
        self.addCleanup(self.dispose, window)
        if show:
            window.show()
        return window


class TranslucentWindowTests(WindowTestCase):
    """Linux asks for an alpha channel so Marco draws no square shadow around Circular."""

    TRANSLUCENT = QtCore.Qt.WidgetAttribute.WA_TranslucentBackground

    def make_with(self, translucent):
        with patch.object(FramelessChrome, "translucent", translucent):
            return self.make_window(show=False)

    def test_translucent_only_where_the_platform_asks_for_it(self):
        self.assertTrue(self.make_with(True).testAttribute(self.TRANSLUCENT))
        self.assertFalse(self.make_with(False).testAttribute(self.TRANSLUCENT))

    def test_circular_leaves_its_corners_transparent_and_draws_the_face(self):
        widget = self.make_with(True)
        widget.show()
        widget.controls.mode.setCurrentText("Circular")
        self.app.processEvents()
        image = widget.grab().toImage()
        last_x, last_y = image.width() - 1, image.height() - 1
        for x, y in ((0, 0), (last_x, 0), (0, last_y), (last_x, last_y), (4, 4)):
            self.assertEqual(image.pixelColor(x, y).alpha(), 0, (x, y))
        self.assertEqual(image.pixelColor(last_x // 2, last_y // 2).alpha(), 255)

    def test_translucent_window_still_paints_its_whole_background_outside_circular(self):
        widget = self.make_with(True)
        widget.show()
        for name in ("Studio", "Compact"):
            widget.controls.mode.setCurrentText(name)
            self.app.processEvents()
            image = widget.grab().toImage()
            last_x, last_y = image.width() - 1, image.height() - 1
            for x, y in ((0, 0), (last_x, 0), (0, last_y), (last_x, last_y),
                         (last_x // 2, 4)):
                self.assertEqual(image.pixelColor(x, y).alpha(), 255, (name, x, y))


class AxesStayHiddenTests(WindowTestCase):
    """Compact has no axes; changing the axis titles (channel, Auto) must not bring them back."""

    def axes_visible(self, widget):
        item = widget.plot_view.getPlotItem()
        return {name: item.getAxis(name).isVisible() for name in ("left", "bottom")}

    def test_compact_keeps_its_axes_hidden_through_channel_and_auto_changes(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        self.assertEqual(self.axes_visible(widget), {"left": False, "bottom": False})
        controls = widget.controls
        for change in (lambda: controls.channel.setCurrentText("XY"),
                       lambda: controls.channel.setCurrentText("Left"),
                       lambda: controls.channel.setCurrentText("Stereo"),
                       lambda: controls.auto_gain.setChecked(False),
                       lambda: controls.auto_gain.setChecked(True),
                       lambda: controls.channel.setCurrentText("XY"),
                       lambda: controls.auto_gain.setChecked(False)):
            change()
            self.assertEqual(self.axes_visible(widget), {"left": False, "bottom": False})

    def test_studio_keeps_its_axes_and_gets_the_new_titles(self):
        widget = self.make_window()
        controls = widget.controls
        for change in (lambda: controls.channel.setCurrentText("XY"),
                       lambda: controls.auto_gain.setChecked(False),
                       lambda: controls.channel.setCurrentText("Stereo")):
            change()
            self.assertEqual(self.axes_visible(widget), {"left": True, "bottom": True})

    def test_axes_hidden_in_compact_come_back_in_studio_with_current_titles(self):
        widget = self.make_window()
        controls = widget.controls
        controls.mode.setCurrentText("Compact")
        controls.channel.setCurrentText("XY")
        controls.auto_gain.setChecked(False)
        controls.mode.setCurrentText("Studio")
        self.assertEqual(self.axes_visible(widget), {"left": True, "bottom": True})
        item = widget.plot_view.getPlotItem()
        self.assertIn("Right (FS)", item.getAxis("left").labelString())
        self.assertIn("Left (FS)", item.getAxis("bottom").labelString())


class AutoAxisTitleTests(WindowTestCase):
    """The amplitude axis says so when Auto gain is what sets its range."""

    def titles(self, widget):
        view = widget.plot_view

        def text(axis):  # labelString wraps the text in a styled span.
            return re.sub(r"<[^>]*>", "", view.getAxis(axis).labelString()).strip()
        return text("bottom"), text("left")

    def test_titles_follow_the_auto_checkbox_in_both_views(self):
        widget = self.make_window()
        controls = widget.controls
        controls.channel.setCurrentText("Stereo")
        controls.auto_gain.setChecked(True)
        self.assertEqual(self.titles(widget), ("Time (ms)", "Amp (FS, auto)"))
        controls.auto_gain.setChecked(False)
        self.assertEqual(self.titles(widget), ("Time (ms)", "Amplitude (FS)"))
        controls.channel.setCurrentText("XY")
        self.assertEqual(self.titles(widget), ("Left (FS)", "Right (FS)"))
        controls.auto_gain.setChecked(True)
        self.assertEqual(self.titles(widget), ("Left (FS, auto)", "Right (FS, auto)"))
        controls.channel.setCurrentText("Stereo")
        self.assertEqual(self.titles(widget), ("Time (ms)", "Amp (FS, auto)"))

    def test_auto_gain_tooltip_says_the_axis_labels_change(self):
        tip = self.make_window().controls.auto_gain.toolTip()
        self.assertTrue(tip.startswith("Auto-gain."))
        self.assertIn("axis labels change", tip)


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
        self.app.processEvents()  # A native frame's size is only up to date after this.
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
        self.assertIsNone(widget.chrome.drag_origin)

    def test_title_strip_still_drags_below_the_top_border(self):
        widget = self.make_window()
        with patch.object(QtGui.QWindow, "startSystemResize") as resize:
            widget.mousePressEvent(mouse_event(
                QtCore.QEvent.Type.MouseButtonPress, QtCore.QPoint(100, 20),
                QtCore.Qt.MouseButton.LeftButton))
        resize.assert_not_called()
        self.assertIsNotNone(widget.chrome.drag_origin)

    def test_only_studio_has_a_resize_border(self):
        widget = self.make_window()
        for mode in ("Compact", "Circular"):
            widget.controls.mode.setCurrentText(mode)
            self.assertFalse(widget.chrome.resize_edges(QtCore.QPoint(0, 0)), mode)


class ChromeSeamTests(WindowTestCase):
    def test_the_window_uses_the_default_chrome_and_its_flags(self):
        widget = self.make_window()
        self.assertIsInstance(widget.chrome, FramelessChrome)
        self.assertIs(widget.chrome.window, widget)
        flags = widget.windowFlags()
        # Compare the exact window type: Tool's bits overlap every other type's.
        self.assertEqual(flags & QtCore.Qt.WindowType.WindowType_Mask, QtCore.Qt.WindowType.Tool)
        self.assertTrue(flags & QtCore.Qt.WindowType.FramelessWindowHint)
        self.assertTrue(flags & QtCore.Qt.WindowType.WindowStaysOnTopHint)

    def test_the_window_gets_its_chrome_from_default_chrome(self):
        made = []

        def choose(window):
            made.append(FramelessChrome(window))
            return made[-1]

        with patch("scopesonic.ui.main_window.default_chrome", choose):
            widget = self.make_window(show=False)
        self.assertEqual(made, [widget.chrome])
        self.assertIsInstance(default_chrome(widget), FramelessChrome)


class FaceDragTests(WindowTestCase):
    """Compact and Circular are moved and resized by their whole face; Studio is not."""

    LEFT = QtCore.Qt.MouseButton.LeftButton
    Type = QtCore.QEvent.Type

    def face_of(self, widget):
        if widget.active_mode == "Circular":
            return widget.round_view
        return widget.plot_view.viewport()

    def send(self, widget, kind, global_pos, modifiers=QtCore.Qt.KeyboardModifier.NoModifier):
        local = QtCore.QPointF(10, 10)
        point = QtCore.QPointF(global_pos)
        # A move during a drag reports the held button in `buttons`, which Qt needs to
        # deliver it to a widget that doesn't track the mouse.
        button = QtCore.Qt.MouseButton.NoButton if kind == self.Type.MouseMove else self.LEFT
        released = kind == self.Type.MouseButtonRelease
        buttons = QtCore.Qt.MouseButton.NoButton if released else self.LEFT
        event = QtGui.QMouseEvent(kind, local, point, button, buttons, modifiers)
        QtWidgets.QApplication.sendEvent(self.face_of(widget), event)

    def drag(self, widget, delta, modifiers=QtCore.Qt.KeyboardModifier.NoModifier):
        start = QtCore.QPoint(300, 300)
        self.send(widget, self.Type.MouseButtonPress, start, modifiers)
        self.send(widget, self.Type.MouseMove, start + delta, modifiers)
        self.send(widget, self.Type.MouseButtonRelease, start + delta, modifiers)

    def test_dragging_a_face_moves_the_window_by_the_same_amount(self):
        widget = self.make_window()
        for mode in ("Compact", "Circular"):
            widget.controls.mode.setCurrentText(mode)
            before = widget.pos()
            self.drag(widget, QtCore.QPoint(30, 20))
            self.assertEqual(widget.pos() - before, QtCore.QPoint(30, 20), mode)

    def test_a_drag_ends_on_release(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        self.drag(widget, QtCore.QPoint(30, 20))
        before = widget.pos()
        self.send(widget, self.Type.MouseMove, QtCore.QPoint(500, 500))
        self.assertEqual(widget.pos(), before)  # Released, so the face no longer follows.

    def test_shift_drag_resizes_compact_freely_and_circular_as_a_square(self):
        widget = self.make_window()
        shift = QtCore.Qt.KeyboardModifier.ShiftModifier
        widget.controls.mode.setCurrentText("Compact")
        size, pos = widget.size(), widget.pos()
        self.drag(widget, QtCore.QPoint(40, 25), shift)
        self.assertEqual(widget.size(), QtCore.QSize(size.width() + 40, size.height() + 25))
        self.assertEqual(widget.pos(), pos)
        widget.controls.mode.setCurrentText("Circular")
        self.drag(widget, QtCore.QPoint(30, 5), shift)
        self.assertEqual(widget.width(), widget.height())

    def test_shift_drag_never_shrinks_below_the_minimum_face(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        shift = QtCore.Qt.KeyboardModifier.ShiftModifier
        self.drag(widget, QtCore.QPoint(-5000, -5000), shift)
        self.assertEqual(widget.size(), QtCore.QSize(MIN_FACE_WIDTH, MIN_FACE_HEIGHT))

    def test_studio_faces_do_not_move_the_window(self):
        widget = self.make_window()
        before = widget.pos()
        self.drag(widget, QtCore.QPoint(30, 20))
        self.assertEqual(widget.pos(), before)

    def test_the_wheel_zooms_in_every_mode(self):
        widget = self.make_window()
        zoom = widget.controls.zoom
        for mode in ("Studio", "Compact", "Circular"):
            widget.controls.mode.setCurrentText(mode)
            zoom.setValue(20)
            for delta, expected in ((120, 16), (-120, 20)):
                event = QtGui.QWheelEvent(
                    QtCore.QPointF(10, 10), QtCore.QPointF(10, 10), QtCore.QPoint(),
                    QtCore.QPoint(0, delta), QtCore.Qt.MouseButton.NoButton,
                    QtCore.Qt.KeyboardModifier.NoModifier, QtCore.Qt.ScrollPhase.NoScrollPhase,
                    False)
                QtWidgets.QApplication.sendEvent(self.face_of(widget), event)
                self.assertAlmostEqual(zoom.value(), expected, msg=(mode, delta))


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
        widget.controls.auto_gain.setChecked(False)
        widget.controls.gain.setValue(4)
        widget.tick()
        _, plotted = widget.plot_view.curves[0].getData()
        self.assertAlmostEqual(float(np.max(np.abs(plotted))), 1.0, places=2)
        y_range = widget.plot_view.getPlotItem().getViewBox().viewRange()[1]
        np.testing.assert_allclose(y_range, [-0.25, 0.25])

    def test_gain_still_magnifies_the_circular_face(self):
        widget = self.make_window()
        widget.controls.auto_gain.setChecked(False)
        widget.controls.gain.setValue(4)
        widget.tick()
        self.assertAlmostEqual(float(np.max(np.abs(widget.round_view.values))), 4.0, places=1)


class TrayClickTests(WindowTestCase):
    Reason = QtWidgets.QSystemTrayIcon.ActivationReason

    def setUp(self):
        super().setUp()
        self.now = 1000.0
        patcher = patch("scopesonic.ui.main_window.time.monotonic", lambda: self.now)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.gap = QtWidgets.QApplication.doubleClickInterval() / 1000 + 0.1

    def make_tray_window(self):
        widget = self.make_window()
        # Offscreen has no system tray, so pretend there is one: hiding then really hides.
        patcher = patch.object(widget.tray, "isVisible", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        return widget

    def click(self, widget, reason=None):
        widget.tray_activated(reason or self.Reason.Trigger)

    def test_left_click_hides_a_shown_scope_and_shows_a_hidden_one(self):
        widget = self.make_tray_window()
        self.assertTrue(widget.isVisible())
        self.click(widget)
        self.assertFalse(widget.isVisible())
        self.now += self.gap
        self.click(widget)
        self.assertTrue(widget.isVisible())

    def test_left_click_restores_a_minimized_scope(self):
        widget = self.make_window()  # No tray, so hiding minimizes instead.
        widget.hide_to_tray()
        self.assertTrue(widget.isMinimized())
        self.click(widget)
        self.assertFalse(widget.isMinimized())
        self.assertTrue(widget.isVisible())

    def test_a_double_click_toggles_only_once(self):
        widget = self.make_tray_window()
        # Windows can report a double-click as click, double-click, click.
        self.click(widget)
        self.now += 0.1
        self.click(widget, self.Reason.DoubleClick)
        self.now += 0.1
        self.click(widget)
        self.assertFalse(widget.isVisible())
        # The same sequence from the hidden state shows it, and it stays shown.
        self.now += self.gap
        self.click(widget)
        self.now += 0.1
        self.click(widget, self.Reason.DoubleClick)
        self.now += 0.1
        self.click(widget)
        self.assertTrue(widget.isVisible())

    def test_other_clicks_do_nothing(self):
        widget = self.make_tray_window()
        for reason in (self.Reason.Context, self.Reason.MiddleClick, self.Reason.DoubleClick):
            self.now += self.gap
            self.click(widget, reason)
            self.assertTrue(widget.isVisible(), reason)


class MonoCapture(FakeCapture):
    channels = 1

    def read(self):
        return super().read()[:, :1]


class QuietCapture(FakeCapture):
    def read(self):
        return super().read() * 0.2


class AutoGainTests(WindowTestCase):
    def quiet_window(self):
        widget = ScopeWindow(QuietCapture(), self.settings, 0)
        self.addCleanup(self.dispose, widget)
        widget.show()
        return widget

    def test_on_by_default_and_fills_the_view(self):
        widget = self.quiet_window()
        self.assertTrue(widget.controls.auto_gain.isChecked())
        self.assertFalse(widget.controls.gain.isEnabled())
        widget.tick()
        # The quiet audio peaks at 0.2, so the 5x step is the largest that still fits.
        self.assertEqual(widget.controls.gain.value(), 5.0)
        y_range = widget.plot_view.getViewBox().viewRange()[1]
        np.testing.assert_allclose(y_range, [-0.2, 0.2], atol=0.01)

    def test_turning_it_off_restores_the_manual_gain(self):
        widget = self.quiet_window()
        widget.controls.auto_gain.setChecked(False)
        widget.controls.gain.setValue(1.5)
        widget.controls.auto_gain.setChecked(True)
        widget.tick()
        self.assertNotAlmostEqual(widget.controls.gain.value(), 1.5)
        widget.controls.auto_gain.setChecked(False)
        self.assertTrue(widget.controls.gain.isEnabled())
        self.assertEqual(widget.controls.gain.value(), 1.5)

    def test_saves_the_manual_gain_not_the_automatic_one(self):
        widget = self.quiet_window()
        widget.controls.auto_gain.setChecked(False)
        widget.controls.gain.setValue(1.5)
        widget.controls.auto_gain.setChecked(True)
        widget.tick()
        widget.close()
        restored = self.make_window()
        self.assertTrue(restored.controls.auto_gain.isChecked())
        restored.controls.auto_gain.setChecked(False)
        self.assertEqual(restored.controls.gain.value(), 1.5)

    def test_frozen_trace_keeps_its_gain(self):
        widget = self.quiet_window()
        widget.tick()
        gain = widget.controls.gain.value()
        widget.freeze.setChecked(True)
        widget.capture = FakeCapture()
        widget.capture.running = True
        widget.tick()
        self.assertEqual(widget.controls.gain.value(), gain)

    def test_right_click_menu_toggles_it(self):
        class AutoMenu(QtWidgets.QMenu):
            def exec(self, position):
                next(a for a in self.actions() if a.text() == "Auto gain").trigger()

        widget = self.quiet_window()
        widget.controls.mode.setCurrentText("Circular")
        event = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                        QtCore.QPoint(20, 20), QtCore.QPoint(20, 20))
        with patch.object(QtWidgets, "QMenu", AutoMenu):
            widget.contextMenuEvent(event)
        self.assertFalse(widget.controls.auto_gain.isChecked())


class XYTests(WindowTestCase):
    def xy_window(self, capture=None):
        widget = ScopeWindow(capture or FakeCapture(), self.settings, 0)
        self.addCleanup(self.dispose, widget)
        widget.show()
        widget.controls.channel.setCurrentText("XY")
        widget.tick()
        return widget

    def test_plots_right_against_left_in_studio_and_compact(self):
        widget = self.xy_window()
        held = widget.held
        for mode in ("Studio", "Compact"):
            widget.controls.mode.setCurrentText(mode)
            widget.tick()
            x, y = widget.plot_view.curves[0].getData()
            count = round(widget.capture.rate * widget.controls.zoom.value() / 1000)
            np.testing.assert_array_equal(x, held[-count:, 0], mode)
            np.testing.assert_array_equal(y, held[-count:, 1], mode)
            self.assertIsNone(widget.plot_view.curves[1].getData()[0], mode)

    def test_draws_the_shape_in_the_circle_with_gain(self):
        widget = self.xy_window()
        widget.controls.mode.setCurrentText("Circular")
        widget.controls.auto_gain.setChecked(False)
        widget.controls.gain.setValue(2)
        left, right = widget.round_view.xy
        count = round(widget.capture.rate * widget.controls.zoom.value() / 1000)
        np.testing.assert_allclose(left, widget.held[-count:, 0] * 2)
        np.testing.assert_allclose(right, widget.held[-count:, 1] * 2)
        self.assertFalse(widget.round_view.grab().isNull())

    def test_square_scales_and_axis_labels_switch_and_back(self):
        widget = self.xy_window()
        view = widget.plot_view
        widget.controls.auto_gain.setChecked(False)
        widget.controls.gain.setValue(4)
        self.assertTrue(view.getViewBox().state["aspectLocked"])
        self.assertIn("Left", view.getAxis("bottom").labelString())
        self.assertIn("Right", view.getAxis("left").labelString())
        x_range, y_range = view.getViewBox().targetRange()
        np.testing.assert_allclose(y_range, [-0.25, 0.25])
        self.assertLessEqual(x_range[0], -0.25)
        self.assertGreaterEqual(x_range[1], 0.25)
        widget.controls.channel.setCurrentText("Stereo")
        self.assertFalse(view.getViewBox().state["aspectLocked"])
        self.assertIn("Time (ms)", view.getAxis("bottom").labelString())
        self.assertIn("Amplitude", view.getAxis("left").labelString())
        self.assertIsNone(widget.round_view.xy)

    def test_trigger_is_disabled_only_for_xy(self):
        widget = self.xy_window()
        self.assertFalse(widget.controls.trigger.isEnabled())
        widget.controls.channel.setCurrentText("Left")
        self.assertTrue(widget.controls.trigger.isEnabled())

    def test_uses_the_left_color(self):
        widget = self.xy_window()
        theme = widget.current_theme()
        self.assertEqual(widget.plot_view.curves[0].opts["pen"].color().name(), theme.left)
        self.assertEqual(widget.round_view.trace_colors, (theme.left,))

    def test_status_explains_the_wheel_and_mono(self):
        widget = self.xy_window()
        self.assertIn("wheel = trace length", widget.status.text())
        mono = self.xy_window(MonoCapture())
        self.assertIn("mono output", mono.status.text())
        x, y = mono.plot_view.curves[0].getData()
        np.testing.assert_array_equal(x, y)

    def test_right_click_menu_switches_channel_in_every_mode(self):
        class ChannelMenu(QtWidgets.QMenu):
            choice = "XY"

            def exec(self, position):
                channels = next(a.menu() for a in self.actions() if a.text() == "Channel")
                ChannelMenu.offered = [a.text() for a in channels.actions()]
                ChannelMenu.checked = [a.text() for a in channels.actions() if a.isChecked()]
                return next(a for a in channels.actions()
                            if a.text() == ChannelMenu.choice).trigger()

        widget = self.make_window()
        for mode, choice in (("Compact", "XY"), ("Circular", "Left"), ("Studio", "XY")):
            widget.controls.mode.setCurrentText(mode)
            before = widget.controls.channel.currentText()
            ChannelMenu.choice = choice
            event = QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Reason.Mouse,
                                            QtCore.QPoint(20, 20), QtCore.QPoint(20, 20))
            with patch.object(QtWidgets, "QMenu", ChannelMenu):
                widget.contextMenuEvent(event)
            self.assertEqual(ChannelMenu.offered, ["Left", "Right", "Mix", "Stereo", "XY"])
            self.assertEqual(ChannelMenu.checked, [before], mode)
            self.assertEqual(widget.controls.channel.currentText(), choice, mode)
        self.assertIsNotNone(widget.round_view.xy)

    def test_circular_stats_sit_near_the_top_rim_inside_the_circle(self):
        from scopesonic.ui.round_view import RoundView
        lines = "CPU 100% · RAM 100%\n↓ 999K/s  ↑ 999K/s"
        for size in (180, 280, 420):
            face = QtCore.QRectF(0, 0, size, size)
            radius = size / 2
            rect = RoundView.stats_rect(face, radius)
            self.assertLess(rect.bottom(), face.center().y() - radius * 0.5, size)
            # Where the text itself lands, at the font size the view paints with.
            font = QtGui.QFont()
            font.setPixelSize(max(8, min(11, int(size / 23))))
            text = QtGui.QFontMetricsF(font).boundingRect(
                rect, QtCore.Qt.AlignmentFlag.AlignCenter, lines)
            for corner in (text.topLeft(), text.topRight()):
                distance = math.hypot(corner.x() - face.center().x(),
                                      corner.y() - face.center().y())
                self.assertLess(distance, radius, size)

    def test_xy_is_remembered(self):
        self.xy_window().close()
        restored = self.make_window()
        self.assertEqual(restored.controls.channel.currentText(), "XY")
        self.assertFalse(restored.controls.trigger.isEnabled())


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



class ThemeOutlineTests(WindowTestCase):
    """The circular face's ring can have its own color, saved with the custom theme."""

    def ring_pixel(self, theme):
        view = RoundView()
        view.resize(200, 200)
        view.set_theme(theme, theme.trace_colors("Stereo"))
        color = view.grab().toImage().pixelColor(100, 3)
        return color.name()

    def test_the_ring_is_drawn_in_the_outline_color(self):
        plain = Theme("#101010", "#ff0000", "#0000ff")
        ringed = Theme("#101010", "#ff0000", "#0000ff", "#00ff00")
        self.assertEqual(self.ring_pixel(plain), "#ff0000")
        self.assertEqual(self.ring_pixel(ringed), "#00ff00")

    def test_a_preset_with_its_own_ring_reaches_the_circular_view(self):
        widget = self.make_window()
        widget.controls.theme.setCurrentText("Vaporwave Sunset")
        self.assertEqual(widget.round_view.theme.outline_color, PRESETS["Vaporwave Sunset"].outline)
        widget.controls.theme.setCurrentText("Volt neon")
        self.assertEqual(widget.round_view.theme.outline_color, PRESETS["Volt neon"].left)

    def test_every_preset_is_in_the_theme_box_and_the_right_click_menu(self):
        widget = self.make_window()
        box = [widget.controls.theme.itemText(i) for i in range(widget.controls.theme.count())]
        self.assertEqual(box, [*PRESETS, "Custom"])

    def test_a_custom_ring_is_saved_and_restored(self):
        widget = self.make_window()
        widget.custom_theme = Theme("#010203", "#aa0000", "#00aa00", "#0000aa")
        widget.close()
        self.assertEqual(self.settings.value("color3"), "#0000aa")
        restored = self.make_window()
        self.assertEqual(restored.custom_theme, Theme("#010203", "#aa0000", "#00aa00", "#0000aa"))

    def test_a_custom_theme_without_a_ring_saves_none_and_clears_an_old_one(self):
        self.settings.setValue("color3", "#0000aa")
        widget = self.make_window()
        widget.custom_theme = Theme("#010203", "#aa0000", "#00aa00")
        widget.close()
        self.assertFalse(self.settings.contains("color3"))
        self.assertIsNone(self.make_window().custom_theme.outline)

    def test_colors_saved_before_the_ring_existed_still_load(self):
        for i, color in enumerate(("#010203", "#aa0000", "#00aa00")):
            self.settings.setValue(f"color{i}", color)
        widget = self.make_window(show=False)
        self.assertEqual(widget.custom_theme, Theme("#010203", "#aa0000", "#00aa00"))
        self.assertEqual(widget.custom_theme.outline_color, "#aa0000")

    def test_an_empty_saved_ring_means_the_left_trace(self):
        self.settings.setValue("color3", "")
        self.assertIsNone(self.make_window(show=False).custom_theme.outline)


class ColorDialogOutlineTests(WindowTestCase):
    def dialog(self, theme):
        dialog = ColorDialog(theme)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_the_ring_matches_the_left_trace_until_given_its_own_color(self):
        dialog = self.dialog(Theme("#000000", "#ff0000", "#0000ff"))
        self.assertTrue(dialog.match_left.isChecked())
        self.assertFalse(dialog.buttons[3].isEnabled())
        self.assertIsNone(dialog.theme().outline)
        self.assertIn("#ff0000", dialog.buttons[3].text())

    def test_the_ring_button_follows_the_left_trace_while_matching(self):
        dialog = self.dialog(Theme("#000000", "#ff0000", "#0000ff"))
        dialog.set_color(1, QtGui.QColor("#123456"))
        self.assertIn("#123456", dialog.buttons[3].text())
        self.assertIsNone(dialog.theme().outline)

    def test_unticking_starts_the_ring_from_the_current_left_color(self):
        dialog = self.dialog(Theme("#000000", "#ff0000", "#0000ff"))
        dialog.set_color(1, QtGui.QColor("#123456"))
        dialog.match_left.setChecked(False)
        self.assertTrue(dialog.buttons[3].isEnabled())
        self.assertEqual(dialog.theme().outline, "#123456")

    def test_a_ring_color_is_kept_when_matching_is_switched_off_and_on(self):
        dialog = self.dialog(Theme("#000000", "#ff0000", "#0000ff"))
        dialog.match_left.setChecked(False)
        dialog.set_color(3, QtGui.QColor("#00ff00"))
        self.assertEqual(dialog.theme().outline, "#00ff00")
        dialog.match_left.setChecked(True)
        self.assertIsNone(dialog.theme().outline)
        dialog.match_left.setChecked(False)
        self.assertEqual(dialog.theme().outline, "#00ff00")

    def test_a_theme_with_its_own_ring_opens_with_matching_off(self):
        dialog = self.dialog(Theme("#000000", "#ff0000", "#0000ff", "#00ff00"))
        self.assertFalse(dialog.match_left.isChecked())
        self.assertTrue(dialog.buttons[3].isEnabled())
        self.assertEqual(dialog.theme(), Theme("#000000", "#ff0000", "#0000ff", "#00ff00"))

    def test_accepting_the_dialog_gives_the_window_the_ring(self):
        widget = self.make_window()
        widget.edit_colors()
        dialog = widget.color_dialog
        dialog.match_left.setChecked(False)
        dialog.set_color(3, QtGui.QColor("#00ff00"))
        dialog.accept()
        self.assertEqual(widget.custom_theme.outline, "#00ff00")
        self.assertEqual(widget.round_view.theme.outline_color, "#00ff00")


class WindowIconTests(WindowTestCase):
    def test_the_window_and_the_tray_use_the_app_icon(self):
        widget = self.make_window(show=False)
        for icon in (widget.windowIcon(), widget.tray.icon()):
            self.assertFalse(icon.isNull())
            self.assertEqual({s.width() for s in icon.availableSizes()}, set(SIZES))


class NativeChromeTests(WindowTestCase):
    """Linux: Studio is a normal desktop window; Compact and Circular stay frameless."""

    chrome_class = NativeChrome
    Flag = QtCore.Qt.WindowType
    LEFT = QtCore.Qt.MouseButton.LeftButton

    def kind(self, widget):
        return widget.windowFlags() & self.Flag.WindowType_Mask

    def frameless(self, widget):
        return bool(widget.windowFlags() & self.Flag.FramelessWindowHint)

    def test_studio_is_a_normal_window_and_the_small_faces_are_frameless_tools(self):
        widget = self.make_window()
        self.assertEqual(self.kind(widget), self.Flag.Window)
        self.assertFalse(self.frameless(widget))
        for mode in ("Compact", "Circular"):
            widget.controls.mode.setCurrentText(mode)
            self.assertEqual(self.kind(widget), self.Flag.Tool, mode)
            self.assertTrue(self.frameless(widget), mode)
        widget.controls.mode.setCurrentText("Studio")
        self.assertEqual(self.kind(widget), self.Flag.Window)
        self.assertFalse(self.frameless(widget))

    def test_a_window_starts_with_the_frame_of_its_saved_mode(self):
        self.settings.setValue("mode", "Circular")
        widget = self.make_window(show=False)
        self.assertEqual(self.kind(widget), self.Flag.Tool)
        self.assertTrue(self.frameless(widget))

    def test_stay_on_top_survives_every_mode_switch_and_toggle(self):
        widget = self.make_window()
        for pinned in (True, False, True):
            widget.controls.pin.setChecked(pinned)
            for mode in ("Circular", "Studio", "Compact", "Studio"):
                widget.controls.mode.setCurrentText(mode)
                self.assertEqual(bool(widget.windowFlags() & self.Flag.WindowStaysOnTopHint),
                                 pinned, (pinned, mode))

    def test_switching_keeps_a_shown_window_shown_and_a_hidden_one_hidden(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Circular")
        self.assertTrue(widget.isVisible())
        widget.controls.mode.setCurrentText("Studio")
        widget.hide()
        widget.controls.mode.setCurrentText("Circular")
        self.assertFalse(widget.isVisible())

    def test_the_header_leaves_out_what_the_title_bar_provides(self):
        native = self.make_window(show=False)
        buttons = {b.text(): b for b in native.header_widget.findChildren(QtWidgets.QPushButton)}
        labels = native.header_widget.findChildren(QtWidgets.QLabel)
        self.assertTrue(buttons["—"].isHidden() and buttons["×"].isHidden())
        self.assertTrue(all(label.isHidden() for label in labels))
        self.assertFalse(buttons["Freeze"].isHidden())
        self.assertFalse(buttons["Controls"].isHidden())
        self.chrome_class = FramelessChrome
        frameless = self.make_window(show=False)
        buttons = {b.text(): b for b in frameless.header_widget.findChildren(QtWidgets.QPushButton)}
        self.assertFalse(buttons["—"].isHidden() or buttons["×"].isHidden())

    def test_studio_margin_is_smaller_with_a_native_frame(self):
        widget = self.make_window()
        self.assertEqual(widget.layout().contentsMargins().left(), 6)
        widget.controls.mode.setCurrentText("Compact")
        self.assertEqual(widget.layout().contentsMargins().left(), 0)
        self.chrome_class = FramelessChrome
        self.assertEqual(self.make_window().layout().contentsMargins().left(), 9)

    def test_studio_leaves_its_border_and_title_strip_to_the_window_system(self):
        widget = self.make_window()
        press = QtCore.QEvent.Type.MouseButtonPress
        corner = QtCore.QPoint(widget.width() - 1, widget.height() - 1)
        with patch.object(QtGui.QWindow, "startSystemResize") as resize:
            widget.mousePressEvent(mouse_event(press, corner, self.LEFT))
            widget.mousePressEvent(mouse_event(press, QtCore.QPoint(100, 20), self.LEFT))
        resize.assert_not_called()
        self.assertIsNone(widget.chrome.drag_origin)

    def test_a_small_face_is_moved_by_the_window_system(self):
        widget = self.make_window()
        face = FaceDragTests()
        for mode in ("Compact", "Circular"):
            widget.controls.mode.setCurrentText(mode)
            before = widget.pos()
            with patch.object(QtGui.QWindow, "startSystemMove", return_value=True) as move:
                FaceDragTests.send(face, widget, QtCore.QEvent.Type.MouseButtonPress,
                                   QtCore.QPoint(300, 300))
            move.assert_called_once_with()
            self.assertIsNone(widget.chrome.drag_origin, mode)
            self.assertEqual(widget.pos(), before, mode)

    def test_a_face_falls_back_to_moving_by_hand_if_the_system_cannot(self):
        widget = self.make_window()
        widget.controls.mode.setCurrentText("Compact")
        face = FaceDragTests()
        before = widget.pos()
        with patch.object(QtGui.QWindow, "startSystemMove", return_value=False):
            FaceDragTests.send(face, widget, QtCore.QEvent.Type.MouseButtonPress,
                               QtCore.QPoint(300, 300))
            FaceDragTests.send(face, widget, QtCore.QEvent.Type.MouseMove,
                               QtCore.QPoint(330, 320))
        self.assertEqual(widget.pos() - before, QtCore.QPoint(30, 20))

    def test_shift_still_resizes_a_face_and_studio_faces_never_ask_to_move(self):
        widget = self.make_window()
        face = FaceDragTests()
        shift = QtCore.Qt.KeyboardModifier.ShiftModifier
        with patch.object(QtGui.QWindow, "startSystemMove", return_value=True) as move:
            FaceDragTests.send(face, widget, QtCore.QEvent.Type.MouseButtonPress,
                               QtCore.QPoint(300, 300))
            move.assert_not_called()  # Studio.
            widget.controls.mode.setCurrentText("Compact")
            size = widget.size()
            FaceDragTests.drag(face, widget, QtCore.QPoint(40, 25), shift)
            move.assert_not_called()  # Shift resizes by hand.
        self.assertEqual(widget.width(), size.width() + 40)

    def test_a_frame_past_a_screen_edge_is_nudged_back(self):
        widget = self.make_window()
        area = widget.screen().availableGeometry()
        widget.move(area.left() - 1, area.top() - 1)
        widget.move(widget.x(), area.top() - widget.frameGeometry().height() // 2)
        self.assertLess(widget.frameGeometry().top(), area.top())
        widget._fit_frame_on_screen()
        self.assertEqual(widget.frameGeometry().top(), area.top())
        widget.move(area.right() - widget.frameGeometry().width() // 2, widget.y())
        widget._fit_frame_on_screen()
        self.assertEqual(widget.frameGeometry().right(), area.right())

    def test_a_hidden_window_is_not_moved_by_the_fit(self):
        widget = self.make_window()
        widget.hide()
        before = widget.pos()
        widget.move(-5000, -5000)
        moved = widget.pos()
        widget._fit_frame_on_screen()
        self.assertEqual(widget.pos(), moved)
        self.assertNotEqual(moved, before)

    def test_default_chrome_is_native_on_linux_and_frameless_elsewhere(self):
        widget = self.make_window(show=False)
        for platform, expected in (("linux", NativeChrome), ("win32", FramelessChrome),
                                   ("darwin", FramelessChrome)):
            with patch("scopesonic.ui.chrome.sys.platform", platform):
                self.assertIs(type(default_chrome(widget)), expected, platform)


class NativePositionTests(PositionTests):
    """The same placement rules hold with Linux's native Studio frame."""
    chrome_class = NativeChrome


class NativeControlsFitTests(ControlsFitTests):
    chrome_class = NativeChrome


class NativeModeAndSettingsTests(ModeAndSettingsTests):
    chrome_class = NativeChrome


if __name__ == "__main__":
    unittest.main()
