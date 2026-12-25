# scripts/uninstall_task.ps1
# Removes the "Dory" Task Scheduler task. Safe to run when task does not exist.

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$TaskName = "Dory"

if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Task '$TaskName' removed."
} else {
    Write-Host "Task '$TaskName' not found — nothing to remove."
}
