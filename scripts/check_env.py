"""
check_env.py — environment report for Dory (standard library only).
Run with: python scripts/check_env.py
"""
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import winreg


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)


# ── Windows version ──────────────────────────────────────────
section("Windows version")
ver = platform.version()
release = platform.release()
machine = platform.machine()
print(f"  Release  : Windows {release}")
print(f"  Version  : {ver}")
print(f"  Machine  : {machine}")
try:
    build = platform.win32_ver()
    print(f"  win32_ver: {build}")
except Exception as e:
    print(f"  win32_ver: ERROR {e}")


# ── CPU ──────────────────────────────────────────────────────
section("CPU")
processor = platform.processor()
cpu_count_logical = os.cpu_count()
print(f"  Processor      : {processor}")
print(f"  Logical cores  : {cpu_count_logical}")
try:
    key = winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE,
        r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
    )
    cpu_name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
    winreg.CloseKey(key)
    print(f"  Registry name  : {cpu_name.strip()}")
except Exception as e:
    print(f"  Registry name  : ERROR {e}")


# ── RAM ──────────────────────────────────────────────────────
section("RAM")
try:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(stat)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    total_mb = stat.ullTotalPhys // (1024 * 1024)
    free_mb = stat.ullAvailPhys // (1024 * 1024)
    print(f"  Total RAM : {total_mb} MB ({total_mb/1024:.1f} GB)")
    print(f"  Free RAM  : {free_mb} MB ({free_mb/1024:.1f} GB)")
    print(f"  Load      : {stat.dwMemoryLoad}%")
except Exception as e:
    print(f"  ERROR: {e}")


# ── Disk ─────────────────────────────────────────────────────
section("Disk (repo drive + LOCALAPPDATA drive)")
for path in [os.path.abspath("."), os.environ.get("LOCALAPPDATA", "C:\\")]:
    try:
        usage = shutil.disk_usage(path)
        print(f"  {path}")
        print(f"    Total : {usage.total // (1024**3)} GB")
        print(f"    Used  : {usage.used  // (1024**3)} GB")
        print(f"    Free  : {usage.free  // (1024**3)} GB")
    except Exception as e:
        print(f"  {path}: ERROR {e}")


# ── Python versions ──────────────────────────────────────────
section("Python versions")
print(f"  This interpreter : {sys.version}")
print(f"  Executable       : {sys.executable}")
# py launcher
py = shutil.which("py")
if py:
    try:
        out = subprocess.run(
            [py, "-0p"], capture_output=True, text=True, timeout=10
        )
        print(f"  py launcher list :\n{out.stdout.rstrip()}")
    except Exception as e:
        print(f"  py launcher: ERROR {e}")
else:
    print("  py launcher: NOT FOUND")

# check for 3.11 specifically
for candidate in [
    shutil.which("python3.11"),
    r"C:\Users\Dell\AppData\Local\Programs\Python\Python311\python.exe",
]:
    if candidate and os.path.isfile(candidate):
        try:
            out = subprocess.run(
                [candidate, "--version"], capture_output=True, text=True, timeout=5
            )
            print(f"  Python 3.11 found: {candidate} → {out.stdout.strip()}")
        except Exception as e:
            print(f"  Python 3.11 check error: {e}")
        break
else:
    print("  Python 3.11: NOT FOUND as standalone install")


# ── git ──────────────────────────────────────────────────────
section("git")
git = shutil.which("git")
if git:
    try:
        out = subprocess.run(
            [git, "--version"], capture_output=True, text=True, timeout=10
        )
        print(f"  {out.stdout.strip()}")
        print(f"  Path: {git}")
    except Exception as e:
        print(f"  ERROR: {e}")
else:
    print("  git: NOT FOUND")


# ── uv ───────────────────────────────────────────────────────
section("uv")
uv = shutil.which("uv")
if uv:
    try:
        out = subprocess.run(
            [uv, "--version"], capture_output=True, text=True, timeout=10
        )
        print(f"  {out.stdout.strip()}")
        print(f"  Path: {uv}")
    except Exception as e:
        print(f"  ERROR: {e}")
else:
    # try common install locations
    candidates = [
        os.path.expandvars(r"%USERPROFILE%\.local\bin\uv.exe"),
        os.path.expandvars(r"%USERPROFILE%\.cargo\bin\uv.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\uv\uv.exe"),
    ]
    found = False
    for c in candidates:
        if os.path.isfile(c):
            try:
                out = subprocess.run(
                    [c, "--version"], capture_output=True, text=True, timeout=10
                )
                print(f"  {out.stdout.strip()} (not on PATH)")
                print(f"  Path: {c}")
                found = True
                break
            except Exception:
                pass
    if not found:
        print("  uv: NOT FOUND (not installed or not on PATH)")
        print("  Install: https://docs.astral.sh/uv/getting-started/installation/")


# ── Default microphone ───────────────────────────────────────
section("Default microphone")
try:
    import winreg as _wr
    key = _wr.OpenKey(
        _wr.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture",
    )
    count = _wr.QueryInfoKey(key)[0]
    print(f"  Capture device subkeys found: {count}")
    _wr.CloseKey(key)
except Exception as e:
    print(f"  Registry query: {e}")

# Use PowerShell to get the default capture device name
try:
    ps_cmd = (
        "Get-WmiObject Win32_SoundDevice | "
        "Where-Object {$_.StatusInfo -eq 3} | "
        "Select-Object -ExpandProperty Name"
    )
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        capture_output=True, text=True, timeout=15,
    )
    names = out.stdout.strip()
    if names:
        print(f"  Sound devices (WMI):\n    " + "\n    ".join(names.splitlines()))
    else:
        print("  Sound devices: none returned by WMI")
except Exception as e:
    print(f"  PowerShell query: ERROR {e}")


# ── Internet access ──────────────────────────────────────────
section("Internet access")
tests = [
    ("https://pypi.org", "PyPI"),
    ("https://generativelanguage.googleapis.com", "Gemini API"),
    ("https://api.groq.com", "Groq API"),
    ("https://huggingface.co", "HuggingFace"),
]
for url, label in tests:
    try:
        req = urllib.request.Request(url, method="HEAD")
        req.add_header("User-Agent", "dory-check-env/1.0")
        with urllib.request.urlopen(req, timeout=8) as resp:
            print(f"  {label:30s} HTTP {resp.status}  OK")
    except urllib.error.HTTPError as e:
        print(f"  {label:30s} HTTP {e.code}  (reachable)")
    except Exception as e:
        print(f"  {label:30s} FAIL — {e}")


# ── Summary JSON ─────────────────────────────────────────────
section("Summary (JSON)")
summary = {
    "windows_version": ver,
    "python_this": sys.version.split()[0],
    "python_executable": sys.executable,
    "git_found": git is not None,
    "uv_found": shutil.which("uv") is not None,
    "cpu_logical_cores": cpu_count_logical,
    "processor": processor,
}
print(json.dumps(summary, indent=2))
print()
