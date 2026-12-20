"""Color themes. Add a line to PRESETS and it appears in both theme menus."""
from typing import NamedTuple


class Theme(NamedTuple):
    background: str
    left: str
    right: str
    outline: str | None = None  # The circular face's ring; None means the left trace color.

    @property
    def outline_color(self):
        """The color of the circular face's ring."""
        return self.outline or self.left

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


# Several of these use colors from the Gogh collection of terminal color schemes.
# An optional fourth color gives the circular face a ring unlike its left trace.
PRESETS = {
    "Volt neon": Theme("#071018", "#54ffd2", "#eb72ff"),
    "Cyberpunk": Theme("#10091f", "#ff45cb", "#3de8ff"),
    "Amber CRT": Theme("#130d04", "#ffbd49", "#ff704d"),
    "Ice": Theme("#061322", "#80deff", "#b4a1ff"),
    "Matrix": Theme("#040d06", "#57ff72", "#c5ff87"),
    "Night Owl": Theme("#011627", "#82aaff", "#ffeb95", "#ffeb95"),
    "Cobalt2": Theme("#132738", "#edc809", "#6ae3fa"),
    "Paris": Theme("#1a0a30", "#fce566", "#a3f3ff"),
    "Vaporwave Sunset": Theme("#180827", "#fc8d9d", "#57ddcc", "#57ddcc"),
    "Molokai": Theme("#121212", "#fff26d", "#00afff"),
    "Omni": Theme("#191622", "#67e480", "#ff79c6", "#ff79c6"),
    "Emerald Synth": Theme("#0d0221", "#00e67e", "#ff9ed0"),
    "Dracula": Theme("#282a36", "#8be9fd", "#ff79c6"),
    "Nord": Theme("#2e3440", "#88c0d0", "#ebcb8b"),
    "Mezcal": Theme("#13110e", "#d9a441", "#6fc8ae", "#6fc8ae"),
}
DEFAULT_THEME = "Volt neon"
CUSTOM_THEME = "Custom"
