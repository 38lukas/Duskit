# PLAN
Each milestone has small tasks and a **See**: what you can look at when it is done. Tests and green checks are implied everywhere (CLAUDE.md).

## Decisions
Choices that fill gaps in the brief or deviate from it:
- D1 **Order:** vertical slices, not layers. Core logic arrives with the feature that shows it. First exe at M05, since packaging problems are costly to find late.
- D2 **Model:** `ministral-3:3b` (3.0 GB, instruct). Not a thinking model, so it avoids the "`format` ignored when `think=false`" bugs reported for qwen3.5 (ollama #14645) and gemma4 (#15260); both closed, but users may run older Ollama. For configured thinking models send `think: false`. Compare models in M23.
- D3 **Own CPU load:** inference could trigger Duskit's own panic. Ignore CPU samples during a request and for 10 s after.
- D4 **Privacy:** reject Ollama cloud models (they leave the PC). httpx uses `trust_env=False`, so no proxy.
- D5 **Model size:** not available locally before a pull, and we don't query the registry. Built-in size for known models, otherwise "unknown" until pull progress reports it.
- D6 **Async:** one background thread with an asyncio loop for httpx. Results return via Qt signals.
- D7 **Job Object:** holds only our `ollama serve`, never winget or the installer. Probe again after an install: the installer may start Ollama itself, then it isn't ours to stop.
- D8 **Timeouts:** 60 s cold (model loading), 15 s warm.
- D9 **Monitors:** Duskit walks within one screen and changes screens by drag or throw.
- D10 **Click:** petting waits for the double-click interval. Moving past the drag threshold is a drag.
- D11 **Language:** Duskit always speaks English (lines, prompts, memory), even when the user writes German; small local models do better in English. UI texts come from one EN/DE table, switchable in settings.
- D12 **Fullscreen:** foreground window rect vs its monitor, plus window class to exclude the desktop. Duskit hides for any fullscreen app, video included.
- D13 **Name:** Duskit everywhere; package and exe are lowercase `duskit`. Creature name stays configurable.

# A. Creature

## M01 Project runs
- [ ] pyproject, Python 3.12 pin, `uv.lock`, .gitignore
- [ ] Package skeleton; remove `.gitkeep` files as folders fill
- [ ] `__main__.py` with `--version`

**See:** `uv run duskit --version`

## M02 One-command checks
- [ ] ruff, mypy strict, pytest and coverage config
- [ ] import-linter contracts for `core` and `ports`
- [ ] `packaging/build.ps1 -CheckOnly`, stops at first failure
- [ ] .vscode: launch, tasks, settings, extensions

**See:** a green run; a forbidden import turns it red

## M03 Blob on screen
- [ ] Small frameless, translucent, topmost window, no taskbar entry
- [ ] Never takes focus
- [ ] QPainter blob
- [ ] Transparent pixels pass clicks
- [ ] Right-click menu: Quit

**See:** a blob over your windows; clicks beside it go through

## M04 Blob looks alive
- [ ] Clock and Rng ports, frame timer
- [ ] Blinking at random intervals
- [ ] Eyes follow the cursor
- [ ] Breathing squash and stretch

**See:** it blinks and watches your mouse

## M05 First exe
- [ ] PyInstaller spec: onedir, windowed, icon
- [ ] Build step in build.ps1
- [ ] Leave out unused Qt modules

**See:** double-click `dist/duskit/duskit.exe`

## M06 Stands on the taskbar
- [ ] Ground = bottom of `availableGeometry()`
- [ ] React to DPI, resolution and taskbar changes
- [ ] Monitor unplugged: move to the nearest screen

**See:** Duskit stays on the taskbar when you change scaling

## M07 Walks
- [ ] Pure state machine: idle, walk
- [ ] Walk, stop, turn at screen edges; window moves along
- [ ] Walk animation and facing

**See:** Duskit wanders along the taskbar

## M08 Falls and bounces
- [ ] Pure physics: gravity, bounce, walls
- [ ] Fall state, landing squash
- [ ] Start by dropping in from the top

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

## PAUSE 1: user tries the creature

# B. Character

## M11 Expressions
- [ ] Emotion enum in core
- [ ] One face per emotion, smooth blending
- [ ] `--demo` cycles through them

**See:** `uv run duskit --demo`

## M12 Petting
- [ ] Click = pet (D10)
- [ ] Happy face and small hop

**See:** Duskit enjoys a click

## M13 Speech bubble
- [ ] Bubble follows Duskit, stays on screen, fades out
- [ ] Talk state
- [ ] English fallback lines per event
- [ ] Pet triggers a line

**See:** Duskit talks when petted

## M14 Moods
- [ ] energy, boredom, affection, stress (0-100) change over time and by events
- [ ] Moods steer behavior and expression
- [ ] `--debug` overlay

**See:** values change live; a bored Duskit acts bored

## M15 Sleeps
- [ ] Idle-time sensor (Win32)
- [ ] Sleep state and animation; wake on input

**See:** leave the PC alone, Duskit dozes off

## M16 Panics
- [ ] CPU/RAM sensor off the UI thread
- [ ] Panic on sustained high CPU, with hysteresis

**See:** load the CPU, Duskit panics

## M17 Grumpy at night
- [ ] Time-of-day rule (23:00-05:00), debug time override
- [ ] Unprompted lines, 10-minute cooldown

**See:** set a late time, Duskit gets grumpy

## M18 Low CPU use
- [ ] Frame rate per state: active, idle, asleep, hidden
- [ ] Script measuring the exe's idle CPU

**See:** measured idle CPU under 2%

# C. Good desktop citizen

## M19 Game mode
- [ ] Fullscreen sensor (D12)
- [ ] Hide; resume 10 s after it closes

**See:** fullscreen video hides Duskit, then Duskit returns

## M20 Settings
- [ ] Validated settings file in the app folder, corrupt-file recovery
- [ ] Window from tray: name, personality, UI language, model
- [ ] Reject cloud models (D4)

**See:** switch to German, the menus change; rename Duskit

## M21 System integration
- [ ] Mute in tray
- [ ] Opt-in autostart
- [ ] Rotating logs

**See:** mute works; Duskit starts at login if enabled

# D. AI (Ollama already running)

## M22 Chat window
- [ ] Double-click, tray or right-click menu opens chat
- [ ] Right-click menu matches the tray
- [ ] Brain port with fallback brain

**See:** chat with prewritten answers

## M23 Real answers
- [ ] Pydantic schema: say, emotion, action, remember; sent as `format`
- [ ] `/api/chat` client (D4, D6, D8); prompt with name, personality, English only (D11)
- [ ] Validate; timeout or bad output gives a fallback line
- [ ] Fake-server tests: success, timeout, bad JSON, missing model
- [ ] `ollama` test; compare models (D2)

**See:** Duskit really answers

## M24 Answers move Duskit
- [ ] Emotion sets the face, action sets the behavior
- [ ] Thinking indicator
- [ ] One request at a time, cancellable

**See:** "go to sleep" makes Duskit sleep

## M25 AI reactions
- [ ] AI lines for petting and notable events
- [ ] Unprompted ones share the M17 cooldown
- [ ] Ignore own CPU load (D3)

**See:** varied lines when petted

## M26 Memory
- [ ] Versioned JSON, max 20 facts (oldest out), atomic writes, corrupt-file recovery
- [ ] `remember` saves; facts go into the prompt

**See:** Duskit knows your name after a restart

## M27 Memory window
- [ ] View and delete facts from the menu

**See:** delete a fact, Duskit forgets it

## M28 AI-aware game mode
- [ ] Cancel requests, unload model (`keep_alive: 0`), block AI calls

**See:** `ollama ps` is empty during fullscreen

# E. Ollama lifecycle

## M29 Status
- [ ] Probe 127.0.0.1:11434, verify it is Ollama
- [ ] Find ollama.exe: PATH, then default folder
- [ ] Status in tray

**See:** tray shows running, stopped or not installed

## M30 Auto start and stop
- [ ] Hidden `ollama serve` with `OLLAMA_HOST=127.0.0.1:11434`; poll with timeout, Duskit visible meanwhile
- [ ] Job Object (D7); on exit stop only our own
- [ ] Tests: reused, started, missing, crashed

**See:** Ollama starts with Duskit and is gone after a force-kill

## M31 Install help
- [ ] Setup window, consent first; Duskit stays usable
- [ ] winget install, else open the official download page
- [ ] Probe again afterwards (D7)

**See:** setup window with a debug flag simulating "missing"

## M32 Model download
- [ ] Ask with size (D5)
- [ ] Pull with progress and cancel
- [ ] Interrupted-pull test, retry

**See:** progress bar, then Duskit answers

## PAUSE 2: user tries the chat

# F. Ship

## M33 Self-test
- [ ] `--self-test <file>`: Qt, assets, settings; JSON report and exit code
- [ ] build.ps1 runs it on the finished exe

**See:** full build ends with a green report

## M34 Done
- [ ] README: setup, development, building, architecture
- [ ] Verify the exe without a Python installation
- [ ] Honest list of unverified items, short manual checklist

**See:** README and checklist
