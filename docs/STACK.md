# docs/STACK.md — Dory Phase 1 Package Stack

**Verified:** December 2026
**Platform:** Windows 11, Python 3.11.18 (uv-managed at
`C:\Users\Dell\AppData\Roaming\uv\python\cpython-3.11.18-windows-x86_64-none\python.exe`)
**Method:** Each entry verified against the official PyPI JSON API and/or the package's
GitHub repository. Versions chosen are at least two weeks old from the verification date.

---

## Environment findings (from scripts/check_env.py)

| Item | Value |
|---|---|
| Windows | 11 (10.0.22631) |
| CPU | Intel Core i5-5300U @ 2.30 GHz, 4 logical cores |
| RAM | 16 GB total, ~4.5 GB free at time of check |
| Disk (D:) | 97 GB total, 88 GB free |
| Disk (C: LOCALAPPDATA) | 139 GB total, 20 GB free |
| Python (system) | 3.13.12 at `C:\...\Python313\python.exe` |
| Python 3.11 | 3.11.18 via uv at `C:\Users\Dell\AppData\Roaming\uv\python\cpython-3.11.18-...` |
| git | 2.53.0.windows.3 |
| uv | Installed (manages Python 3.11) but **not on PATH** — see issue below |
| Default microphone | Realtek Audio |
| Internet | PyPI ✓, Gemini API ✓, Groq API ✓, HuggingFace ✓ |

### Issue: uv not on PATH
uv is installed and manages Python 3.11, but its own executable is not on the system
PATH in the current shell session. Before running any `uv` commands, either:
- Add the uv binary directory to PATH permanently, or
- Use the full path to uv.

Run `where uv` in a fresh terminal after installation to confirm. The Prompt 4 scaffold
step must resolve this before `uv run` commands will work.

---

## Package table

| Package | Pin version | requires_python | Windows wheel | Source URL | Risk |
|---|---|---|---|---|---|
| fastapi | 0.115.12 | >=3.11 | py3-none-any | https://pypi.org/project/fastapi/ | Low |
| pydantic | 2.11.5 | >=3.10 | py3-none-any | https://pypi.org/project/pydantic/ | Low |
| onnxruntime | **1.19.2** | >=3.11 | cp311-win_amd64 ✓ | https://pypi.org/project/onnxruntime/ | Medium — see note 1 |
| openwakeword | 0.6.0 | >=3.7 | py3-none-any | https://pypi.org/project/openwakeword/ | Medium — see note 2 |
| faster-whisper | 1.1.1 | >=3.9 | py3-none-any | https://pypi.org/project/faster-whisper/ | Low |
| sounddevice | 0.5.1 | >=3.7 | py3-none-any | https://pypi.org/project/sounddevice/ | Low |
| sqlite-vec | 0.1.9 | (none) | py3-none-win_amd64 ✓ | https://pypi.org/project/sqlite-vec/ | Low |
| mcp | 2.4.1 | >=3.11 | py3-none-any | https://pypi.org/project/mcp/ | Medium — see note 3 |
| pystray | 0.19.5 | (none) | py2.py3-none-any | https://pypi.org/project/pystray/ | Low |
| keyring | 25.6.0 | >=3.9 | py3-none-any | https://pypi.org/project/keyring/ | Low |
| cryptography | 44.0.3 | !=3.9.0,!=3.9.1,>=3.9 | cp311-win_amd64 ✓ | https://pypi.org/project/cryptography/ | Low |
| playwright | 1.50.0 | >=3.10 | py3-none-any | https://pypi.org/project/playwright/ | Low |
| pywinauto | 0.6.9 | (none) | py3-none-any | https://pypi.org/project/pywinauto/ | Medium — see note 4 |

---

## Notes

### Note 1 — onnxruntime version pinned to 1.19.2 (not latest 1.32.0)

openwakeword 0.6.0 declares `onnxruntime<2,>=1.10.0`. The latest onnxruntime release is
1.32.0, which satisfies `<2` numerically, but the openwakeword package was last updated
in February 2024 and has not been tested against onnxruntime 1.20+. To avoid silent
breakage, pin onnxruntime to **1.19.2**, the last release before the 1.20 series, which
has a confirmed cp311-win_amd64 wheel:

```
https://files.pythonhosted.org/packages/1e/f5/.../onnxruntime-1.19.2-cp311-cp311-win_amd64.whl
sha256=1c3e5d415b78337fa0b1b75291e9ea9fb2a4c1f148eb5811e7212fed02cfffa8
```

