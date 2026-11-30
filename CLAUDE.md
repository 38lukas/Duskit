# Duskit
Windows 11 desktop creature ("Duskit") on the taskbar, with a local Ollama personality. Repo root = project root.

**Core principle:** AI is the personality, not the brain. Deterministic code does movement, moods and reactions. The LLM only returns a short line, an emotion, an action and an optional fact to remember. Everything works without Ollama.

**Duskit:** original dusk salamander (frilled fins, big shiny eyes, glowing tail tip) drawn in code, no external art. Slightly sarcastic, warm underneath, always speaks English, max 120 characters per line. The UI is available in English and German.

## Workflow
- `docs/PLAN.md`: status, decisions, next step. Tasks: `docs/milestones/<phase>.md`; read only the current milestone's section.
- Do one milestone per request unless given a range. Never pass a `PAUSE` without the user's OK.
- Loop: `worker` builds, `reviewer` checks, worker fixes. Repeat until PASS (max 3 rounds, then ask the user).
- After PASS: tick the boxes in both files, update Status and Next step in `docs/PLAN.md`, add new decisions, add one short line to `docs/CHANGELOG.md`, tell the user how to see it and suggest the commit message `M07: <title>`, stop. Never commit or push: the user always commits.
- `docs/CHANGELOG.md`: new version when a phase starts (also in pyproject); fixes and small changes go under the active version. Edit the top only, don't read the rest.

## Token efficiency
- This file max 60 lines, `docs/PLAN.md` max 80.
- While working, run only affected tests. The full check runs once per review round, by the reviewer.
- Search before reading. Don't reread unchanged files. Keep summaries short.
- RTK compresses `git` and `uv run` output in Bash. Don't chain them with `cat` or `head` (blocked); use Read. For raw output: `rtk bypass <cmd>`.
- Modules focused, ideally under 250 lines.

## Stack
Python 3.12, uv, src layout, committed lockfile. PySide6, httpx, pydantic v2, pydantic-settings, psutil, platformdirs. Dev: pytest, pytest-qt, pytest-cov, ruff, mypy strict, import-linter, PyInstaller. No other runtime dependency without asking.

## Layout (`src/duskit/`)
`__main__.py` entry, CLI flags | `app.py` all wiring | `core/` pure logic | `ports/` Protocols (Clock, Rng, Sensors, Brain, MemoryStore) | `ai/` Ollama | `sensors/` Win32, psutil | `storage/` settings, memory | `ui/` Qt | `assets/` fallback lines, icon

## Rules
- `core` and `ports` never import Qt, httpx, psutil, ctypes or Win32 code (import-linter).
- Inject time and randomness. No global mutable state.
- Never block the UI thread.
- Privacy: no telemetry. AI requests go only to 127.0.0.1. Never read window titles, keystrokes or screen contents. Never log chat or memory text.
- Every behavior ships with its test (UI via pytest-qt). Default tests need no Ollama, network or GPU; real-Ollama tests are marked `ollama` and skipped. `core/` coverage >= 90%.
- Never weaken a test to make it pass.

## Commands (from the milestone in brackets)
- Run: `uv run duskit` (M01)
- Affected tests: `uv run pytest -q <paths>` (M02)
- Full check: `powershell -File scripts/check.ps1` (M02)
- Build: `powershell -File packaging/build.ps1` (M05)
