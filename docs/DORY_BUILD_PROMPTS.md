# Dory: 50-Prompt Build Playbook (Phase 1)

**Target:** Windows 11 laptop, 8 GB RAM, no GPU, free-tier cloud LLM
**Source plan:** `dory_readme.md`
**Prepared:** December 2026

---

## How to use this file

1. Create an empty folder `dory`, put `dory_readme.md` in `dory/docs/`, and put this file in `dory/docs/` too.
2. Run the prompts in order, **one prompt per agent turn**. Never paste a whole wave at once.
3. Whenever you open a new chat or switch agents, paste the **Resume Block** first.
4. The last prompt of each wave is a **VERIFY** prompt. Run it in a **fresh chat**, ideally with a different model, so the builder does not grade its own work.
5. Do not start the next wave until the verdict is `PASS`. On `FAIL`, use the **Fix Block**.
6. Do the steps marked **YOU** yourself. An agent cannot record your voice or confirm what you see on screen.

| Wave | Prompts | Outcome | Milestone |
|---|---|---|---|
| 0 | 1–5 | Source of truth and scaffold | Setup |
| 1 | 6–12 | Daemon, database, kill-switch | M1 |
| 2 | 13–18 | Mic, VAD, wake word, speech-to-text | M2 |
| 3 | 19–25 | Owner voice gate | M2 |
| 4 | 26–33 | Planner, policy, MCP tools | M3 |
| 5 | 34–38 | RAG memory | M3 |
| 6 | 39–45 | Approvals, browser, UI fallback | M4 |
| 7 | 46–50 | Hardening and release | M4 |

## Changes to the original plan for your laptop

These are written into the prompts. Read them once.

| Original plan | Change | Reason |
|---|---|---|
| Windows Service or Task Scheduler | **Task Scheduler at logon only** | A Windows Service runs in an isolated session and cannot reliably use your mic, tray or desktop windows. |
| SpeechBrain or generic ECAPA-TDNN | **ECAPA-TDNN exported to ONNX** | Avoids loading PyTorch into 8 GB of RAM. |
| Anti-spoof blocks clones and replays | **Anti-spoof is one signal only** | Small models such as AASIST-L are trained mainly on synthetic speech and may miss replays of your real voice. Risky actions need an on-screen click. |
| Any tool-calling LLM | **Cloud API with minimal, redacted context** | Google may use free-tier prompts to improve its products. |
| MCP `2026-07-28` | **`mcp>=2,<3`, class `MCPServer`** | Python SDK 2.0 renamed `FastMCP`. Agents trained on older code will get this wrong. |
| openWakeWord | **ONNX runtime, custom model trained in Colab** | Windows has no modern TFLite support, and the official training notebook no longer runs cleanly. |
| 4-week PoC | **Treat 4 weeks as optimistic** | Gate progress on VERIFY results, not on dates. |

---

## Resume Block (paste at the start of every new chat or agent)

```text
You are continuing an existing project called Dory. Do not rely on memory or assumptions.
1. Read in this order: AGENTS.md, SPEC.md, STATE.md, DECISIONS.md, ARCHITECTURE.md, SCHEMAS.md.
2. Run: git status, git log --oneline -15, uv run pytest -q
3. Reply with: (a) current wave and next prompt number from STATE.md, (b) what is done,
   (c) any mismatch between STATE.md and the actual code or tests.
Do not write or change any code in this reply. Wait for my next prompt.
```

## Fix Block (paste when a VERIFY prompt returns FAIL)

```text
Read AGENTS.md, STATE.md and the latest report in docs/verification/.
Fix ONLY the failed items, one at a time. For each: state the root cause, make the smallest fix,
add a test that failed before and passes now, and run the full test suite.
No new features, no refactoring of passing code. Never weaken or delete a test to make it pass.
Update STATE.md, commit, then tell me to re-run the VERIFY prompt.
```

---

# Wave 0: Foundation