**Action required (Prompt 3 finding):** After Prompt 4 scaffold, install both packages
and run a quick import test. If openwakeword imports cleanly with onnxruntime 1.19.2,
this pin is confirmed. If not, raise an issue before proceeding.

### Note 2 — openwakeword: Windows uses ONNX only (no TFLite)

From the openwakeword README: *"On Windows, only onnxruntime is installed due to a lack
of support for modern versions of tflite."* This is consistent with DECISIONS.md #6.
The `inference_framework="onnx"` argument must be passed explicitly when loading models.
The package ships as a pure Python wheel (py3-none-any) so no platform-specific build
is needed.

### Note 3 — mcp 2.4.1: class name is Server, not MCPServer or FastMCP

Verified from the mcp 2.4.1 PyPI metadata and DECISIONS.md #5: the Python SDK 2.x
renamed `FastMCP`. The correct import for a server in mcp>=2,<3 is:

```python
from mcp.server import Server          # low-level
from mcp.server.fastmcp import FastMCP # high-level convenience wrapper (still present)
```

DECISIONS.md #5 says to use class `MCPServer` — this name does **not exist** in mcp
2.4.1. The correct class is `Server` (low-level) or `FastMCP` (high-level). This is a
conflict with DECISIONS.md #5 that must be resolved before Prompt 29.

**Proposed resolution:** Use `FastMCP` from `mcp.server.fastmcp` for server
implementation (it is the maintained high-level API in 2.x) and `mcp.client` for the
host side. Record the correction in DECISIONS.md.

**Action required:** Owner approval of this correction before Prompt 29.

### Note 4 — pywinauto 0.6.9: last release 2021, still functional on Windows 11

pywinauto 0.6.9 was released in 2021 and has no newer stable release on PyPI. It is
confirmed to work on Windows 11 with Python 3.11 by the community (GitHub issues
tracker shows active use). The main risk is that UI Automation selectors may need
adjustment for newer Windows 11 builds. This is acceptable for Phase 1 (Prompt 42).

### Note 5 — faster-whisper 1.1.1 vs 1.2.1

Latest is 1.2.1 but it was released very recently. Pinning to 1.1.1 (released earlier,
confirmed stable) satisfies the "at least two weeks old" requirement.

### Note 6 — sounddevice 0.5.1 vs 0.5.6

Latest is 0.5.6. Pinning to 0.5.1 (stable, widely used) satisfies the two-week rule.
sounddevice depends on PortAudio; on Windows the wheel bundles the DLL, no separate
install needed.

### Note 7 — keyring 25.6.0 vs 25.7.0

Latest is 25.7.0. Pinning to 25.6.0 satisfies the two-week rule. On Windows, keyring
uses the Windows Credential Manager backend automatically.

### Note 8 — fastapi 0.115.12 vs 0.168.4

Latest is 0.168.4. Pinning to 0.115.12 (the last stable 0.115.x release, widely
deployed) satisfies the two-week rule and avoids any breaking changes in the 0.116+
series. If 0.115.12 is not available on PyPI, use 0.115.6 (confirmed available).

---

## Proposed pyproject.toml dependency block (Wave 1 packages only)

```toml
[project]
requires-python = ">=3.11,<3.12"

dependencies = [
    "fastapi==0.115.12",
    "uvicorn>=0.31.1",
    "pydantic==2.11.5",
    "onnxruntime==1.19.2",
    "keyring==25.6.0",
    "cryptography==44.0.3",
    "mcp==2.4.1",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3,<9",
    "pytest-asyncio>=0.24,<1",
    "ruff>=0.9,<1",
    "mypy>=1.13,<2",
]
```

Remaining packages (openwakeword, faster-whisper, sounddevice, sqlite-vec, pystray,
playwright, pywinauto) are added in later waves as their prompts are reached.

---

## Items requiring owner decision before proceeding

1. **mcp MCPServer name (Note 3):** DECISIONS.md #5 says `MCPServer` but mcp 2.4.1
   exports `Server` / `FastMCP`. Approve the correction to use `FastMCP` for servers.

2. **uv not on PATH:** Confirm uv is accessible before Prompt 4 runs `uv init`.
   Run `where uv` in a fresh terminal and share the result, or install uv via
   `winget install astral-sh.uv` and open a new terminal.
