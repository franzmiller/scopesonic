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
        self.older.setValue("theme", "Ice")
        self.older.setValue("geometry", QtCore.QByteArray(b"\x01\x02\xff"))
        self.older.setValue("instance1/theme", "Matrix")
        self.assertTrue(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("theme"), "Ice")
        self.assertEqual(self.current.value("geometry"), QtCore.QByteArray(b"\x01\x02\xff"))
        self.assertEqual(self.current.value("instance1/theme"), "Matrix")
        self.assertEqual(self.older.allKeys(), [])

    def test_prefers_the_newest_earlier_name(self):
        self.newer.setValue("theme", "Ice")
        self.older.setValue("theme", "Matrix")
        self.assertTrue(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("theme"), "Ice")
        self.assertEqual(self.newer.allKeys(), [])
        self.assertEqual(self.older.value("theme"), "Matrix")

    def test_does_not_overwrite_current_settings(self):
        self.older.setValue("theme", "Matrix")
        self.current.setValue("theme", "Ice")
        self.assertFalse(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.value("theme"), "Ice")
        self.assertEqual(self.older.value("theme"), "Matrix")

    def test_nothing_to_move(self):
        self.assertFalse(migrate_legacy_settings(self.legacy, self.current))
        self.assertEqual(self.current.allKeys(), [])

    def test_saved_skin_becomes_mode_in_every_instance(self):
        self.current.setValue("skin", "Circular")
        self.current.setValue("instance1/skin", "Compact")
        migrate_legacy_settings(self.legacy, self.current)
        self.assertEqual(self.current.value("mode"), "Circular")
        self.assertEqual(self.current.value("instance1/mode"), "Compact")
        self.assertFalse(self.current.contains("skin"))
        self.assertFalse(self.current.contains("instance1/skin"))

    def test_skin_from_an_earlier_name_also_becomes_mode(self):
        self.older.setValue("skin", "Circular")
        migrate_legacy_settings(self.legacy, self.current)
        self.assertEqual(self.current.value("mode"), "Circular")

    def test_existing_mode_is_not_replaced_by_old_skin(self):
        self.current.setValue("skin", "Circular")
        self.current.setValue("mode", "Compact")
        migrate_legacy_settings(self.legacy, self.current)
        self.assertEqual(self.current.value("mode"), "Compact")
        self.assertFalse(self.current.contains("skin"))


if __name__ == "__main__":
    unittest.main()
