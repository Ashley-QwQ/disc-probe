<#
Burn a raw CD-DA track (little-endian 16-bit stereo, 2352 bytes per sector, no header) as one audio
track with Windows' IMAPI2 Track-at-Once, the same path DiscImageStudio uses for its CD pictures
(IDiscFormat2TrackAtOnce.AddAudioTrack). Research tool for docs/goals/cd-colour; not part of discprobe.

Without -Burn it only checks: the recorder at -Drive, a blank CD-R, free space, the supported write
speeds, and (with -Sha256) the image's hash. It writes nothing.

  powershell -ExecutionPolicy Bypass -File docs\goals\cd-colour\burn_cd_audio.ps1 -Drive H: -Bin C:\dp-rel\cd-colour\cdc1.bin -Sha256 <hash>
  powershell -ExecutionPolicy Bypass -File docs\goals\cd-colour\burn_cd_audio.ps1 -Drive H: -Bin C:\dp-rel\cd-colour\cdc1.bin -Sha256 <hash> -Speed 8 -Burn

The tray is not ejected afterwards. The disc is closed (finalised) so any drive can read it.
#>
param(
    [string]$Drive = "H:",
    [Parameter(Mandatory = $true)][string]$Bin,
    [string]$Sha256,
    [double]$Speed = 8,
    [switch]$Burn
)
$ErrorActionPreference = "Stop"
$repo = Resolve-Path (Join-Path $PSScriptRoot '..\..\..')
. (Join-Path $repo 'tools\drive_lock.ps1')
$lease = Open-DiscProbeDriveLock $Drive $(if ($Burn) {'burn'} else {'info'})
try {
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
public static class RawStream {
    [DllImport("shlwapi.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHCreateStreamOnFileEx(string file, uint mode, uint attrs, bool create, IntPtr template, out IStream stream);
    public static IStream Open(string path) {
        IStream s;
        SHCreateStreamOnFileEx(path, 0x20 /* STGM_READ | STGM_SHARE_DENY_WRITE */, 0, false, IntPtr.Zero, out s);
        return s;
    }
}
"@

$path = (Resolve-Path $Bin).Path
$bytes = (Get-Item $path).Length
if ($bytes % 2352 -ne 0) { throw "image is $bytes bytes, not a whole number of 2352-byte audio sectors" }
$sectors = $bytes / 2352
"Image: $path, $sectors sectors ($([math]::Round($sectors / 75 / 60, 1)) min)"
if ($Sha256) {
    "Checking SHA-256 ..."
    $h = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLower()
    if ($h -ne $Sha256.ToLower()) { throw "SHA-256 mismatch: $h" }
    "SHA-256 matches."
} elseif ($Burn) { throw "-Burn needs -Sha256 (the image must be checked before it is written)" }

$master = New-Object -ComObject IMAPI2.MsftDiscMaster2
$recorder = $null
foreach ($id in $master) {
    $r = New-Object -ComObject IMAPI2.MsftDiscRecorder2
    $r.InitializeDiscRecorder($id)
    if ($r.VolumePathNames -contains ($Drive.TrimEnd('\') + '\')) { $recorder = $r }
}
if (-not $recorder) { throw "no IMAPI2 recorder at $Drive" }
"Recorder: $($recorder.VendorId.Trim()) $($recorder.ProductId.Trim()) rev $($recorder.ProductRevision) at $Drive"

$data = New-Object -ComObject IMAPI2.MsftDiscFormat2Data
$data.Recorder = $recorder
if (-not $data.IsCurrentMediaSupported($recorder)) { throw "no writable medium in $Drive" }
$type = $data.CurrentPhysicalMediaType
if ($type -ne 2) { throw "medium type $type is not a CD-R (2); refusing" }
if (-not $data.MediaHeuristicallyBlank) { throw "the CD-R is not blank; refusing" }

$tao = New-Object -ComObject IMAPI2.MsftDiscFormat2TrackAtOnce
if (-not $tao.IsRecorderSupported($recorder)) { throw "recorder does not support Track-at-Once" }
$tao.Recorder = $recorder
$tao.ClientName = "discprobe-cd-colour"
$speeds = @($tao.SupportedWriteSpeedDescriptors | ForEach-Object { "{0:0.#}x ({1} sectors/s)" -f ($_.WriteSpeed / 75), $_.WriteSpeed })
"Supported write speeds: " + ($speeds -join "; ")
"Free sectors (data view): $($data.FreeSectorsOnMedia)"
if ($sectors + 150 -gt $data.FreeSectorsOnMedia) { throw "image plus the 2 s pregap does not fit" }
if (-not $Burn) { "Dry run: nothing written (add -Burn to write)."; return }

$tao.PrepareMedia()
$released = $false
try {
    "Free sectors (TAO view): $($tao.FreeSectorsOnMedia), existing tracks: $($tao.NumberOfExistingTracks)"
    if ($tao.NumberOfExistingTracks -ne 0) { throw "the disc already has tracks; refusing" }
    $want = $Speed * 75
    $nearest = $tao.SupportedWriteSpeedDescriptors | Sort-Object { [math]::Abs($_.WriteSpeed - $want) } | Select-Object -First 1
    $tao.SetWriteSpeed($(if ($nearest) { $nearest.WriteSpeed } else { [int]$want }), $false)
    "Requested ${Speed}x; drive reports {0:0.#}x" -f ($tao.CurrentWriteSpeed / 75)
    $stream = [RawStream]::Open($path)
    $t0 = Get-Date
    "Writing the audio track ... (started $($t0.ToString('HH:mm:ss')), about {0:0} min at this speed)" -f ($sectors / [math]::Max($tao.CurrentWriteSpeed, 1) / 60)
    $tao.AddAudioTrack($stream)          # exactly once; never retry on the same disc
    "Track written in {0:0.0} min; closing the disc ..." -f ((Get-Date) - $t0).TotalMinutes
    $tao.ReleaseMedia()
    $released = $true
    "Done in {0:0.0} min. The tray stays in." -f ((Get-Date) - $t0).TotalMinutes
} finally {
    if (-not $released) { try { $tao.ReleaseMedia() } catch { } }
}
} finally {
    if ($null -ne $lease) { Close-DiscProbeDriveLock $lease }
}
