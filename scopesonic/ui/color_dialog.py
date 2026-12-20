"""Dialog for editing the custom color theme."""
from PySide6 import QtCore, QtGui, QtWidgets

from ..themes import Theme


def open_in_front(dialog, stay_on_top):
    """Open a dialog above its owner, which may itself be an always-on-top window."""
    dialog.setWindowFlag(QtCore.Qt.WindowType.WindowStaysOnTopHint, stay_on_top)
    dialog.open()
    dialog.raise_()
    dialog.activateWindow()


class ColorDialog(QtWidgets.QDialog):
    """Owned, nonblocking Qt dialogs avoid native picker/tool-window conflicts."""

    LABELS = ("Background", "Left trace", "Right trace", "Circle outline")
    OUTLINE = 3

    def __init__(self, theme, parent=None, stay_on_top=False):
        super().__init__(parent)
        self.stay_on_top = stay_on_top
        self.setWindowTitle("Scope colors")
        self.colors = [*theme[:3], theme.outline_color]
        # The ring follows the left trace until it is given a color of its own.
        self.outline_chosen = theme.outline is not None
        self.picker = None
        layout = QtWidgets.QVBoxLayout(self)
        self.buttons = []
        for index, label in enumerate(self.LABELS):
            button = QtWidgets.QPushButton(label)
            button.clicked.connect(lambda checked=False, i=index: self.choose(i))
            self.buttons.append(button)
            layout.addWidget(button)
        self.match_left = QtWidgets.QCheckBox("Circle outline matches the left trace")
        self.match_left.setChecked(not self.outline_chosen)
        self.match_left.toggled.connect(self.match_toggled)
        layout.addWidget(self.match_left)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                             QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh_buttons()

    def theme(self):
        outline = None if self.match_left.isChecked() else self.colors[self.OUTLINE]
        return Theme(*self.colors[:3], outline)

    def match_toggled(self, matching):
        if not matching and not self.outline_chosen:
            self.colors[self.OUTLINE] = self.colors[1]  # Start from the trace color.
        self.refresh_buttons()

    def refresh_buttons(self):
        matching = self.match_left.isChecked()
        for index, (button, label) in enumerate(zip(self.buttons, self.LABELS, strict=True)):
            color = self.colors[1] if index == self.OUTLINE and matching else self.colors[index]
            button.setText(f"{label}  {color}")
        self.buttons[self.OUTLINE].setEnabled(not matching)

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
        open_in_front(picker, self.stay_on_top)

    def set_color(self, index, color):
        if color.isValid():
            self.colors[index] = color.name()
            self.outline_chosen = self.outline_chosen or index == self.OUTLINE
            self.refresh_buttons()

    def picker_finished(self, result):
        picker, self.picker = self.picker, None
        if picker is not None:
            picker.deleteLater()
