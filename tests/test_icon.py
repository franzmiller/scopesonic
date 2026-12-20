"""The app icon, the files written from it, and its use by the window and tray."""
import os
import struct
import tempfile
import unittest
from pathlib import Path

from PySide6 import QtGui, QtWidgets

from scopesonic.ui import icon
from scopesonic.ui.icon import SIZES, THEME

ROOT = Path(__file__).resolve().parent.parent


def near(color, hex_color, tolerance=40):
    expected = QtGui.QColor(hex_color)
    return all(abs(a - b) <= tolerance for a, b in zip(
        (color.red(), color.green(), color.blue()),
        (expected.red(), expected.green(), expected.blue()), strict=True))


class IconTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class RenderTests(IconTestCase):
    def test_every_size_is_square_and_round_with_transparent_corners(self):
        for size in SIZES:
            image = icon.render(size)
            self.assertEqual((image.width(), image.height()), (size, size))
            for x, y in ((0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1)):
                self.assertEqual(image.pixelColor(x, y).alpha(), 0, (size, x, y))

    def test_the_face_ring_and_trace_use_the_cyberpunk_colors(self):
        for size in (64, 128, 256):
            image = icon.render(size)
            middle = size // 2
            face = image.pixelColor(middle, round(size * 0.12))
            ring = image.pixelColor(round(size * 0.04), middle)
            self.assertTrue(near(face, THEME.background, 12), (size, face.name()))
            self.assertTrue(near(ring, THEME.outline_color), (size, ring.name()))
            blue = [image.pixelColor(x, y) for x in range(size) for y in range(size)
                    if near(image.pixelColor(x, y), THEME.right, 25)]
            self.assertGreater(len(blue), size, size)  # A trace runs across the face.
            self.assertFalse(any(near(image.pixelColor(x, middle // 2), THEME.left, 10)
                                 for x in range(round(size * 0.2), round(size * 0.8))), size)

    def test_the_trace_is_a_single_wave_that_crosses_the_face(self):
        image = icon.render(256)

        def columns_with_trace():
            return [x for x in range(30, 226)
                    if any(near(image.pixelColor(x, y), icon.THEME.right, 25) for y in range(256))]
        self.assertGreaterEqual(len(columns_with_trace()), 190)


class IconSetTests(IconTestCase):
    def test_the_icon_has_every_size(self):
        sizes = {s.width() for s in icon.app_icon().availableSizes()}
        self.assertEqual(sizes, set(SIZES))


class IcoTests(IconTestCase):
    def parse(self, data):
        reserved, kind, count = struct.unpack_from("<HHH", data, 0)
        entries = [struct.unpack_from("<BBBBHHII", data, 6 + 16 * i) for i in range(count)]
        return reserved, kind, entries

    def check(self, data):
        reserved, kind, entries = self.parse(data)
        self.assertEqual((reserved, kind), (0, 1))
        self.assertEqual(len(entries), len(SIZES))
        for size, (width, height, _, _, planes, bits, length, offset) in zip(
                SIZES, entries, strict=True):
            self.assertEqual((width, height), (size % 256, size % 256))  # 0 means 256.
            self.assertEqual((planes, bits), (1, 32))
            picture = data[offset:offset + length]
            self.assertEqual(len(picture), length)
            self.assertTrue(picture.startswith(b"\x89PNG\r\n\x1a\n"))
            image = QtGui.QImage.fromData(picture)
            self.assertEqual((image.width(), image.height()), (size, size))

    def test_the_generated_ico_is_well_formed(self):
        self.check(icon.ico_bytes())

    def test_the_ico_file_in_docs_is_well_formed(self):
        self.check((ROOT / "docs" / "icons" / "scopesonic.ico").read_bytes())

    def test_the_png_file_in_docs_is_the_256_icon(self):
        image = QtGui.QImage(str(ROOT / "docs" / "icons" / "scopesonic-256.png"))
        self.assertEqual((image.width(), image.height()), (256, 256))
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)

    def test_write_files_makes_both_files(self):
        with tempfile.TemporaryDirectory() as folder:
            target = os.path.join(folder, "new", "icons")
            icon.write_files(target)
            self.assertEqual(sorted(os.listdir(target)), ["scopesonic-256.png", "scopesonic.ico"])
            self.check(Path(target, "scopesonic.ico").read_bytes())


if __name__ == "__main__":
    unittest.main()
