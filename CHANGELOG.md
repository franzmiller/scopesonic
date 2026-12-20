# Changelog

## 3.6.0

### Added
- **Linux.** scopesonic now runs on Linux, showing what one output is playing through
  PipeWire or PulseAudio. Run `./scopesonic.sh`: the first run sets up a private Python
  environment (`.venv-linux`) in the folder and downloads the libraries, about 100 MB.
  On Linux, Studio is an ordinary desktop window, with your desktop's title bar and
  borders and a taskbar and Alt+Tab entry. Compact and Circular stay frameless and are
  moved by the window system, so they also work under Wayland. This is new and has been
  tested on Fedora 45 (MATE, X11) and in a nested Wayland session; reports from other
  distributions and desktops are welcome.
- Ten new color themes: Night Owl, Cobalt2, Paris, Vaporwave Sunset, Molokai, Omni,
  Emerald Synth, Dracula, Nord and Mezcal, using colors from the Gogh collection of
  terminal color schemes. There are now fifteen.
- The circular face's outline can have its own color. Four of the new themes use one, and
  the color dialog has a **Circle outline** button with a "matches the left trace" box.
- An app icon: a circular scope with one blue sine trace, for the window, the dialogs and
  the tray. `docs/icons` has `scopesonic.ico` and a PNG for desktop shortcuts.
- Left-clicking the tray icon shows or hides the scope.

### Changed
- Auto gain moves in round steps (0.5x, 1x, 2x, 5x, 10x, 20x) instead of continuously, so
  the amplitude axis labels change only occasionally and land on round numbers. Louder
  audio steps down at once; quieter audio steps up after it has stayed quiet for a moment.
  The axis is titled "Amp (FS, auto)" while Auto is on, and the Auto tooltip explains it.
- The Windows setup and launch files are renamed `1 - Windows setup (run first).bat` and
  `2 - Windows launch scopesonic.vbs`. Recreate any desktop shortcut to the old launcher.
- Studio opens with the same 9 pixel inner margin as after a mode change (it was 11).

### Fixed
- Circular no longer shows dark square corners on Linux window managers that draw a
  shadow around a shaped window, or under Wayland.
- Changing the channel in Compact, for example to XY, or turning Auto gain on or off, no
  longer brings back the axis labels that only Studio has.

## 3.5.0

### Added
- XY display: choose **XY** as the channel to plot the left channel against the right,
  as an oscilloscope's XY mode does. It shows stereo width and the pictures drawn by
  oscilloscope music, in every mode. The time setting becomes the trace length, and
  Studio's axes switch to Left and Right on equal scales.
- Auto gain, on by default: the trace is scaled so recent audio fills most of the view,
  following louder audio at once and easing back over about two seconds. It holds
  steady during silence. Turning it off restores the gain set by hand.
- The right-click menu has a **Channel** submenu and an **Auto gain** toggle, so both
  can be changed in Compact and Circular.

### Changed
- Circular shows its system stats just inside the top rim instead of near the middle,
  where they covered the trace.
- Controls that don't apply, such as Trigger in XY, are greyed out.
- Setup numbers its steps, shows "[ Loading... ]" while a slow step runs, and says to
  leave its window open while scopesonic runs.

## 3.4.0

### Added
- Studio can be resized from any edge or corner, and hovering the border shows the
  matching resize cursor. This replaces the small, hard-to-see grip in the lower-right.

### Changed
- Changing mode now keeps the window's center in place instead of its top-left corner,
  so switching from Studio to Circular puts the circle in the middle of where Studio was.
  Switching back and forth returns each mode to exactly where it was. If the new mode
  wouldn't fit, the window still shifts just enough to stay on screen.
- Compact and Circular now share one size: a circle's diameter becomes Compact's width,
  with a height of half that. Studio keeps its own size. Compact first opens at Medium
  (280 x 140) instead of 360 x 160.
- The setup and launch files are renamed `1 - Setup (run first).bat` (was `start.bat`)
  and `2 - Launch scopesonic.vbs` (was `Launch scopesonic.vbs`), so the order is clear.
  Setup now says what it's doing and that it only needs to run once, and the README
  explains that scopesonic is portable, with nothing installed outside its folder.

## 3.3.0

### Fixed
- The color window and color picker now open in front of the scope.
- Changing mode no longer moves the window. Each mode remembers its size, and all modes
  share one position. If a larger mode wouldn't fit, the window shifts just enough to stay
  on screen.
- The Studio window can no longer shrink enough to cut off "Refresh outputs" and other
  controls. Its minimum size now follows what the controls need.
- Right now uses the right color and Mix an even blend of the left and right colors, in
  every theme and mode. Both previously used the left color.

### Changed
- Skins are now called modes. A saved skin selection carries over.

## 3.2.0

### Changed
- Renamed from sound-scope to `scopesonic`. The Python package is now `scopesonic`, so
  start it with `python -m scopesonic`, and the silent launcher is now
  `Launch scopesonic.vbs`.
- Saved settings now live under the `scopesonic` name. Settings from either earlier name
  move across automatically on first launch.

## 3.1.0

### Changed
- Renamed from Volt Scope to `sound-scope`. The Python package is now `sound_scope`, so
  start it with `python -m sound_scope`, and the silent launcher is now
  `Launch sound-scope.vbs`.
- Saved settings now live under the `sound-scope` name. Existing settings move across
  automatically on first launch.

## 3.0.1

### Fixed
- Closing the widget now ends the process. Previously a hidden `pythonw.exe` stayed
  behind with no window or tray icon, keeping the program's files locked.
- The time axis no longer reads "mms" with rescaled numbers below 1 ms.
- The amplitude axis now shows the true signal level at any gain. Gain zooms the view
  instead of multiplying the plotted data.

### Changed
- Hiding or minimizing the widget stops rendering and stats sampling. Audio capture
  keeps running.
- Each running copy now has its own saved settings. A new copy opens away from the
  first, and copies after the first are numbered ("#2") in the title and tray tooltip.
- The code is now the `volt_scope` package. Start it with `python -m volt_scope`.
  `scope.py` is gone.
