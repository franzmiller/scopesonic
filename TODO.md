# TODO

Open bugs and planned changes. Once the project is on GitHub, these can move to GitHub
Issues. Remove an item once it's confirmed on Windows; `CHANGELOG.md` keeps the history.

No open bugs: everything through 3.5.0 is confirmed working on Windows.

## Next steps

| ID | Type | Summary | Status |
|---|---|---|---|
| 5 | Feature | Spectrum analysis | Planned |
| 6 | Feature | Rolling spectral analysis | Planned |
| 13 | Change | Clearer setup console: finish with a summary, and don't tie the app to the console | Planned |

### 5. Spectrum analysis

Show the live signal's level by frequency. The rolling buffer already holds enough recent
audio, so this can work from the same snapshot the scope uses.

### 6. Rolling spectral analysis

Show how the spectrum changes over time, as a scrolling spectrogram. Unlike the scope,
this needs every sample exactly once, but `Capture.read()` returns the most recent 250 ms
on each tick. Capture will need a way to read only the audio that's new since the last
read.

### 13. Clearer setup console

Seen on Windows: `1 - Windows setup (run first).bat` looked stuck and was easy to close too early.
Setup now numbers its steps, shows "[ Loading... ]" during slow steps, and says to leave
its window open. What's left:
- The console stays open while scopesonic runs, and closing it also closes scopesonic.
  Start the app with `pythonw.exe` instead, so it runs on its own, but first make sure
  startup errors still show somewhere: today they appear in this console.
- End with a summary (setup finished, start scopesonic with
  `2 - Windows launch scopesonic.vbs` from now on) and "Press any key to close this window".

## Ideas

| ID | Type | Summary | Status |
|---|---|---|---|
| 7 | Feature | More themes: white on dark blue or black, purple on black, yellow on dark, green on dark purple or pink | Idea |
| 8 | Feature | Save custom colors as a custom theme | Idea |
| 9 | Change | Left-clicking the tray icon toggles show and hide (built; needs testing on Windows, where a double-click must not toggle twice) | Testing |
| 10 | Change | Refactor the controls into a module that other modes can toggle | Idea |
| 11 | Change | Rename Compact to Boxed, make its S/M/L sizes 50% larger, and allow stretching as in Studio | Idea |
| 12 | Feature | XYZ oscilloscope mode | Idea |
| 14 | Feature | Optional system stats line naming the app or window using the most CPU or memory right now | Idea |
| 15 | Feature | macOS version: needs a capture backend (macOS has no built-in loopback, so likely a virtual device such as BlackHole), plus a launcher and testing. Linux: capture, `scopesonic.sh` and a native Studio window (title bar, taskbar entry) exist; still to do are testing on other distros and desktops, and Wayland (stay on top is ignored there) | Idea |
| 16 | Change | Tooltips on hover for every control and right-click menu item, explaining what it does (today only zoom, gain and a few others have one) | Idea |
| 17 | Testing | Test beyond the one Windows 10 PC: Windows 11, ARM-based PCs, display scaling above 100%, multiple monitors | Idea |
| 18 | Change | Replace the VBScript launcher, which Microsoft is phasing out, with one that doesn't depend on VBScript | Idea |
| 19 | Change | After sound stops, "No audio frames" can take about 30 s to show in the status line, probably because Windows keeps sending silence for a while. Unconfirmed whether 3.5.0 does the same. Linux (PipeWire) also sends silence, shown as a peak near -160 dBFS. Could show "Silence" when the peak is near zero | Idea |
