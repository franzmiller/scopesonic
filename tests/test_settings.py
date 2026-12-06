import tempfile
import unittest
from pathlib import Path

from PySide6 import QtCore

from scopesonic.settings import migrate_legacy_settings


class LegacyMigrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        ini = QtCore.QSettings.Format.IniFormat
        self.newer = QtCore.QSettings(str(Path(directory.name) / "newer.ini"), ini)
        self.older = QtCore.QSettings(str(Path(directory.name) / "older.ini"), ini)
        self.current = QtCore.QSettings(str(Path(directory.name) / "current.ini"), ini)
        self.legacy = [self.newer, self.older]

    def test_moves_everything_including_other_instances(self):
        self.older.setValue("skin", "Circular")
        self.older.setValue("geometry", QtCore.QByteArray(b"\x01\x02\xff"))
        self.older.setValue("instance1/skin", "Compact")
        self.assertTrue(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("skin"), "Circular")
        self.assertEqual(self.current.value("geometry"), QtCore.QByteArray(b"\x01\x02\xff"))
        self.assertEqual(self.current.value("instance1/skin"), "Compact")
        self.assertEqual(self.older.allKeys(), [])

    def test_prefers_the_newest_earlier_name(self):
        self.newer.setValue("skin", "Compact")
        self.older.setValue("skin", "Circular")
        self.assertTrue(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("skin"), "Compact")
        self.assertEqual(self.newer.allKeys(), [])
        self.assertEqual(self.older.value("skin"), "Circular")

    def test_does_not_overwrite_current_settings(self):
        self.older.setValue("skin", "Circular")
        self.current.setValue("skin", "Studio")
        self.assertFalse(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("skin"), "Studio")
        self.assertEqual(self.older.value("skin"), "Circular")

    def test_nothing_to_move(self):
        self.assertFalse(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.allKeys(), [])


if __name__ == "__main__":
    unittest.main()
