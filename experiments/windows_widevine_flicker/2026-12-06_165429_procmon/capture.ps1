[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Procmon,

    [string]$Python = 'python',

    [ValidateSet('test', 'real')]
    [string]$Mode = 'test'
)

$ErrorActionPreference = 'Stop'
$procmonPath = (Get-Command -Name $Procmon -CommandType Application).Source
$pythonPath = (Get-Command -Name $Python -CommandType Application).Source
if ($pythonPath -eq $procmonPath) {
    throw 'Supply separate paths for Procmon and Python.'
}

$instanceNames = @('Procmon', 'Procmon64', 'Procmon64a', [IO.Path]::GetFileNameWithoutExtension($procmonPath))
if (Get-Process -Name $instanceNames -ErrorAction SilentlyContinue) {
    throw 'Close the existing Procmon session before starting this capture. /Terminate stops all instances.'
}

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this capture from an elevated PowerShell session so Procmon can start its driver.'
}

$timestamp = Get-Date -Format 'yyyy-MM-dd_HHmmss_ffffff'
$outputDir = Join-Path $PSScriptRoot "artifacts/$Mode"
if ($Mode -eq 'test') {
    $outputDir = Join-Path $outputDir $timestamp
}
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
$pmlPath = Join-Path $outputDir "${timestamp}_procmon.pml"
$probePath = Join-Path $PSScriptRoot 'initialize.py'

$capture = Start-Process -FilePath $procmonPath -ArgumentList @(
    '/AcceptEula', '/Quiet', '/Minimized', '/NoFilter', '/BackingFile', ('"{0}"' -f $pmlPath)
) -WindowStyle Hidden -PassThru

try {
    $ready = Start-Process -FilePath $procmonPath -ArgumentList '/WaitForIdle' -WindowStyle Hidden -PassThru
    if (-not $ready.WaitForExit(30000)) {
        $ready.Kill()
        throw 'Timed out waiting for Procmon to start.'
    }
    if ($ready.ExitCode -ne 0 -or $capture.HasExited) {
        throw 'Procmon exited or failed its readiness check before the probe could start.'
    }
    & $pythonPath -B $probePath --output-dir $outputDir
    $probeExitCode = $LASTEXITCODE
}
finally {
    if (-not $capture.HasExited) {
        $stop = Start-Process -FilePath $procmonPath -ArgumentList '/Terminate', '/Quiet' -WindowStyle Hidden -PassThru
        if (-not $stop.WaitForExit(30000) -or $stop.ExitCode -ne 0 -or -not $capture.WaitForExit(30000)) {
            throw 'Procmon did not stop cleanly. Check the backing file before using it.'
        }
    }
}

$trace = Get-Item -LiteralPath $pmlPath
if ($trace.Length -eq 0) {
    throw "Procmon created an empty capture at $pmlPath."
}
Write-Output "PML: $($trace.FullName)"
Write-Output "PML size: $($trace.Length) bytes"
if ($probeExitCode -ne 0) {
    throw "The probe exited with code $probeExitCode. The capture was preserved."
}
