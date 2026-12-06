<#
.SYNOPSIS
Starts and stops Procmon in an elevated Windows process.

.DESCRIPTION
The Python runner launches this helper with the Windows runas verb to
request UAC elevation. Each capture invocation records one startup stage.
A separate invocation exports the completed traces to CSV after the probe.
The Widevine probe runs with the calling Python process's privileges.
#>
[CmdletBinding(DefaultParameterSetName = 'Capture')]
param(
    [Parameter(Mandatory)][string]$Procmon,
    [Parameter(Mandatory)][string]$Control,
    [Parameter(Mandatory, ParameterSetName = 'Capture')][string]$Destination,
    [Parameter(Mandatory, ParameterSetName = 'Capture')][int]$ParentProcessId,
    [Parameter(Mandatory, ParameterSetName = 'Export')][switch]$ExportCsv
)

$ErrorActionPreference = 'Stop'

function Export-Capture([string]$Pml) {
    $exportPath = [IO.Path]::ChangeExtension($Pml, 'csv')
    # Stage the export beside the PML to inherit the artifact directory's ACL.
    $temporaryExport = Join-Path ([IO.Path]::GetDirectoryName($Pml)) (
        '.procmon-export-{0}.csv' -f [guid]::NewGuid()
    )
    try {
        $export = Start-Process -FilePath $Procmon -ArgumentList @(
            '/Quiet', '/Minimized', '/OpenLog', ('"{0}"' -f $Pml),
            '/SaveAs', ('"{0}"' -f $temporaryExport)
        ) -WindowStyle Hidden -PassThru
        if (-not $export.WaitForExit(90000)) {
            $export.Kill()
            $export.WaitForExit()
            throw "CSV export timed out for $Pml."
        }
        if ($export.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $temporaryExport -PathType Leaf) -or
            (Get-Item -LiteralPath $temporaryExport).Length -eq 0) {
            throw "CSV export failed for $Pml."
        }
        [IO.File]::Move($temporaryExport, $exportPath)
    }
    finally {
        [IO.File]::Delete($temporaryExport)
    }
}

$guard = [Threading.Mutex]::new($false, 'Local\WidevineFlickerProcmonCapture')
$ownsGuard = $false
try {
    $ownsGuard = $guard.WaitOne(0)
    if (-not $ownsGuard) {
        throw 'Another experiment is using Procmon.'
    }
    $stopFile = Join-Path $Control 'stop'
    if (-not (Test-Path -LiteralPath $Control) -or (Test-Path -LiteralPath $stopFile)) {
        return
    }
    $instanceNames = @('Procmon', 'Procmon64', 'Procmon64a', [IO.Path]::GetFileNameWithoutExtension($Procmon))
    if (Get-Process -Name $instanceNames -ErrorAction SilentlyContinue) {
        throw 'Close the existing Procmon session before continuing. /Terminate stops all instances.'
    }
    if ($ExportCsv) {
        $captures = Get-Content -LiteralPath (Join-Path $Control 'captures.json') -Raw | ConvertFrom-Json
        foreach ($pml in $captures) {
            Export-Capture $pml
        }
        return
    }

    $parentProcess = Get-Process -Id $ParentProcessId
    $config = Join-Path $Control 'probe.pmc'
    if (-not (Test-Path -LiteralPath $config -PathType Leaf)) {
        throw 'The PID filter configuration is missing.'
    }
    $capture = Start-Process -FilePath $Procmon -ArgumentList @(
        '/AcceptEula', '/Quiet', '/Minimized', '/LoadConfig', ('"{0}"' -f $config),
        '/BackingFile', ('"{0}"' -f $Destination)
    ) -WindowStyle Hidden -PassThru
    try {
        $ready = Start-Process -FilePath $Procmon -ArgumentList '/WaitForIdle' -WindowStyle Hidden -PassThru
        if (-not $ready.WaitForExit(30000)) {
            $ready.Kill()
            throw 'Timed out waiting for Procmon to start.'
        }
        if ($ready.ExitCode -ne 0 -or $capture.HasExited) {
            throw 'Procmon exited or failed its readiness check before the probe could start.'
        }
        New-Item -ItemType File -Path (Join-Path $Control 'ready') | Out-Null
        while (-not $parentProcess.HasExited -and
               (Test-Path -LiteralPath $Control) -and
               -not (Test-Path -LiteralPath $stopFile)) {
            if ($capture.HasExited) {
                throw 'Procmon exited before the probe finished.'
            }
            Start-Sleep -Milliseconds 50
        }
    }
    finally {
        if (-not $capture.HasExited) {
            $stop = Start-Process -FilePath $Procmon -ArgumentList '/Terminate', '/Quiet' -WindowStyle Hidden -PassThru
            if (-not $stop.WaitForExit(30000) -or $stop.ExitCode -ne 0 -or -not $capture.WaitForExit(30000)) {
                throw 'Procmon did not stop cleanly. Check the backing file before using it.'
            }
        }
    }

}
catch {
    if (Test-Path -LiteralPath $Control) {
        [IO.File]::WriteAllText((Join-Path $Control 'error'), $_.Exception.Message)
    }
    exit 1
}
finally {
    if ($ownsGuard) {
        $guard.ReleaseMutex()
    }
    $guard.Dispose()
}