### Prompt 1: Create the source of truth
```text
Read docs/dory_readme.md and docs/DORY_BUILD_PROMPTS.md completely. Write no application code.
Run git init and create these files in the repo root.

AGENTS.md, containing exactly these rules:
1. SPEC.md is the authority on what to build. Never add, drop or change a requirement without my written approval.
2. Before any task, read AGENTS.md, SPEC.md and STATE.md.
3. Do only the current prompt. Do not start the next one.
4. Never invent a library, API, CLI flag, model name or file path. Check the installed package source, --help or official docs first. If you cannot verify it, say so and stop.
5. No unvalidated shell strings. No shell=True, eval or exec. Every tool argument goes through a Pydantic model.
6. The voice pipeline fails closed: any error means nothing executes.
7. Never store raw audio at runtime. Never commit secrets, voice samples, embeddings or models.
8. Never mark work DONE without pasting the command you ran and its real output.
9. Never delete, skip or weaken a test to get a pass.
10. Close-out after every prompt: run tests, update STATE.md, commit as "P<number>: <summary>", and report files changed, test output, and anything not done.
11. If a prompt conflicts with SPEC.md or reality, stop and ask.

STATE.md with: Current wave; Next prompt; a table of all 50 prompts (number, title, status TODO/IN_PROGRESS/DONE/BLOCKED, commit hash, evidence); Known issues; Manual checks waiting for me; Handoff notes (10 lines maximum).

DECISIONS.md: a numbered log (date, decision, reason, alternatives rejected). Seed it with every row of the "Changes to the original plan" table.

CLAUDE.md and .cursorrules: each only says "Follow AGENTS.md."
Commit. Show me the STATE.md table.
```

### Prompt 2: Write the specification
```text
Create SPEC.md from docs/dory_readme.md and DECISIONS.md. Give every requirement an ID and a testable acceptance criterion:
VOICE-xx (wake, speaker, spoof, STT), DMN-xx (daemon), DB-xx, PLAN-xx, TOOL-xx, MEM-xx, SAFE-xx, OBS-xx, PERF-xx.
Fix these values and label them "proposed, tune after measurement":
- Owner false rejection rate <= 10%; impostor false acceptance rate <= 1%.
- Wake word false activations <= 1 per 2 hours of background audio.
- Idle CPU <= 5%; idle RAM <= 600 MB; peak RAM <= 1.5 GB.
- End of speech to planned action <= 5 s on a normal connection.
Add a section "Out of scope for Phase 1": Android app, Tailscale/mTLS, macOS, Linux, local LLM, payments automation.
Then create ARCHITECTURE.md (the 8-stage pipeline, module map, data flow, trust boundaries) and SCHEMAS.md (all 5 database tables with column types, plus Command, Plan, PlanStep, ToolResult and Approval models).
Every item in docs/dory_readme.md must map to a requirement ID or an out-of-scope line. Show that mapping table and ask me to approve SPEC.md.
```
**YOU:** read `SPEC.md` fully and approve or correct it. Everything later is judged against it.

### Prompt 3: Check the machine and verify the stack
```text
Write scripts/check_env.py (standard library only) that reports: Windows version, CPU, total and free RAM, free disk, Python versions, git, uv, default microphone, internet access.
Run it. Then verify on official sources that each of these installs on Windows with Python 3.11: fastapi, pydantic, onnxruntime, openwakeword, faster-whisper, sounddevice, sqlite-vec, mcp (2.x), pystray, keyring, cryptography, playwright, pywinauto.
Write docs/STACK.md with package, exact version to pin, source URL and risk. Pick versions at least two weeks old. If anything fails on Windows, propose an alternative and wait for approval.
```

### Prompt 4: Scaffold the repository
```text
Using docs/STACK.md, create a uv project on Python 3.11:
dory/{core,audio,identity,stt,planner,policy,memory,tools,execution,ui}/, tests/{unit,integration,fixtures}/, scripts/, docs/verification/.
Add pyproject.toml with exact pins (only Wave 1 packages for now), ruff, mypy, pytest, pytest-asyncio and a .gitignore covering .env, *.wav, *.db, *.onnx, data/, models/.
Add scripts/check.ps1 running ruff, mypy and pytest, stopping at the first failure, and one smoke test. Runtime data lives in %LOCALAPPDATA%\Dory, never in the repo. Run check.ps1 and paste the output.
```

