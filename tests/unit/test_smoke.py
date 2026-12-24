"""
tests/unit/test_smoke.py — Wave 0 smoke test.

Verifies:
- Python version is >= 3.11
- All Wave 1 packages import without error
- Runtime data directory is outside the repo (LOCALAPPDATA, not repo root)
- dory package is importable
"""

import importlib
import os
import sys


def test_python_version() -> None:
    assert sys.version_info >= (3, 11), f"Expected Python >= 3.11, got {sys.version_info[:2]}"


def test_wave1_imports() -> None:
    packages = [
        "fastapi",
        "uvicorn",
        "pydantic",
        "onnxruntime",
        "keyring",
        "cryptography",
        "mcp",
    ]
    for pkg in packages:
        mod = importlib.import_module(pkg)
        assert mod is not None, f"Failed to import {pkg}"


def test_runtime_data_outside_repo() -> None:
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    assert local_app_data, "LOCALAPPDATA env var not set"
    dory_data = os.path.join(local_app_data, "Dory")
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    assert not os.path.normcase(dory_data).startswith(os.path.normcase(repo_root)), (
        f"Runtime data path {dory_data!r} is inside the repo {repo_root!r}"
    )


def test_dory_package_importable() -> None:
    import dory  # noqa: F401

    assert dory is not None
