# scripts/check.ps1 — Dory quality gate
# Runs ruff -> mypy -> pytest in order. Stops at first failure.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\check.ps1
#
# NOTE: Uses system Python because uv venv population failed due to network
# timeouts during Prompt 4. See DECISIONS.md #11.

$ErrorActionPreference = "Stop"

$PYTHON = "C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe"

if (-not (Test-Path $PYTHON)) {
    Write-Error "Python not found at $PYTHON"
    exit 1
}

function Run-Step {
    param([string]$Label, [string[]]$CmdArgs)
    Write-Host ""
    Write-Host "=== $Label ===" -ForegroundColor Cyan
    & $PYTHON -m @CmdArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FAILED: $Label (exit $LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
    Write-Host "PASSED: $Label" -ForegroundColor Green
}

Run-Step "ruff check"  @("ruff", "check", "dory", "tests", "scripts")
Run-Step "ruff format" @("ruff", "format", "--check", "dory", "tests", "scripts")
Run-Step "mypy"        @("mypy", "dory")
Run-Step "pytest"      @("pytest", "-v", "--tb=short")

Write-Host ""
Write-Host "=== ALL CHECKS PASSED ===" -ForegroundColor Green