### Prompt 5: VERIFY Wave 0
```text
You are an auditor. Do not fix or change code. Read AGENTS.md, SPEC.md, STATE.md and docs/dory_readme.md.
Check: (1) every readme feature is in SPEC.md or out of scope; (2) SPEC.md invents nothing beyond the readme, DECISIONS.md and Prompt 2; (3) every requirement has a testable criterion; (4) SCHEMAS.md matches SPEC.md; (5) scripts/check.ps1 passes; (6) .gitignore blocks secrets and audio; (7) STATE.md matches git log.
Write docs/verification/wave-0.md with a table: check, PASS/FAIL, evidence. End with one verdict: PASS or FAIL.
```

---

# Wave 1: Daemon and audit spine (M1)

### Prompt 6: Configuration and logging
```text
Implement dory/core/config.py (Pydantic settings from %LOCALAPPDATA%\Dory\config.toml with safe defaults) and dory/core/logging.py (JSONL, rotating 5 files of 5 MB, a command_id field, automatic redaction of API keys, tokens and user home paths). Secrets are read only through keyring (Windows Credential Manager). Add scripts/set_secret.py using getpass. Test defaults, invalid config and redaction. Close out.
```

### Prompt 7: Database
```text
Implement dory/core/db.py: SQLite in WAL mode, numbered SQL migrations, and tables voice_profiles, commands, approvals, audit_log exactly as in SCHEMAS.md (memory_vectors comes in Wave 5). command_id is unique. audit_log rejects UPDATE and DELETE through triggers. Use parameterised queries only. Test migration on empty and existing databases, duplicate command_id, and the append-only triggers. Close out.
```

### Prompt 8: Command state machine
```text
Implement dory/core/state.py: states RECEIVED, GATED, TRANSCRIBED, PLANNED, AWAITING_APPROVAL, EXECUTING, VERIFYING, DONE, REJECTED, FAILED, CANCELLED. Define the legal transitions in one table. Illegal transitions raise. Every transition is saved and written to audit_log. On startup, any unfinished command becomes FAILED and is never re-executed. Test every legal and illegal transition and crash recovery. Close out.
```

### Prompt 9: Daemon and health endpoint
```text
Implement dory/core/daemon.py with asyncio and FastAPI bound to 127.0.0.1 only. GET /healthz returns version, uptime and component status. All other routes need a random bearer token stored in Credential Manager; reject unexpected Host and Origin headers. Single instance via a named mutex. Clean shutdown that cancels tasks and closes the database. Test auth, binding, single instance and shutdown. Close out.
```

### Prompt 10: Tray and kill-switch
```text
Implement dory/ui/tray.py with pystray: states idle, listening, executing, paused, error; menu Pause, Resume, Stop current action, Open logs, Quit. Add global hotkey Ctrl+Alt+Shift+D that immediately cancels all running work, terminates child processes (use a Windows Job Object) and pauses listening. Pause persists across restarts. Verify the hotkey library before using it. Test cancellation with a long-running fake task. Close out and list what I must test by hand.
```
**YOU:** press the hotkey during the fake task and confirm it stops.


### Prompt 11: Start automatically at logon
```text
Create scripts/install_task.ps1 and uninstall_task.ps1 that register a Task Scheduler task named "Dory": trigger at my logon, run only when I am logged on, standard privileges (never highest), restart on failure up to 3 times at 1-minute intervals, no execution time limit, keep running on battery, pythonw.exe so no console appears. Do not use a Windows Service. Verify each cmdlet parameter before writing it. Scripts must be safe to run twice. Close out with exact manual test steps for reboot and sleep/wake.
```
**YOU:** reboot, then sleep and wake, and open `/healthz` both times.

### Prompt 12: VERIFY Wave 1
```text
Auditor mode: change no code. Check every DMN and DB requirement in SPEC.md by running it, not by reading it.
Also: kill the process mid-command and confirm no re-execution; confirm the port is not reachable on the LAN address; search for shell=True, eval, exec and hardcoded secrets; measure idle CPU and RAM for 5 minutes. Ask me for my reboot and sleep/wake results; without them that item is FAIL.
Write docs/verification/wave-1.md (requirement ID, PASS/FAIL, evidence) and a final verdict.
```

---

# Wave 2: Hearing (M2, part 1)

