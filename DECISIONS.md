# DECISIONS.md

Numbered log of architectural and planning decisions. Each entry records the date, decision made, reason, and alternatives rejected.

---

| # | Date | Decision | Reason | Alternatives rejected |
|---|---|---|---|---|
| 1 | 2026-12 | Use Task Scheduler at logon only (not a Windows Service) | A Windows Service runs in an isolated session and cannot reliably use the mic, tray or desktop windows. | Windows Service |
| 2 | 2026-12 | Use ECAPA-TDNN exported to ONNX (not SpeechBrain or generic ECAPA-TDNN with PyTorch) | Avoids loading PyTorch into 8 GB of RAM. | SpeechBrain, generic ECAPA-TDNN with PyTorch |
| 3 | 2026-12 | Anti-spoof is one signal only; risky actions need an on-screen click | Small models such as AASIST-L are trained mainly on synthetic speech and may miss replays of real voice. | Anti-spoof blocks clones and replays entirely |
| 4 | 2026-12 | Use a cloud API (Gemini free tier) with minimal, redacted context | Google may use free-tier prompts to improve its products; local LLM exceeds 8 GB RAM budget. | Any tool-calling LLM running locally |
| 5 | 2026-12 | Pin `mcp>=2,<3`; use `FastMCP` (high-level server) from `mcp.server.fastmcp` | Verified against mcp 2.4.1 PyPI metadata: `MCPServer` does not exist in the 2.x SDK. `FastMCP` is the maintained high-level server class; `Server` is the low-level alternative. The original DECISIONS.md entry had the class name wrong. | MCP `2026-07-28` protocol version; class name `MCPServer` (does not exist in 2.x) |
| 6 | 2026-12 | Use ONNX runtime with a custom wake-word model trained in Colab | Windows has no modern TFLite support, and the official openWakeWord training notebook no longer runs cleanly. | openWakeWord with TFLite, training from scratch |
| 7 | 2026-12 | Treat the 4-week PoC timeline as optimistic; gate on VERIFY results | Progress depends on hardware, voice quality and model availability, not calendar dates. | Fixed 4-week delivery commitment |
| 8 | 2026-12 | Pin onnxruntime to 1.19.2 (not latest 1.32.0) | openwakeword 0.6.0 requires `onnxruntime<2,>=1.10.0`; 1.19.2 is the last release before the 1.20 series and has a confirmed cp311-win_amd64 wheel. Avoids untested combinations. | onnxruntime 1.32.0 (latest) |
| 9 | 2026-12 | uv installed via WinGet; binary at `C:\Users\Dell\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe`; version 0.14.0 | PATH update from WinGet does not propagate to existing shell sessions. Use full path or open a new terminal. | uv not installed |
| 10 | 2026-12 | Pin pydantic to 2.14.4; fastapi to 0.168.4 | mcp 2.4.1 requires pydantic>=2.12.0 and starlette>=1.6.0; fastapi 0.115.x requires starlette<0.42.0 which conflicts. fastapi 0.168.4 requires starlette>=1.6.0, resolving both. Actual installed versions used. | pydantic 2.11.5, fastapi 0.115.12 |
| 11 | 2026-12 | Use system Python 3.13 with pip for Prompt 4 scaffold; uv venv deferred | uv venv population timed out repeatedly due to slow network (PyPI file downloads). System Python 3.13 already has all Wave 1 packages. check.ps1 uses system Python. uv venv to be populated when network allows. | uv venv with Python 3.11 |
| 12 | 2026-12 | Enforce single-instance via OS lock | "Production-grade always-on daemon" (README M1) implies exactly one process owns the mic and the port. Multiple instances would corrupt the DB and fight over the audio device. | Allow multiple instances; rely on port conflict |
| 13 | 2026-12 | Require authentication on all non-health API routes | The daemon binds a local HTTP port. Any local process or browser tab can reach 127.0.0.1. A bearer credential prevents privilege escalation from unprivileged local processes. | Unauthenticated localhost-only API |
| 14 | 2026-12 | Move non-terminal commands to FAILED on startup (crash recovery) | README M1 exit criterion: "Survives reboot and sleep/wake cleanly." A command stuck in EXECUTING after a crash must not re-execute automatically; fail-closed is the safe default. | Re-execute interrupted commands on restart |
| 15 | 2026-12 | Require clarification when transcript is ambiguous and no memory match exists | README: planner "converts intent into verifiable step graphs"; guessing on ambiguous input produces unverifiable steps. Clarification is the safe default consistent with the fail-closed principle. | Guess and proceed; ask only on total parse failure |
| 16 | 2026-12 | Configure a secondary (fallback) LLM provider | README DECISIONS.md #4 chooses Gemini free tier. Free-tier APIs have daily quotas and outages. A configured fallback (Groq free tier) keeps the daemon functional without manual intervention. | No fallback; surface error to user on primary failure |
