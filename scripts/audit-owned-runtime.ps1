# Read-only inspection of this project's currently running packaged processes.
param([string]$ReportPath)
$ErrorActionPreference = 'Stop'
$releaseRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\dist\win-unpacked'))
$processes = @(Get-CimInstance Win32_Process | Where-Object {
    $_.ExecutablePath -and $_.ExecutablePath.StartsWith($releaseRoot + '\', [System.StringComparison]::OrdinalIgnoreCase)
})
if (-not $processes.Count) { throw 'No owned packaged game is running.' }
$rows = @()
foreach ($ownedProcess in $processes) {
    $modulePaths = @()
    $inspectionError = $null
    $runtimeProcess=$null
    try { $runtimeProcess=Get-Process -Id $ownedProcess.ProcessId; $modulePaths = @($runtimeProcess.Modules | Select-Object -ExpandProperty FileName -Unique) }
    catch { $inspectionError = $_.Exception.Message }
    $otherPaths = @($modulePaths | Where-Object {
        -not $_.StartsWith($releaseRoot + '\', [System.StringComparison]::OrdinalIgnoreCase) -and
        -not $_.StartsWith('C:\Windows\', [System.StringComparison]::OrdinalIgnoreCase)
    })
    $rows += [pscustomobject]@{pid=$ownedProcess.ProcessId;name=$ownedProcess.Name;moduleCount=$modulePaths.Count;workingSetBytes=$runtimeProcess.WorkingSet64;privateBytes=$runtimeProcess.PrivateMemorySize64;outsidePackageOrWindows=$otherPaths;inspectionError=$inspectionError}
}
$ownedIds = @($processes.ProcessId)
$connections = @(Get-NetTCPConnection -ErrorAction SilentlyContinue | Where-Object { $_.OwningProcess -in $ownedIds } | ForEach-Object {
    [pscustomobject]@{pid=$_.OwningProcess;state=$_.State.ToString();local=$_.LocalAddress;remote=$_.RemoteAddress;remotePort=$_.RemotePort}
})
$report=[pscustomobject]@{
    scope='One read-only snapshot of owned final packaged processes; not global network blocking or a clean-machine test'
    time=(Get-Date).ToUniversalTime().ToString('o')
    processes=$rows
    tcpConnections=$connections
    nonLoopbackPeers=@($connections | Where-Object { $_.remote -notin @('127.0.0.1','::1','0.0.0.0','::') })
} | ConvertTo-Json -Depth 8
if($ReportPath){
    $reportRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\docs\evaluations'))
    $reportFile=[IO.Path]::GetFullPath((Join-Path (Join-Path $PSScriptRoot '..') $ReportPath))
    if(-not $reportFile.StartsWith($reportRoot+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Report must remain under project evaluations'}
    [IO.File]::WriteAllText($reportFile,$report,[Text.UTF8Encoding]::new($false))
}
$report