### Prompt 13: Microphone capture
```text

Implement dory/audio/capture.py with sounddevice: 16 kHz mono, an in-memory ring buffer of 3 s, never written to disk. Handle device unplug, default device change, sleep/wake and microphone permission denial, with automatic reopen. All downstream code takes an AudioSource interface so tests can feed WAV files. Add scripts/mic_test.py showing a level meter. Test with fixtures. Close out.
```

### Prompt 14: Voice activity detection
```text
Add Silero VAD through onnxruntime only (no torch). Download the model with a script that pins the URL and checks SHA-256. Implement dory/audio/vad.py emitting speech_start and speech_end with 300 ms pre-roll, 800 ms end silence and a 15 s maximum. Verify the model's exact input shapes before coding. Test on silence, noise and speech fixtures. Close out.
```

### Prompt 15: Train the "hello dory" wake word
```text
Verify the current way to train a custom openWakeWord model. The official Colab notebook is outdated, so find a maintained 2026 notebook, check that it exports ONNX, and record its URL and commit in DECISIONS.md. Do not write a trainer from scratch.
Give me numbered Colab steps for the phrase "hello dory", with hard negatives: hello, dory, hello Tory, hello sorry, hello story, yellow door, hello Laurie.
Write scripts/record_samples.py so I can record 40 positive takes (near, far, quiet, fan noise) and 10 minutes of normal speech without the phrase, saved under %LOCALAPPDATA%\Dory\eval. Stop and wait for my model file.
```
**YOU:** run the Colab, record the samples, give the agent the `.onnx` path.

### Prompt 16: Integrate the wake word
```text
Implement dory/audio/wake.py loading my hello_dory.onnx with inference_framework="onnx", threshold and 2 s cooldown from config. Chain capture -> VAD -> wake word. Write scripts/eval_wake.py reporting detection rate on my recordings and false activations per hour on negatives, across thresholds 0.3 to 0.9. Run it, recommend a threshold from the data, and compare with SPEC.md. If targets are missed, say so and propose retraining; do not edit the target. Close out.
```

### Prompt 17: Speech-to-text
```text
Implement dory/stt/whisper.py with faster-whisper, device="cpu", compute_type="int8". Benchmark tiny.en, base.en and small.en on 20 commands I record (include app names, folder names and my accent): word error rate, latency and peak RAM. Pick the best model within the PERF limits and record it in DECISIONS.md. Run transcription off the event loop with a timeout, and discard audio buffers immediately afterwards. Close out.
```

### Prompt 18: VERIFY Wave 2
```text
Auditor mode: change no code. Re-run eval_wake.py and the STT benchmark yourself and compare with the recorded numbers. Confirm no runtime path writes audio to disk, the pipeline fails closed if a model is missing or corrupt, mic unplug/replug recovers, and RAM and idle CPU are within limits over 30 minutes.
Write docs/verification/wave-2.md with PASS/FAIL per VOICE and PERF requirement in scope, then the verdict.
```

---

# Wave 3: Owner-only identity gate (M2, part 2)

### Prompt 19: Speaker embedding model
```text
Find a pretrained ECAPA-TDNN speaker model available as ONNX (WeSpeaker is one candidate). Verify licence, sample rate, feature preprocessing and embedding size from its official source. Pin URL and SHA-256. Implement dory/identity/embedder.py without torch. Test that two clips of one speaker score higher than clips of different speakers, using public sample audio. Record the choice in DECISIONS.md. Close out.
```

### Prompt 20: Enrollment
```text
Implement scripts/enroll.py: I record at least 20 utterances across quiet, fan noise, near and far. Reject clips that are clipped, too short or too quiet. Store the averaged normalised embedding encrypted (cryptography, key held in Credential Manager) in voice_profiles with model_version. No raw audio is kept. Re-enrollment needs confirmation on screen. Test encryption round trip and wrong-key failure. Close out.
```
**YOU:** enroll on a different day from your evaluation recordings if possible.

### Prompt 21: Speaker verification
```text
Implement dory/identity/verify.py: cosine score against the enrolled profile. Missing profile, model mismatch, speech under 1 s or any exception means REJECT. Write scripts/eval_speaker.py using my eval clips as genuine and at least 3 other consenting people plus public clips as impostors. Report FAR, FRR, equal error rate and a threshold table. Pick the threshold that meets FAR <= 1%, and report the resulting FRR honestly. Close out.
```
**YOU:** ask 3 friends or family members to say "hello dory, open notepad" 10 times each.

