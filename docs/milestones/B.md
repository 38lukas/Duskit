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

