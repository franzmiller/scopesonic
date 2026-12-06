"""Dialog for editing the custom color theme."""
from PySide6 import QtGui, QtWidgets

from ..themes import Theme


class ColorDialog(QtWidgets.QDialog):
    """Owned, nonblocking Qt dialogs avoid native picker/tool-window conflicts."""

    LABELS = ("Background", "Left / primary trace", "Right trace")

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scope colors")
        self.colors = list(theme)
        self.picker = None
        layout = QtWidgets.QVBoxLayout(self)
        self.buttons = []
        for index, label in enumerate(self.LABELS):
            button = QtWidgets.QPushButton(label)
            button.clicked.connect(lambda checked=False, i=index: self.choose(i))
            self.buttons.append(button)
            layout.addWidget(button)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                             QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh_buttons()

    def theme(self):
        return Theme(*self.colors)

    def refresh_buttons(self):
        for button, label, color in zip(self.buttons, self.LABELS, self.colors, strict=True):
            button.setText(f"{label}  {color}")

    def choose(self, index):
        if self.picker is not None:
            self.picker.raise_()
            return
        picker = QtWidgets.QColorDialog(QtGui.QColor(self.colors[index]), self)
        picker.setOption(QtWidgets.QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
        picker.setWindowTitle(self.buttons[index].text())
        picker.colorSelected.connect(lambda color: self.set_color(index, color))
        picker.finished.connect(self.picker_finished)
        self.picker = picker
        picker.open()

    def set_color(self, index, color):
        if color.isValid():
            self.colors[index] = color.name()
            self.refresh_buttons()

    def picker_finished(self, result):
        picker, self.picker = self.picker, None
        if picker is not None:
            picker.deleteLater()
