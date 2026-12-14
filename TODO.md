# TODO

Open bugs and planned changes. Once the project is on GitHub, these can move to GitHub
Issues. Remove an item once it's confirmed on Windows; `CHANGELOG.md` keeps the history.

No open bugs: everything through 3.3.0 is confirmed working on Windows.

## Next steps

| ID | Type | Summary | Status |
|---|---|---|---|
| 5 | Feature | Spectrum analysis | Planned |
| 6 | Feature | Rolling spectral analysis | Planned |

### 5. Spectrum analysis

Show the live signal's level by frequency. The rolling buffer already holds enough recent
audio, so this can work from the same snapshot the scope uses.

### 6. Rolling spectral analysis

Show how the spectrum changes over time, as a scrolling spectrogram. Unlike the scope,
this needs every sample exactly once, but `Capture.read()` returns the most recent 250 ms
on each tick. Capture will need a way to read only the audio that's new since the last
read.

## Ideas

| ID | Type | Summary | Status |
|---|---|---|---|
| 7 | Feature | More themes: white on dark blue or black, purple on black, yellow on dark, green on dark purple or pink | Idea |
| 8 | Feature | Save custom colors as a custom theme | Idea |
| 9 | Change | Left-clicking the tray icon toggles show and hide; today it does nothing | Idea |
| 10 | Change | Refactor the controls into a module that other modes can toggle | Idea |
| 11 | Change | Rename Compact to Boxed, make its S/M/L sizes 50% larger, and allow stretching as in Studio | Idea |
| 12 | Feature | XYZ oscilloscope mode | Idea |
