# PLAN
Max 80 lines. Tasks and "See" per milestone: `docs/milestones/<phase>.md`. Tests and green checks are implied everywhere.

**Status:** M09 done: Duskit can be dragged and thrown, also across monitors.
**Next step:** M10.

## Milestones
**A. Creature** (`docs/milestones/A.md`)
- [x] M01 Project runs
- [x] M02 One-command checks
- [x] M03 Duskit on screen
- [x] M04 Duskit looks alive
- [x] M05 First exe
- [x] M06 Stands on the taskbar
- [x] M07 Walks
- [x] M08 Falls and bounces
- [x] M09 Drag and throw
- [ ] M10 Tray
- PAUSE 1: user tries the creature
**B. Character** (`docs/milestones/B.md`)
- [ ] M11 Expressions
- [ ] M12 Petting
- [ ] M13 Speech bubble
- [ ] M14 Moods
- [ ] M15 Sleeps
- [ ] M16 Panics
- [ ] M17 Grumpy at night
- [ ] M18 Low CPU use
**C. Good desktop citizen** (`docs/milestones/C.md`)
- [ ] M19 Game mode
- [ ] M20 Settings
- [ ] M21 System integration
**D. AI (Ollama already running)** (`docs/milestones/D.md`)
- [ ] M22 Chat window
- [ ] M23 Real answers
- [ ] M24 Answers move Duskit
- [ ] M25 AI reactions
- [ ] M26 Memory
- [ ] M27 Memory window
- [ ] M28 AI-aware game mode
**E. Ollama lifecycle** (`docs/milestones/E.md`)
- [ ] M29 Status
- [ ] M30 Auto start and stop
- [ ] M31 Install help
- [ ] M32 Model download
- PAUSE 2: user tries the chat
**F. Ship** (`docs/milestones/F.md`)
- [ ] M33 Self-test
- [ ] M34 Done

## Decisions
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
- D14 **Click-through:** window mask drawn from the creature silhouette (+3 px for smooth edges), not `WS_EX_TRANSPARENT` toggling; no cursor polling, testable without a real cursor. One precomputed mask per facing: the union of all breathing shapes, walk tilts and squash/stretch steps, swapped only when the facing (or the DPR) changes. Keep `SQUASH_DEPTH` at 0.10; from 0.12 the mask swallows clicks in gaps.
- D15 **Animation:** pure `core/animation.py` turns Clock + Rng into a Pose; a ~30 fps QTimer in `ui/frame_driver.py` feeds it to the window.
- D16 **Look:** own species, a dusk salamander, not based on an existing character. Art in `ui/creature_art.py` on a 100 x 100 canvas, window in `ui/creature_window.py`.
- D17 **Packaging:** `pyside6-essentials` instead of full PySide6; the spec filters unused Qt files. Icon rendered from the creature art by `scripts/make_icon.py`; rerun it when the look changes.
- D18 **Position:** pure math in `core/geometry.py`. Anything that moves Duskit uses `ScreenTracker.move_to()`, which records the settled position, because Windows may move the window first when a monitor is unplugged. Movement starts from `ScreenTracker.settled`, never from the window position. While airborne, `refresh()` keeps the height and only fixes x; the floor is read every frame from `floor_y()`.
- D19 **Behavior:** pure state machine in `core/behavior.py`, one handler per `Mode`; new states add a handler. Steps are capped at 0.1 s so a stall or sleep can't teleport Duskit. Falls and throws start with `Behavior.drop(x, y, vx, vy)`.
- D20 **Physics:** pure `core/physics.py`, equal substeps of at most 1/240 s; only downward motion counts as a floor hit. The Animator blends squash with breathing.
- D21 **Drag and throw:** 6 px threshold, grab point stored at press; the window emits `clicked` below the threshold (for M12). `core/throwing.py` measures the throw, capped at 2400 px/s; a pause over 80 ms before release is no throw. A watchdog reads only the physical primary button (`sensors/mouse.py`), so a lost release can't leave Duskit hanging.
- D22 **Flight across screens:** `core/flight.py`. A screen whose floor is above Duskit is a wall; true gaps (no screen in between) are hopped. Floor and walls are looked up every physics substep. Off a seam Duskit eases at 240 px/s; misses over 160 px clamp at once.
