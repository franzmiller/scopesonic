"""Color themes. Add a line to PRESETS and it appears in both theme menus."""
from typing import NamedTuple


class Theme(NamedTuple):
    background: str
    left: str
    right: str


PRESETS = {
    "Volt neon": Theme("#071018", "#54ffd2", "#eb72ff"),
    "Cyberpunk": Theme("#10091f", "#ff45cb", "#3de8ff"),
    "Amber CRT": Theme("#130d04", "#ffbd49", "#ff704d"),
    "Ice": Theme("#061322", "#80deff", "#b4a1ff"),
    "Matrix": Theme("#040d06", "#57ff72", "#c5ff87"),
}
DEFAULT_THEME = "Volt neon"
CUSTOM_THEME = "Custom"
