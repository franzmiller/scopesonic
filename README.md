# scopesonic

<p align="center">
  <img src="docs/demo.png" alt="scopesonic's circular mode showing a live waveform" width="300">
</p>

scopesonic draws the audio your computer is playing as a live oscilloscope, on Windows and on Linux. It's built to stay on top while you work in other software, so your sound is always in view: tuck a glowing circular scope into a corner of the screen, or open the full view to inspect a waveform with labeled axes.

## Three ways to watch

- **Circular:** a round, glowing scope that's mostly there to look good.
- **Compact:** a small rectangular scope that stays out of the way.
- **Studio:** full controls and labeled axes for a closer look at the signal.

## Why you might like it

- **Make it yours:** choose from fifteen color themes or build your own, then set the size and stay-on-top behavior.
- **Zoom into the waveform:** go from 50 ms down to 0.5 ms, with refresh rates up to 60 FPS. Auto gain keeps quiet and loud songs filling the view.
- **Watch in XY:** plot the left channel against the right to see stereo width, or the pictures drawn by oscilloscope music.
- **Run several at once:** each copy remembers its own position and settings.
- **Keep an eye on your system:** add small CPU, RAM, and network readouts if you want them.
- **Stay private:** audio is held in memory only and never recorded to disk.

## Good to know

scopesonic shows the Windows mix for one playback device. Audio sent straight to an ASIO driver, as many DAWs do, can bypass that mix and won't appear. On Linux it shows what one output is playing,
through PipeWire or PulseAudio.

## What's next

Spectrum and spectrogram views are planned. Ideas and bug reports are welcome: localt0ast@proton.me or open an issue.

## Run on Windows 10

scopesonic is portable: there's no installer, and everything it needs stays in its own
folder. To remove it, quit it and delete the folder.

It needs 64-bit Windows 10 or 11. So far it has only been tested on Windows 10; reports
from Windows 11, ARM-based PCs (with 64-bit x64 Python), high-DPI displays and multiple
monitors are very welcome. Windows 8.1 and older, and 32-bit Windows, aren't supported
by its Python and Qt versions.

1. Download or clone this repository to a normal local folder. A name like
   `scopesonic-portable` makes it clear that the folder is the app.
2. Install **64-bit Python 3.14** (the regular build, not free-threaded) from
   python.org, including the Python launcher. To use another version (3.11 or later),
   change `py -3.14` in `1 - Windows setup (run first).bat`.
3. Double-click **`1 - Windows setup (run first).bat`**. You only need to do this once. It
   creates a private Python environment (`.venv`) in the folder, downloads the libraries
   scopesonic needs, and starts scopesonic. Internet access is needed for this step.
   The first run downloads a few hundred MB of libraries and can sit quietly for a few
   minutes on a slow connection. The folder grows to roughly 800 MB. Leave its window
   open while scopesonic runs: closing it closes scopesonic too.
4. Select your playback device in scopesonic and play some Windows audio.
   Start with a browser or music player to verify capture.

After that, start scopesonic with **`2 - Windows launch scopesonic.vbs`**. It opens scopesonic
without a console window, and you can make a desktop shortcut to it. Run
`1 - Windows setup (run first).bat` again after updating scopesonic, or if it won't start: it
rechecks the libraries and shows diagnostic output.

scopesonic uses a tool-window style, so it has no normal Windows taskbar button
or Alt+Tab entry. A **system-tray icon** (possibly in the tray's hidden-icons
arrow) provides Show scope, Hide scope, and Quit. Left-click the tray icon to show or
hide the scope. The title-strip minimize button hides to the tray;
the close button exits. Microsoft is phasing out VBScript, so if the launcher stops
working or VBScript is turned off, make a shortcut targeting
`"C:\path\to\scopesonic-portable\.venv\Scripts\pythonw.exe" -m scopesonic`, with **Start in** set
to `C:\path\to\scopesonic-portable`, instead. Substitute your actual folder paths.

The icon (a circular scope with one blue sine trace) is drawn by the program itself. For a
desktop shortcut, right-click the shortcut, choose **Properties**, then **Change Icon**, and
pick `docs\icons\scopesonic.ico`. To regenerate the icon files, run
`.venv\Scripts\python.exe -m scopesonic.ui.icon docs\icons`.

