"""Process-level checks: these run main() or hold locks in real child processes."""
import configparser
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from sound_scope.instances import claim_slot
from sound_scope.settings import open_settings

ROOT = Path(__file__).resolve().parent.parent

# Runs the real main() with fake audio. The window closes itself once it's shown,
# optionally after hiding to the tray, which is the path tray > Quit takes.
RUN_MAIN = textwrap.dedent("""
    import sys
    from unittest.mock import patch
    from PySide6 import QtCore
    from tests.fakes import FakeCapture
    from sound_scope import app
    from sound_scope.ui.main_window import ScopeWindow

    ini, hide_first = sys.argv[1], sys.argv[2] == "hide"

    class SelfClosingWindow(ScopeWindow):
        started = False
        def showEvent(self, event):
            super().showEvent(event)
            if not self.started:
                self.started = True
                if hide_first:
                    QtCore.QTimer.singleShot(50, self.hide)
                QtCore.QTimer.singleShot(150, self.close)

    settings = lambda slot: QtCore.QSettings(ini, QtCore.QSettings.Format.IniFormat)
    with patch.object(sys, "platform", "win32"), \\
            patch.object(app, "Capture", FakeCapture), \\
            patch.object(app, "ScopeWindow", SelfClosingWindow), \\
            patch.object(app, "open_settings", settings), \\
            patch.object(app, "migrate_legacy_settings", lambda: False), \\
            patch.object(app, "claim_slot", lambda: (0, None)):
        sys.exit(app.main())
""")

HOLD_LOCK_AND_DIE = textwrap.dedent("""
    import os, sys
    from sound_scope.instances import claim_slot
    slot, lock = claim_slot(sys.argv[1])
    assert slot == 0
    os._exit(0)  # Exit without releasing the lock, like a crash.
""")


def run_python(code, *args):
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, "-c", code, *args], cwd=ROOT, env=env, timeout=30,
                          capture_output=True, text=True)


class ProcessExitTests(unittest.TestCase):
    """Closing must end the process; a leftover one keeps the app's files locked."""

    def check_exits_and_saves(self, mode):
        with tempfile.TemporaryDirectory() as directory:
            ini = os.path.join(directory, "settings.ini")
            result = run_python(RUN_MAIN, ini, mode)  # Raises TimeoutExpired if it hangs.
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = configparser.ConfigParser()
            saved.read(ini)
            self.assertEqual(saved["General"]["skin"], "Studio")

    def test_closing_a_visible_window_exits(self):
        self.check_exits_and_saves("visible")

    def test_closing_while_hidden_in_the_tray_exits(self):
        self.check_exits_and_saves("hide")


class InstanceSlotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name

    def test_each_running_instance_gets_its_own_slot(self):
        first, first_lock = claim_slot(self.directory)
        second, second_lock = claim_slot(self.directory)
        self.assertEqual((first, second), (0, 1))
        first_lock.unlock()
        reused, reused_lock = claim_slot(self.directory)
        self.assertEqual(reused, 0)
        reused_lock.unlock()
        second_lock.unlock()

    def test_crashed_instance_frees_its_slot(self):
        result = run_python(HOLD_LOCK_AND_DIE, self.directory)
        self.assertEqual(result.returncode, 0, result.stderr)
        slot, lock = claim_slot(self.directory)
        self.assertEqual(slot, 0)
        lock.unlock()

    def test_only_additional_instances_use_a_settings_group(self):
        self.assertEqual(open_settings(0).group(), "")
        self.assertEqual(open_settings(2).group(), "instance2")


if __name__ == "__main__":
    unittest.main()
