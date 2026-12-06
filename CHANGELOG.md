# Changelog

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