Closing scopesonic, or choosing Quit from the tray, ends the program. Hiding it to the
tray stops rendering and stats updates until you show it again, but audio capture keeps
running so the trace is current as soon as it reappears.

## Run on Linux

scopesonic is portable on Linux too: everything it needs stays in its own folder. It
listens to what an output is playing through PipeWire or PulseAudio, which most current
desktops use. Linux support is new. It has been tested on Fedora 45 with the MATE desktop
(X11) and in a nested Wayland session, but not yet on other distributions or on GNOME or
KDE, so how the window behaves there isn't known yet. Reports are very welcome.

On Linux, Studio is a normal desktop window: your desktop draws its title bar and borders,
you move and resize it as usual, and it has a taskbar and Alt+Tab entry. Minimize goes to
the taskbar and the close button quits. Compact and Circular stay frameless and have no
taskbar entry; drag anywhere on the face to move (the window system does the moving, which
also works under Wayland), and Shift+drag to resize. Stay on top works on X11, but Wayland
lets the desktop ignore it. The tray icon works where the desktop shows one.

Under **Wayland** the desktop, not scopesonic, decides where a window goes, so scopesonic
can't restore its position or keep its place when you change modes; the window opens
wherever the desktop puts it. GNOME also draws no title bar for apps, so Studio's title bar
may look different from your other windows, and GNOME shows tray icons only with its
AppIndicator extension. If you prefer the exact X11 behavior, run
`QT_QPA_PLATFORM=xcb ./scopesonic.sh` to start scopesonic through XWayland.

You need Python 3.11 or newer with venv support (on Debian, Ubuntu and Kali:
`sudo apt install python3-venv`; Fedora includes it with `python3`), and internet access
for the first run.

1. Download or clone this repository to a normal local folder.
2. In that folder, run **`./scopesonic.sh`** (or `bash scopesonic.sh` if the file isn't
   executable). The first run creates a private Python environment (`.venv-linux`) in the
   folder, downloads the libraries scopesonic needs (about 100 MB), and starts
   scopesonic. It can take a few minutes on a slow connection, and the folder grows to
   roughly 350 MB. After that, the same command starts scopesonic right away. Keep the
   terminal open while scopesonic runs: closing it closes scopesonic too.
3. Select an output in scopesonic and play some audio. Each output appears as
   "Monitor of ...", and the default one is selected for you.

## Updating and removing scopesonic

**Updating:** put the new version in a folder and run its setup again:
`1 - Windows setup (run first).bat` on Windows, or `./scopesonic.sh` on Linux (it fetches new or
changed libraries by itself). Your settings carry over, because they're stored outside the
folder and shared by every copy and version. Once the new one works, delete the old folder.

**Removing:** quit scopesonic and delete its folder. That removes the program and its
private Python environment. Two things stay behind:

- Your saved settings (colors, size, position and so on). They're small and harmless. To
  forget them too, on Windows run `reg delete HKCU\Software\scopesonic /f` in a Command
  Prompt, or on Linux run `rm -r ~/.config/scopesonic`. Every copy and version shares
  these settings, so this resets all of them.
- Python, which you installed yourself. Remove it the usual way if you no longer need it.

## Running several copies

Launch again to open another scope, for example one in each corner of the screen. Each
running copy is numbered in the order it claims a slot, has its own tray icon ("#2" and
so on in the tooltip), and remembers its own mode, position and settings. The next time
you launch that many copies, each picks up the settings of its slot.

## ASIO and audio interfaces

WASAPI loopback observes the Windows playback mix for the selected device.
Selecting an audio interface does **not** turn this into an ASIO output tap. A DAW
using an ASIO driver can bypass that Windows mix, so its audio may not appear.
Hardware direct monitoring likewise is not part of the Windows playback mix.
scopesonic does not open or alter your ASIO driver settings.

To see a DAW's output, route it through a DAW-side audio send or a virtual routing
arrangement that exposes the signal to a capture endpoint. Do not assume your
interface has a hardware loopback endpoint. For a first test, use ordinary Windows
playback; if the DAW holds the device exclusively, close it while testing. Audio
routed to another device (such as HDMI) is not included.

