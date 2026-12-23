# ZENTREK SmartVision heartbeat collector (read-only, approved deployment only)
# Run locally on each AVI PC under an approved schedule. No admin bypass or process modification.
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$MachineId,
    [Parameter(Mandatory=$true)][string]$SharedDatabasePath,
    [Parameter(Mandatory=$true)][string]$SmartVisionProcessName
)
$ErrorActionPreference = 'Stop'
$processName = [IO.Path]::GetFileNameWithoutExtension($SmartVisionProcessName)
if (-not $processName) { throw 'SmartVisionProcessName is required.' }
$folder = Join-Path $SharedDatabasePath 'Heartbeats'
New-Item -Path $folder -ItemType Directory -Force | Out-Null
$destination = Join-Path $folder ($MachineId + '.json')
$temporary = Join-Path $folder ($MachineId + '.' + [guid]::NewGuid().ToString('N') + '.tmp')
$processes = @(Get-Process -Name $processName -ErrorAction SilentlyContinue)
$running = $processes.Count -gt 0

# Detect the known SmartVision failure/login pop-out without interacting with it.
# If UI Automation is unavailable, keep the heartbeat alive and report no detection;
# the app will still show Running/Stopped/Unknown from process telemetry.
$attention = $false
$attentionReason = ''
if ($running) {
    try {
        Add-Type -AssemblyName UIAutomationClient
        Add-Type -AssemblyName UIAutomationTypes
        $needles = @(
            'One or more test profile has failed.',
            'Please call Technician, Engineer, or Administrator to remove this screen.',
            'Login Name:',
            'Password:'
        )
        foreach ($proc in $processes) {
            if ($proc.MainWindowHandle -eq 0) { continue }
            $root = [System.Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
            if ($null -eq $root) { continue }
            $nodes = $root.FindAll(
                [System.Windows.Automation.TreeScope]::Descendants,
                [System.Windows.Automation.Condition]::TrueCondition
            )
            $limit = [Math]::Min($nodes.Count, 500)
            for ($i = 0; $i -lt $limit; $i++) {
                $label = [string]$nodes.Item($i).Current.Name
                if (-not $label) { continue }
                foreach ($needle in $needles) {
                    if ($label.IndexOf($needle, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                        $attention = $true
                        $attentionReason = $needle
                        break
                    }
                }
                if ($attention) { break }
            }
            if ($attention) { break }
        }
    } catch {
        # Detection failure must not stop normal heartbeat reporting.
        $attention = $false
        $attentionReason = ''
    }
}
$payload = @{
    machine_id = $MachineId
    timestamp_utc = [DateTime]::UtcNow.ToString('o')
    smartvision_running = [bool]$running
    attention_detected = [bool]$attention
    attention_reason = $attentionReason
    process_name = $processName
} | ConvertTo-Json -Compress
try {
    [IO.File]::WriteAllText($temporary, $payload, [Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath $temporary -Destination $destination -Force
} finally {
    Remove-Item -LiteralPath $temporary -ErrorAction SilentlyContinue
}