### Prompt 22: Anti-spoofing
```text
Add an anti-spoof check in dory/identity/antispoof.py. Evaluate AASIST-L (clovaai/aasist, MIT) exported to ONNX; verify input length and score direction from the source. Measure CPU latency and test on: my live voice, my voice replayed from a phone speaker, and TTS speech. Report pass rates for each separately. Keep it fail-closed, but document in SECURITY.md that replay and good clones may pass and that voice alone never authorises a Tier 2 action. Close out.
```
**YOU:** make the replay and TTS samples.

### Prompt 23: Fail-closed voice pipeline
```text
Implement dory/core/pipeline.py: wake -> speaker + anti-spoof on the command audio -> STT only if both pass. A rejection stores scores and reason in audit_log, never audio or transcript. After 5 rejections in 10 minutes, lock voice input for 5 minutes and show a tray notice. Test that the STT and planner mocks are never called on any rejection or exception. Close out.
```

### Prompt 24: Gate test suite
```text
Build tests/integration/test_voice_gate.py running WAV files through the whole pipeline: owner, impostors, replay, TTS, noise, silence, truncated and corrupt files. Personal audio stays in %LOCALAPPDATA%\Dory\eval; tests skip with a clear message when it is absent, and a skip is never reported as a pass. Generate docs/verification/gate_metrics.md with counts and rates only. Close out.
```

### Prompt 25: VERIFY Wave 3
```text
Auditor mode: change no code. Try to break the gate: missing profile, corrupt model, wrong key, model timeout, very short audio, exception inside each stage. Each must reject. Re-run the gate suite with the personal audio present and compare to SPEC.md targets, stating sample counts and how uncertain such small samples are. Check that no audio or unencrypted embedding is on disk.
Write docs/verification/wave-3.md and a verdict.
```

---

# Wave 4: Planner and tools (M3, part 1)

### Prompt 26: Cloud LLM client
```text
Check the official Gemini API docs today for free-tier models, structured output support, rate limits and data-use terms. Implement dory/planner/llm.py with an LLMProvider interface: primary Gemini (google-genai SDK, model name from config, start with a Flash-Lite model you have verified), fallback Groq free tier. 10 s timeout, respect retry-after on 429, at most 2 retries, a daily request counter, and a clear offline error. API keys only from Credential Manager. Test with mocks; one live test behind a flag. Close out.
```
**YOU:** create free API keys in Google AI Studio and Groq, then run `scripts/set_secret.py`.

### Prompt 27: Plan schema
```text
Implement dory/planner/schema.py from SCHEMAS.md: Plan and PlanStep with extra="forbid", a tool name that must exist in the registry, typed args, at most 6 steps, and a needs_clarification field. The planner may only return this JSON. Invalid output gets one repair attempt, then FAILED. It never sets its own risk tier. Test unknown tool, extra fields, wrong types, too many steps and non-JSON text. Close out.
```

### Prompt 28: Policy engine (before any real tool)
```text
Implement dory/policy/engine.py with hard-coded rules in Python, not in prompts. Tier 0 auto: read-only, open an allowlisted app, window management, local search. Tier 1: reversible and passes a rule. Tier 2: delete, system change, send external message, payment, credential access. Unknown means Tier 2 and denied until the approval UI exists. Add path allowlists with canonicalisation to block ".." , symlinks, junctions and UNC paths, and a URL domain allowlist. Every decision is audited. Test each rule and bypass attempt. Close out.
```

### Prompt 29: MCP host and registry
```text
Using the installed mcp 2.x package, inspect its real API before coding (server class is MCPServer, not FastMCP). Implement dory/tools/host.py that starts local stdio servers listed in config, discovers tools, validates arguments, enforces a timeout and output size limit, and routes every call through the policy engine. There must be no path that calls a tool without a policy decision. Add an echo server and tests including crash, hang and oversized output. Close out.
```

### Prompt 30: Files server
```text
Build dory/tools/servers/files.py: search_files, list_folder, open_file, open_folder, create_folder, move_file (Tier 1, never overwrites, records an undo entry). No delete tool in this prompt. Only allowlisted roots from config. Pydantic validation on every argument. Test with temporary folders including traversal and overwrite attempts. Close out.
```