## Controls

- **Mode:** Studio has the full controls and labeled axes. Compact is a small
  rectangular scope. Circular is a round scope with a glowing
  rim and a clean face (no rings or crosshairs); the trace still shows time horizontally and amplitude
  vertically (it is not a polar or stereo vectorscope).
- **FPS:** 1 retains the original snapshot behavior. Try 30 FPS for a live view,
  or 60 FPS for faster refresh. Actual cadence depends on CPU, Windows scheduling,
  and audio delivery. Time zoom remains independent of refresh rate.
- **Stay on top:** toggle whether the scope stays above ordinary windows.
- **System stats:** optional small overall CPU and RAM percentages, plus network
  receive (↓) and send (↑) throughput. Updates every **two seconds**, independently
  of audio FPS and Freeze. Toggle it in Studio or the right-click menu; the choice
  is saved. Figures describe the machine running scopesonic.
  Network throughput is aggregated across interfaces, not a percentage of link
  capacity; VPN/virtual adapters may count the same traffic more than once.
  K/M/G represent binary multiples of bytes per second. The first sample appears
  after two seconds. Monitoring needs `psutil`, included in requirements.txt.
- **Compact / Circular interaction:** drag anywhere on the face to move;
  **Shift+drag** to resize (drag to the right to enlarge a circle). Right-click
  for modes, channels, refresh rates, colors, auto gain, freeze, stay-on-top, size
  presets, and Close.
  Choose **All settings (Studio)** to return to the full controls.
  Compact and Circular share one size: a circle's diameter becomes Compact's width,
  with a height of half that. Studio keeps its own size.
- **Time in ms:** duration across the entire graph, 0.5–50 ms. Mouse wheel over
  the graph zooms the same setting. Defaults to 5 ms.
- **Gain:** vertical zoom, independent of playback volume. At 4× gain the Studio
  amplitude axis spans ±0.25, so it always reads the true level as a fraction of full
  scale (FS). Anything outside the view is clipped visually, not changed in playback.
- **Auto** (next to gain, on by default): picks the largest round gain (0.5×, 1×, 2×,
  5×, 10× or 20×) at which recent audio still fits the view, so the amplitude axis
  always spans a round range such as ±1, ±0.5 or ±0.2, and its labels change in
  steps instead of drifting. It follows louder audio at once and zooms back in only
  after the audio has stayed quieter for a couple of seconds, and it holds steady
  during silence. The gain box shows the automatic value, and the axis title reads
  "Amp (FS, auto)" while Auto is on. Turning Auto off restores the gain you set by hand.
- **Left / Right / Mix / Stereo / XY:** channel display. Mix averages channels and
  may cancel opposite-phase content. Stereo displays the first two channels.
  **XY** plots the left channel across and the right channel up, as an
  oscilloscope's XY mode does: stereo music shows as a cloud whose width reflects the
  stereo width, and oscilloscope music draws its pictures. The time setting becomes
  the trace length (10–20 ms suits most material), and Studio's axes switch to Left
  and Right on equal scales. A mono output draws a diagonal line.
- **Trigger:** align the beginning near a recent rising zero crossing. Uses
  the first displayed channel. Falls back to the newest window when no crossing
  exists; complex music will not necessarily look stable. Not used in XY.
- **Freeze:** hold the current snapshot. Time zoom and gain still work.
- **Theme:** Volt neon, Cyberpunk, Amber CRT, Ice, Matrix, Night Owl, Cobalt2, Paris,
  Vaporwave Sunset, Molokai, Omni, Emerald Synth, Dracula, Nord, Mezcal, or Custom.
- **Colors…:** opens one settings dialog with buttons for the background, each
  trace, and the circular face's outline (which follows the left trace unless you
  untick "Circle outline matches the left trace"). Pick colors, then press OK in the settings dialog to apply them; Cancel
  leaves the previous scheme intact. Uses non-native Qt color pickers, and opens
  after the right-click popup releases its mouse grab.
- **Controls:** hide the settings for a cleaner, more compact view.
- Drag the title strip to move; drag any edge or corner to resize. (On Linux, Studio's
  title bar and borders come from your desktop, and you use those.)
