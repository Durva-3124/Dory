# scripts/install_task.ps1
# Registers (or re-registers) the "Dory" Task Scheduler task.
# Safe to run twice — deletes the existing task first if present.
#
# Settings per DMN-09:
#   - Trigger: at logon of the current user
#   - Run only when owner is logged on (interactive token)
#   - Standard privileges (never highest / elevated)
#   - Restart on failure: up to 3 times, 1-minute interval
#   - No execution time limit
#   - Keep running on battery

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$TaskName   = "Dory"
$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot   = Split-Path -Parent $ScriptDir
$PythonW    = "pythonw.exe"   # no console window
$EntryPoint = Join-Path $RepoRoot "dory\__main__.py"

# Resolve pythonw from the uv venv if present, else system Python directory
$VenvPythonW = Join-Path $RepoRoot ".venv\Scripts\pythonw.exe"
if (Test-Path $VenvPythonW) {
    $PythonW = $VenvPythonW
} else {
    $SysPythonDir = Split-Path -Parent (Get-Command python -ErrorAction SilentlyContinue).Source
    if ($SysPythonDir) {
        $Candidate = Join-Path $SysPythonDir "pythonw.exe"
        if (Test-Path $Candidate) { $PythonW = $Candidate }
    }
}

Write-Host "Using interpreter: $PythonW"
Write-Host "Entry point:       $EntryPoint"

# Remove existing task if present (idempotency)
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Removed existing task '$TaskName'."
}

# Action
$Action = New-ScheduledTaskAction `
    -Execute $PythonW `
    -Argument "`"$EntryPoint`"" `
    -WorkingDirectory $RepoRoot

# Trigger: at logon of the current user
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME

# Settings
$Settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Seconds 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -DisallowStartIfOnBatteries:$false `
    -StopIfGoingOnBatteries:$false `
    -MultipleInstances IgnoreNew

# Principal: run only when logged on, standard (not highest) privileges
$Principal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName  $TaskName `
    -Action    $Action `
    -Trigger   $Trigger `
    -Settings  $Settings `
    -Principal $Principal `
    -Force | Out-Null

Write-Host "Task '$TaskName' registered successfully."
schtasks /query /tn $TaskName /fo LIST
