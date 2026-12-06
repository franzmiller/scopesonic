# TODO

Open bugs and planned changes. Once the project is on GitHub, these can move to GitHub
Issues. Remove an item once it's confirmed on Windows; `CHANGELOG.md` keeps the history.

| ID | Type | Summary | Status |
|---|---|---|---|
| 1 | Bug | Color window opens behind the scope | Fixed in 3.3.0, needs Windows check |
| 2 | Bug | Changing mode moves the window | Fixed in 3.3.0, needs Windows check |
| 3 | Bug | Right signal uses the left signal's color | Fixed in 3.3.0, needs Windows check |
| 4 | Change | Rename skins to modes | Done in 3.3.0, needs Windows check |

## Windows checks

- **1:** the color window and picker open in front with focus, with Stay on top on and off,
  from every mode. Offscreen tests can't check window stacking.
- **2:** move the widget and change mode: it stays put. Near the right or bottom screen edge,
  a larger mode shifts only enough to fit. The position survives a restart.
- **3:** Left, Right and Mix each use their own color, in Studio, Compact and Circular.
- **4:** the right-click menu says "Mode", and your selected mode carries over from 3.2.0.