- **Refresh outputs:** retry capture or update the selection. If you plug in a
  new interface and it does not appear, restart scopesonic; PortAudio's device
  enumeration may remain cached for the lifetime of the process. This applies to
  Windows; on Linux the list refreshes live.

The window's position, each mode's size, the selected mode, refresh rate, stay-on-top choice,
colors, device preference, time zoom, gain, auto gain and channel settings
are saved when scopesonic closes: on Windows under `HKEY_CURRENT_USER\Software\scopesonic`,
on Linux in `~/.config/scopesonic/scopesonic.conf`.
Extra copies save under `instance1`, `instance2` and so on inside that key or file.

## Seeing a couple of cycles

Use `window_ms = 2000 / frequency_Hz` for approximately two cycles:

| Tone | Window |
| --- | --- |
| 100 Hz | 20 ms |
| 440 Hz | 4.55 ms |
| 1 kHz | 2 ms |

This is manual time zoom, not pitch-tracking auto-zoom. Music has overlapping
frequencies and doesn't always have a single repeating cycle. scopesonic samples
the recent waveform at the selected refresh rate; it is not an overview of all
audio between updates. Timer timing is approximate, not a precision measurement
clock. The capture buffer retains recent audio across refreshes, allowing longer
time windows even at high FPS. If capture stops delivering audio for half a
second, the trace clears (unless frozen).

## Optional standalone EXE

On **Windows**, in this folder after setup:

```bat
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --windowed --name scopesonic --paths . --collect-all pyaudiowpatch scopesonic\__main__.py
```

The result is `dist\scopesonic.exe`. Building the Windows executable from Linux
is not supported by this workflow.

## Development

```text
scopesonic/
  __init__.py           version and product name
  app.py                startup and shutdown
  settings.py           where settings are saved, and the move from older names
  capture/              audio capture, one backend per platform
    core.py             Capture, the window's one view of capture
    backend.py          what a platform backend provides, and picking one
    buffer.py           the rolling buffer of recent audio
    windows.py          Windows: WASAPI loopback
    linux.py            Linux: PipeWire and PulseAudio monitors
  instances.py          slots that let several copies run together
  signal_processing.py  picks the window to display, and the trigger
  system_stats.py       CPU, RAM and network sampling
  themes.py             color themes
  ui/
    main_window.py      the window: connects everything below
    controls.py         settings panel, and loading and saving its values
    plot_view.py        rectangular face (Studio, Compact)
    round_view.py       circular face
    chrome.py           the window frame: flags, moving and resizing (frameless or native)
    gestures.py         wheel zoom on the faces, and hands drag and resize to the chrome
    icon.py             the app icon, drawn in code (also writes the .ico and .png files)
    color_dialog.py     custom color editor
tests/                  run offscreen with synthetic audio
```

Audio flows one way: `Capture` fills a rolling buffer on its own thread, then on each
timer tick `ScopeWindow` reads it, `snapshot()` picks the window to draw, and the faces
draw it.

Set up on Linux or Windows, then run the tests and linter from the project folder:

```text
python -m venv .venv
.venv/bin/pip install -e ".[dev]"     (Windows: .venv\Scripts\pip)
.venv/bin/python -m unittest
.venv/bin/ruff check .
```

The tests run anywhere, using a fake capture source and no display. They can't cover
real WASAPI capture, window masking or desktop
interaction. Check those on Windows: browser playback, silence, switching outputs,
drag and resize, the circular clip, hiding to the tray, closing (the process should
leave Task Manager) and running two copies.

**Common changes:**
- **Add a color theme:** add a line to `PRESETS` in `themes.py`: a background, a left and
  a right color, and optionally a fourth color for the circular face's outline. The
  tests check that each theme is dark and that its traces are readable and distinct.
- **Add a release:** update `__version__` in `scopesonic/__init__.py` and `CHANGELOG.md`.
- **Name style:** the product is always `scopesonic`, all lowercase.

---

Several color themes use colors from the Gogh collection of terminal color schemes
(<https://github.com/Gogh-Co/Gogh>).

*scopesonic is free software under the GPL-3.0-or-later license.*