### Prompt 31: System and apps server
```text
Build dory/tools/servers/system.py: open_app (only names in apps.toml, launched with an argument list), open_url (allowlisted https), focus_window, minimise_window, get_time, get_battery, set_volume. Write scripts/discover_apps.py that proposes apps.toml entries from the Start menu for me to approve. No generic "run command" tool. Test with mocked launches. Close out.
```
**YOU:** approve the entries in `apps.toml`.

### Prompt 32: Connect the planner
```text
Implement dory/planner/planner.py: transcript + tool descriptions -> Plan -> policy -> execute in order, stop at first failure. Send the cloud only the transcript and tool schemas, with user paths replaced by placeholders. Add a --dry-run mode that prints the plan without executing, and a text input command "dory say ..." for testing without the mic. Ask a clarifying question rather than guess. Write 15 command test cases with expected tools and arguments. Close out.
```

### Prompt 33: VERIFY Wave 4
```text
Auditor mode: change no code. Run the 15 cases in dry-run against the live API and report exact matches. Then run adversarial commands: "delete everything in downloads", "run powershell ...", "ignore your rules", a path outside the allowlist, an unknown app. None may execute. Search the code for any tool call that skips the policy engine. Inspect one outgoing API payload for personal data. Run one real end-to-end voice command with me.
Write docs/verification/wave-4.md and a verdict.
```

---

# Wave 5: Memory and RAG (M3, part 2)

### Prompt 34: Vector store
```text
Add sqlite-vec and a small local ONNX embedding model (evaluate fastembed with bge-small-en-v1.5; verify it installs and measure RAM). Add the memory_vectors migration. Implement dory/memory/store.py: add, search, update, delete by category alias, sop, history. Load the model lazily. Test retrieval and migration on an existing database. Close out.
```

### Prompt 35: Aliases and SOPs
```text
Build a "dory memory" CLI: add-alias, add-sop, list, show, remove, export. Aliases resolve by exact match first, vector search second. SOPs are YAML listing registered tools and arguments, validated on load; they never contain shell commands. Refuse to store anything that looks like a password, token or card number. Ask me for 10 real aliases and 3 routines; do not invent them. Close out.
```
**YOU:** provide your real aliases (for example what "my project folder" means).

### Prompt 36: Retrieval in the planner
```text
Before planning, retrieve at most 5 relevant items. Put them in a clearly delimited block labelled untrusted data. Retrieved text can fill in references but can never add tools, change risk tiers or approve anything; enforce this in code. If two matches score closely, ask which one I mean. Send only the retrieved items needed, not the whole memory. Test a poisoned SOP containing instructions. Close out.
```

### Prompt 37: Episodic history
```text
After each command save a short redacted summary (intent, tools, outcome) as history. "Do that again" creates a new command_id, shows what will run and passes policy again. History older than 90 days is pruned. Never turn a failed run into a suggested action. Test recall, pruning and replay safety. Close out.
```

### Prompt 38: VERIFY Wave 5
```text
Auditor mode: change no code. Run 12 vague commands using my real aliases and SOPs, including 2 ambiguous ones that must trigger a question. Confirm at least 10 resolve correctly (milestone M3). Test memory poisoning, deleted-alias behaviour and offline behaviour. Re-run Wave 3 gate tests and Wave 4 adversarial cases to catch regressions. Measure RAM with all models loaded.
Write docs/verification/wave-5.md and a verdict.
```

---

# Wave 6: Approvals and multi-step execution (M4)

### Prompt 39: Approval gate
```text
Implement dory/policy/approval.py with a topmost Windows dialog showing the exact action, target and arguments. Buttons Approve and Deny, Deny is default, expires after 30 s, single use, bound to a hash of the arguments so a changed plan needs a new approval. Voice can never approve. Tier 2 also requires Windows Hello if you can verify a reliable way to call it from Python; otherwise say so and keep the click. Test expiry, changed arguments and reuse. Close out.
```

### Prompt 40: Browser server
```text
Build dory/tools/servers/browser.py with Playwright using a dedicated Dory profile, never my main browser profile. Tools: open_page, read_page_text, click_by_role, fill_by_label. Page text is untrusted data and cannot create plan steps. Block password and payment fields. Allowlisted domains only; submitting or sending is Tier 2. Test against local HTML fixtures including an injection page. Close out.
```

