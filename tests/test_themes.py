"""The theme model and the preset list."""
import re
import unittest

from scopesonic.themes import CUSTOM_THEME, DEFAULT_THEME, PRESETS, Theme

HEX = re.compile(r"^#[0-9a-f]{6}$")


def luminance(color):
    channels = []
    for index in (1, 3, 5):
        value = int(color[index:index + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(a, b):
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def distance(a, b):
    return sum((int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) ** 2 for i in (1, 3, 5)) ** 0.5


class ThemeTests(unittest.TestCase):
    def test_the_ring_follows_the_left_trace_unless_it_has_its_own_color(self):
        plain = Theme("#000000", "#112233", "#445566")
        self.assertIsNone(plain.outline)
        self.assertEqual(plain.outline_color, "#112233")
        ringed = Theme("#000000", "#112233", "#445566", "#778899")
        self.assertEqual(ringed.outline_color, "#778899")

    def test_the_ring_color_does_not_change_the_traces(self):
        theme = Theme("#000000", "#112233", "#445566", "#778899")
        self.assertEqual(theme.trace_colors("Stereo"), ("#112233", "#445566"))
        self.assertEqual(theme.trace_colors("Left"), ("#112233",))
        self.assertEqual(theme.mix, Theme("#000000", "#112233", "#445566").mix)

    def test_the_original_five_presets_are_unchanged_and_come_first(self):
        self.assertEqual(list(PRESETS)[:5],
                         ["Volt neon", "Cyberpunk", "Amber CRT", "Ice", "Matrix"])
        self.assertEqual(PRESETS["Volt neon"], Theme("#071018", "#54ffd2", "#eb72ff"))
        self.assertIsNone(PRESETS["Volt neon"].outline)
        self.assertIn(DEFAULT_THEME, PRESETS)
        self.assertNotIn(CUSTOM_THEME, PRESETS)


class PresetTests(unittest.TestCase):
    def test_every_preset_is_valid_dark_and_readable(self):
        for name, theme in PRESETS.items():
            for color in (theme.background, theme.left, theme.right, theme.outline_color):
                self.assertRegex(color, HEX, name)
            self.assertLess(luminance(theme.background), 0.05, f"{name}: background not dark")
            for trace in (theme.left, theme.right, theme.outline_color):
                self.assertGreaterEqual(contrast(theme.background, trace), 4.5, name)

    def test_the_two_traces_of_every_preset_can_be_told_apart(self):
        for name, theme in PRESETS.items():
            self.assertGreaterEqual(distance(theme.left, theme.right), 60, name)

    def test_some_presets_have_a_ring_of_their_own_and_it_differs_from_the_left_trace(self):
        ringed = {name: t for name, t in PRESETS.items() if t.outline}
        self.assertGreaterEqual(len(ringed), 3)
        for name, theme in ringed.items():
            self.assertNotEqual(theme.outline.lower(), theme.left.lower(), name)


if __name__ == "__main__":
    unittest.main()
