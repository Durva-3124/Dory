# DECISIONS.md

Numbered log of architectural and planning decisions. Each entry records the date, decision made, reason, and alternatives rejected.

---

| # | Date | Decision | Reason | Alternatives rejected |
|---|---|---|---|---|
| 1 | 2026-12 | Use Task Scheduler at logon only (not a Windows Service) | A Windows Service runs in an isolated session and cannot reliably use the mic, tray or desktop windows. | Windows Service |
| 2 | 2026-12 | Use ECAPA-TDNN exported to ONNX (not SpeechBrain or generic ECAPA-TDNN with PyTorch) | Avoids loading PyTorch into 8 GB of RAM. | SpeechBrain, generic ECAPA-TDNN with PyTorch |
| 3 | 2026-12 | Anti-spoof is one signal only; risky actions need an on-screen click | Small models such as AASIST-L are trained mainly on synthetic speech and may miss replays of real voice. | Anti-spoof blocks clones and replays entirely |
| 4 | 2026-12 | Use a cloud API (Gemini free tier) with minimal, redacted context | Google may use free-tier prompts to improve its products; local LLM exceeds 8 GB RAM budget. | Any tool-calling LLM running locally |
| 5 | 2026-12 | Pin `mcp>=2,<3`; use class `MCPServer` | Python SDK 2.0 renamed `FastMCP`. Agents trained on older code will get this wrong. | MCP `2026-07-28` protocol version, `FastMCP` class |
| 6 | 2026-12 | Use ONNX runtime with a custom wake-word model trained in Colab | Windows has no modern TFLite support, and the official openWakeWord training notebook no longer runs cleanly. | openWakeWord with TFLite, training from scratch |
| 7 | 2026-12 | Treat the 4-week PoC timeline as optimistic; gate on VERIFY results | Progress depends on hardware, voice quality and model availability, not calendar dates. | Fixed 4-week delivery commitment |