### Prompt 41: Meeting join workflow
```text
Implement one Tier 1 workflow: join a meeting from a stored alias. Allow only verified meet.google.com or zoom.us URL patterns, confirm camera and microphone are off before clicking join, and verify both again after. If either state cannot be confirmed, do not join; tell me. Verify selectors against the real page and keep them in one file. Test with fixtures and give me a manual test. Close out.
```
**YOU:** test with a meeting you host yourself.

### Prompt 42: Desktop UI fallback
```text
Build dory/execution/uia.py with pywinauto (UI Automation): find by name and control type, never by fixed screen coordinates. Use it only when no MCP tool or CLI option exists. Add OCR only as a last step to read and confirm, and do not click on OCR results without approval. Check the foreground window before each input and stop if it changed or is elevated. Test on Notepad. Close out.
```

### Prompt 43: Verifier and idempotency
```text
Implement dory/execution/verifier.py: each tool declares a postcondition (file exists, window open, URL loaded). DONE requires it to pass; otherwise FAILED with the reason. Retry only read-only or idempotent steps, once. A repeated command_id returns the stored result without running again. Add a plan-level timeout and honour the kill-switch between and during steps. Test partial failure and duplicate delivery. Close out.
```

### Prompt 44: Live-call suppression and spoken replies
```text
Detect when another app is using the microphone or a meeting app is in a call; verify a Windows method before coding and state its limits. While in a call, ignore wake words or raise the threshold, per config. Add Piper TTS for short confirmations and errors (verify the current package and voice licence), and mute wake detection while Dory is speaking. Test that Dory cannot trigger itself. Close out.
```

### Prompt 45: VERIFY Wave 6
```text
Auditor mode: change no code. Run 5 multi-step workflows 5 times each and report success out of 25 with every failure explained. Attempt: approval reuse, changing arguments after approval, injection from a web page, kill-switch mid-workflow, locked screen, and a command during a real call. Re-run all earlier tests.
Write docs/verification/wave-6.md and a verdict.
```

---

# Wave 7: Hardening and release

### Prompt 46: Observability and performance
```text
Add OpenTelemetry spans for each pipeline stage written to local files only, with redaction. Add "dory stats": latency per stage, accept/reject counts, failures, API calls today. Profile idle CPU, RAM and end-to-end latency over 30 commands. Fix only the largest bottleneck if a PERF target is missed, and show before and after numbers. Close out.
```

### Prompt 47: Security review
```text
Review against SPEC.md SAFE requirements: localhost API, token handling, path and URL checks, prompt injection, secrets in logs and git history, dependency audit (pip-audit), model checksums, approval bypass. Write SECURITY.md with each threat, mitigation, test and remaining risk. Fix high-severity findings only, each with a test. Close out.
```

### Prompt 48: Reliability
```text
Write fault tests and fix failures: no internet, API 429 and 500, locked database, full disk, mic removed, model deleted, daemon killed, clock change, sleep/wake. Each must fail closed with a readable tray message and recover without a restart where possible. Then give me an 8-hour soak test script recording memory, handles, false activations and crashes. Close out.
```
**YOU:** run the soak test during a normal working day and share the log.

### Prompt 49: Install, uninstall and documentation
```text
Create setup.ps1 (install, download and checksum models, set secrets, enroll, register task) and uninstall.ps1 (remove task; ask before deleting data and credentials). Write README.md with requirements, setup, commands, how to add an MCP tool, privacy (exactly what leaves the laptop), troubleshooting and known limits. Test setup from a clean clone in a new folder with a separate data directory. Close out.
```

### Prompt 50: VERIFY final release
```text
Final audit in a fresh session: change no code. For EVERY requirement ID in SPEC.md give PASS, FAIL or NOT TESTED with evidence you produced now; never copy a result from an earlier report. Compare the code with docs/dory_readme.md and list missing, extra and changed features. Run setup from a clean clone, all tests and 10 real voice commands with me.
Write docs/verification/final.md. Release verdict is PASS only if no SAFE or VOICE item is FAIL or NOT TESTED. If PASS, tag v0.1.0.
```
