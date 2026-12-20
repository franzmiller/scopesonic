"""The app icon: a circular scope face with one blue sine trace, in the Cyberpunk colors.

It is drawn in code, so there is no image file to ship, and it matches the app's own
colors. `python -m scopesonic.ui.icon DIR` writes `scopesonic.ico` and `scopesonic-256.png`
for things outside the app, such as a Windows desktop shortcut.
"""
import functools
import math
import os
import struct
import sys

from PySide6 import QtCore, QtGui

from ..themes import PRESETS

THEME = PRESETS["Cyberpunk"]
SIZES = (16, 24, 32, 48, 64, 128, 256)
SUPERSAMPLE = 4  # Drawn larger and scaled down, so the edges stay clean at 16 px.
RING_WIDTH = 0.06  # These fractions are of the icon's width.
WAVE_WIDTH = 0.04
WAVE_AMPLITUDE = 0.34  # Of the face's radius.
CYCLES = 2
GLOW_WIDTH = 2.2  # How much wider than the trace its soft halo is.
GLOW_ALPHA = 60


def render(size):
    """The icon as an image of `size` pixels square, transparent outside the circle."""
    pixels = size * SUPERSAMPLE
    image = QtGui.QImage(pixels, pixels, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QtGui.QPainter(image)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    ring = RING_WIDTH * pixels
    inset = ring / 2 + 0.01 * pixels
    face = QtCore.QRectF(inset, inset, pixels - 2 * inset, pixels - 2 * inset)
    painter.setBrush(QtGui.QColor(THEME.background))
    painter.setPen(QtGui.QPen(QtGui.QColor(THEME.outline_color), ring))
    painter.drawEllipse(face)
    inside = QtGui.QPainterPath()
    inside.addEllipse(face.adjusted(ring / 2, ring / 2, -ring / 2, -ring / 2))
    painter.setClipPath(inside)
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    wave = _sine(face)
    halo = QtGui.QColor(THEME.right)
    halo.setAlpha(GLOW_ALPHA)
    for color, width in ((halo, GLOW_WIDTH * WAVE_WIDTH), (QtGui.QColor(THEME.right), WAVE_WIDTH)):
        pen = QtGui.QPen(color, width * pixels)
        pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(QtCore.Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(wave)
    painter.end()
    return image.scaled(size, size, QtCore.Qt.AspectRatioMode.IgnoreAspectRatio,
                        QtCore.Qt.TransformationMode.SmoothTransformation)


def _sine(face):
    """A sine across the face, centered, as a path."""
    steps = 240
    radius = face.width() / 2
    middle = face.center()
    path = QtGui.QPainterPath()
    for step in range(steps + 1):
        fraction = step / steps
        x = middle.x() - radius + 2 * radius * fraction
        y = middle.y() - radius * WAVE_AMPLITUDE * math.sin(2 * math.pi * CYCLES * fraction + 0.4)
        if step:
            path.lineTo(x, y)
        else:
            path.moveTo(x, y)
    return path


@functools.cache
def app_icon():
    """The icon, built once: every window and the tray share it."""
    icon = QtGui.QIcon()
    for size in SIZES:
        icon.addPixmap(QtGui.QPixmap.fromImage(render(size)))
    return icon


def _png(image):
    data = QtCore.QByteArray()
    buffer = QtCore.QBuffer(data)
    buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    buffer.close()
    return bytes(data)


def ico_bytes():
    """A Windows .ico holding every size as an embedded PNG."""
    pictures = [_png(render(size)) for size in SIZES]
    header = struct.pack("<HHH", 0, 1, len(SIZES))
    offset = len(header) + 16 * len(SIZES)
    entries = b""
    for size, picture in zip(SIZES, pictures, strict=True):
        edge = 0 if size >= 256 else size  # In an .ico, 0 means 256.
        entries += struct.pack("<BBBBHHII", edge, edge, 0, 0, 1, 32, len(picture), offset)
        offset += len(picture)
    return header + entries + b"".join(pictures)


def write_files(folder):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "scopesonic.ico"), "wb") as handle:
        handle.write(ico_bytes())
    render(256).save(os.path.join(folder, "scopesonic-256.png"), "PNG")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m scopesonic.ui.icon FOLDER")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    application = QtGui.QGuiApplication([])
    write_files(sys.argv[1])
    print(f"wrote scopesonic.ico and scopesonic-256.png to {sys.argv[1]}")
