import tempfile
import unittest
from pathlib import Path

from PySide6 import QtCore

from sound_scope.settings import migrate_legacy_settings


class LegacyMigrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        ini = QtCore.QSettings.Format.IniFormat
        self.legacy = QtCore.QSettings(str(Path(directory.name) / "legacy.ini"), ini)
        self.current = QtCore.QSettings(str(Path(directory.name) / "current.ini"), ini)

    def test_moves_everything_including_other_instances(self):
        self.legacy.setValue("skin", "Circular")
        self.legacy.setValue("geometry", QtCore.QByteArray(b"\x01\x02\xff"))
        self.legacy.setValue("instance1/skin", "Compact")
        self.assertTrue(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("skin"), "Circular")
        self.assertEqual(self.current.value("geometry"), QtCore.QByteArray(b"\x01\x02\xff"))
        self.assertEqual(self.current.value("instance1/skin"), "Compact")
        self.assertEqual(self.legacy.allKeys(), [])

    def test_does_not_overwrite_current_settings(self):
        self.legacy.setValue("skin", "Circular")
        self.current.setValue("skin", "Studio")
        self.assertFalse(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("skin"), "Studio")
        self.assertEqual(self.legacy.value("skin"), "Circular")

    def test_nothing_to_move(self):
        self.assertFalse(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.allKeys(), [])


if __name__ == "__main__":
    unittest.main()
