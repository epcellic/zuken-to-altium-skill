<#
Opens an ASCII PcbDoc in Altium Designer, saves it as a normal binary PcbDoc, reopens it and logs
object counts and unrouted connections.

  powershell -NoProfile -ExecutionPolicy Bypass -File altium_save.ps1 -Ascii a.PcbDoc -Out b.PcbDoc -Altium "C:\...\X2.EXE"

-PrepareOnly writes the script files without starting Altium.
Stops if Altium is already running: a second start would run inside the user's own session.
#>
param(
    [Parameter(Mandatory)][string]$Ascii,
    [Parameter(Mandatory)][string]$Out,
    [string]$Altium,
    [int]$TimeoutSeconds = 300,
    [switch]$Overwrite,
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Ascii)) { Write-Output "ERROR: not found: $Ascii"; exit 1 }
if ((Test-Path -LiteralPath $Out) -and -not $Overwrite) { Write-Output "ERROR: $Out exists; choose another name or add -Overwrite"; exit 1 }
$running = Get-Process X2 -ErrorAction SilentlyContinue
if ($running -and -not $PrepareOnly) {
    Write-Output "STOPPED: Altium is already running (process $($running.Id -join ', ')). Ask the user to close it, or have them open the ASCII file and save it themselves."
    exit 3
}
if (-not $PrepareOnly -and -not ($Altium -and (Test-Path -LiteralPath $Altium))) { Write-Output 'ERROR: pass -Altium with the full path of X2.EXE'; exit 1 }

# A plain work folder keeps quotes and non-English paths out of the Altium script.
$work = Join-Path ([IO.Path]::GetTempPath()) ('zk2ad_' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $work | Out-Null
$pas = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot '..\assets\altium_save.pas')
[IO.File]::WriteAllText("$work\main.pas", $pas.Replace('@WORK@', $work.Replace("'", "''")))
[IO.File]::WriteAllText("$work\t.PrjScr", "[Design]`r`nVersion=1.0`r`n`r`n[Document1]`r`nDocumentPath=main.pas`r`n")
Copy-Item -LiteralPath $Ascii -Destination "$work\in.PcbDoc"
Write-Output "work folder: $work"
if ($PrepareOnly) { exit 0 }

$p = Start-Process -FilePath $Altium -ArgumentList "-RScriptingSystem:RunScript(ProjectName=`"$work\t.PrjScr`"|ProcName=`"main.pas>Main`")" -PassThru
$end = (Get-Date).AddSeconds($TimeoutSeconds)
$log = "$work\log.txt"
do {
    Start-Sleep -Seconds 2
    $done = (Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern '^done' -Quiet)
} until ($done -or $p.HasExited -or (Get-Date) -gt $end)
if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log }
if (-not $done) { Write-Output "FAILED: no result after $TimeoutSeconds s. A dialog may be waiting in Altium (process $($p.Id))."; exit 4 }
Copy-Item -LiteralPath "$work\out.PcbDoc" -Destination $Out -Force:$Overwrite
Write-Output "wrote $Out; Altium left open as process $($p.Id)"
