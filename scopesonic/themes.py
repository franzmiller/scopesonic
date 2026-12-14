"""Color themes. Add a line to PRESETS and it appears in both theme menus."""
from typing import NamedTuple


class Theme(NamedTuple):
    background: str
    left: str
    right: str

    @property
    def mix(self):
        """The left and right colors blended evenly."""
        channels = (range(1, 3), range(3, 5), range(5, 7))
        blended = ((int(self.left[c.start:c.stop], 16) + int(self.right[c.start:c.stop], 16)) // 2
                   for c in channels)
        return "#" + "".join(f"{value:02x}" for value in blended)

    def trace_colors(self, channel):
        """Colors for the displayed traces, in display order, for a channel selection."""
        return {"Left": (self.left,), "Right": (self.right,), "Mix": (self.mix,),
                "XY": (self.left,)}.get(channel, (self.left, self.right))


PRESETS = {
    "Volt neon": Theme("#071018", "#54ffd2", "#eb72ff"),
    "Cyberpunk": Theme("#10091f", "#ff45cb", "#3de8ff"),
    "Amber CRT": Theme("#130d04", "#ffbd49", "#ff704d"),
    "Ice": Theme("#061322", "#80deff", "#b4a1ff"),
    "Matrix": Theme("#040d06", "#57ff72", "#c5ff87"),
}
DEFAULT_THEME = "Volt neon"
CUSTOM_THEME = "Custom"
