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

