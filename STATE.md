# STATE.md

## Current wave
Wave 0 — Foundation

## Next prompt
Prompt 3: Check the machine and verify the stack

## Prompt table

| # | Title | Status | Commit | Evidence |
|---|---|---|---|---|
| 1 | Create the source of truth | DONE | 5e81408 | AGENTS.md, STATE.md, DECISIONS.md, CLAUDE.md, .cursorrules created and committed |
| 2 | Write the specification | DONE | b261b51 | SPEC.md, ARCHITECTURE.md, SCHEMAS.md created; awaiting owner approval of SPEC.md |
| 3 | Check the machine and verify the stack | TODO | — | — |
| 4 | Scaffold the repository | TODO | — | — |
| 5 | VERIFY Wave 0 | TODO | — | — |
| 6 | Configuration and logging | TODO | — | — |
| 7 | Database | TODO | — | — |
| 8 | Command state machine | TODO | — | — |
| 9 | Daemon and health endpoint | TODO | — | — |
| 10 | Tray and kill-switch | TODO | — | — |
| 11 | Start automatically at logon | TODO | — | — |
| 12 | VERIFY Wave 1 | TODO | — | — |
| 13 | Microphone capture | TODO | — | — |
| 14 | Voice activity detection | TODO | — | — |
| 15 | Train the "hello dory" wake word | TODO | — | — |
| 16 | Integrate the wake word | TODO | — | — |
| 17 | Speech-to-text | TODO | — | — |
| 18 | VERIFY Wave 2 | TODO | — | — |
| 19 | Speaker embedding model | TODO | — | — |
| 20 | Enrollment | TODO | — | — |
| 21 | Speaker verification | TODO | — | — |
| 22 | Anti-spoofing | TODO | — | — |
| 23 | Fail-closed voice pipeline | TODO | — | — |
| 24 | Gate test suite | TODO | — | — |
| 25 | VERIFY Wave 3 | TODO | — | — |
| 26 | Cloud LLM client | TODO | — | — |
| 27 | Plan schema | TODO | — | — |
| 28 | Policy engine (before any real tool) | TODO | — | — |
| 29 | MCP host and registry | TODO | — | — |
| 30 | Files server | TODO | — | — |
| 31 | System and apps server | TODO | — | — |
| 32 | Connect the planner | TODO | — | — |
| 33 | VERIFY Wave 4 | TODO | — | — |
| 34 | Vector store | TODO | — | — |
| 35 | Aliases and SOPs | TODO | — | — |
| 36 | Retrieval in the planner | TODO | — | — |
| 37 | Episodic history | TODO | — | — |
| 38 | VERIFY Wave 5 | TODO | — | — |
| 39 | Approval gate | TODO | — | — |
| 40 | Browser server | TODO | — | — |
| 41 | Meeting join workflow | TODO | — | — |
| 42 | Desktop UI fallback | TODO | — | — |
| 43 | Verifier and idempotency | TODO | — | — |
| 44 | Live-call suppression and spoken replies | TODO | — | — |
| 45 | VERIFY Wave 6 | TODO | — | — |
| 46 | Observability and performance | TODO | — | — |
| 47 | Security review | TODO | — | — |
| 48 | Reliability | TODO | — | — |
| 49 | Install, uninstall and documentation | TODO | — | — |
| 50 | VERIFY final release | TODO | — | — |

## Known issues
- `docs/dory_readme.md` was absent from the repo at the time Prompt 1 ran. SPEC.md (Prompt 2) cannot be written until this file is present. **Action required: add `docs/dory_readme.md` before running Prompt 2.**

## Manual checks waiting for me
- None at this stage.

## Handoff notes
- Prompt 1 completed without `docs/dory_readme.md` present; add it before Prompt 2.
- All governance files (AGENTS.md, STATE.md, DECISIONS.md, CLAUDE.md, .cursorrules) are committed.
- No application code has been written.
- SPEC.md does not exist yet; it is the output of Prompt 2.
- Wave 0 VERIFY (Prompt 5) must be run in a fresh chat with a different model.
- Gate progress on VERIFY results, not on dates.
- Runtime data lives in %LOCALAPPDATA%\Dory, never in the repo.
- Secrets are stored only in Windows Credential Manager (keyring).
- Do not start Prompt 2 until `docs/dory_readme.md` is in place.
- Resume block is in docs/DORY_BUILD_PROMPTS.md — paste it at the start of every new chat.
