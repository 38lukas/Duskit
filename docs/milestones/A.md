# A. Creature

## M01 Project runs
- [x] pyproject (D13, version 0.1.0), Python 3.12 pin, `uv.lock`, .gitignore
- [x] Package skeleton; remove `.gitkeep` files as folders fill
- [x] `__main__.py` with `--version`

**See:** `uv run duskit --version`

## M02 One-command checks
- [x] ruff, mypy strict, pytest and coverage config
- [x] import-linter contracts for `core` and `ports`
- [x] `scripts/check.ps1`: ruff, mypy, import-linter, pytest; stops at first failure; one line per passing step; on failure only relevant output, max 60 lines
- [x] .vscode: launch, tasks, settings, extensions

**See:** a green run; a forbidden import turns it red

## M03 Duskit on screen
- [x] Small frameless, translucent, topmost window, no taskbar entry
- [x] Never takes focus
- [x] QPainter creature
- [x] Transparent pixels pass clicks
- [x] Right-click menu: Quit

**See:** Duskit over your windows; clicks beside it go through

## M04 Duskit looks alive
- [x] Clock and Rng ports, frame timer
- [x] Blinking at random intervals
- [x] Eyes follow the cursor
- [x] Breathing squash and stretch

**See:** it blinks and watches your mouse

## M05 First exe
- [x] PyInstaller spec: onedir, windowed, icon
- [x] `packaging/build.ps1`: check.ps1, then PyInstaller
- [x] Leave out unused Qt modules

**See:** double-click `dist/duskit/duskit.exe`

## M06 Stands on the taskbar
- [x] Ground = bottom of `availableGeometry()`
- [x] React to DPI, resolution and taskbar changes
- [x] Monitor unplugged: move to the nearest screen

**See:** Duskit stays on the taskbar when you change scaling

## M07 Walks
- [x] Pure state machine: idle, walk
- [x] Walk, stop, turn at screen edges; window moves along
- [x] Walk animation and facing

**See:** Duskit wanders along the taskbar

## M08 Falls and bounces
- [x] Pure physics: gravity, bounce, walls
- [x] Fall state, landing squash
- [x] Start by dropping in from the top

**See:** Duskit drops in and bounces

## M09 Drag and throw
- [ ] Dragged state with threshold (D10)
- [ ] Throw velocity from recent mouse movement
- [ ] Land on the screen where it ends up (D9)

**See:** throw Duskit around, also across monitors

## M10 Tray
- [ ] Icon with show/hide and quit
- [ ] UI text table EN/DE, default from Windows language (D11)
- [ ] Single instance

**See:** control Duskit from the tray; a second start does nothing


