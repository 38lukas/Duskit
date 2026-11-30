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


