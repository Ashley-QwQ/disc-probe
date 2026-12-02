param([Parameter(Mandatory=$true)][string]$Iso)
$ErrorActionPreference = 'Stop'
$source = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot '../tools/burn_imapi.ps1')
$marker = '-TypeDefinition @"'
$csharpStart = $source.IndexOf($marker) + $marker.Length
$csharpEnd = $source.IndexOf("`n`"@", $csharpStart)
Add-Type -ReferencedAssemblies System.dll,System.Core.dll,Microsoft.CSharp.dll -TypeDefinition $source.Substring($csharpStart, $csharpEnd - $csharpStart)

$atip = [byte[]]::new(15)
$atip[8] = 97
$atip[9] = 26
$atip[10] = 66
if ([CdBatch]::FormatAtip($atip, 15) -ne 'ATIP 97:26:66' -or [CdBatch]::FormatAtip($atip, 14)) {
    throw 'ATIP decoding used the wrong bytes or accepted a short reply'
}

$start = $source.IndexOf('# IMAPI_MEDIA_PHYSICAL_TYPE:')
$stop = $source.IndexOf('if ($Speed -gt 0) {', $start)
$gate = [ScriptBlock]::Create($source.Substring($start, $stop - $start) + "`n'passed'")
$Burn = $true
$Append = $false
$batchStart = $source.IndexOf('function Get-CdBatch(')
$batchEnd = $source.IndexOf('$master = New-Object', $batchStart)
$batchSource = $source.Substring($batchStart, $batchEnd - $batchStart)
. ([ScriptBlock]::Create($batchSource.Replace('[CdBatch]::Read($Recorder)', '$Recorder.ReadBatch()')))

function Check-Gate($Kind, $Media, $ExpectedMid, $ActualMid, $Refusal) {
    $ExpectedMedia = $Media
    $recorder = [PSCustomObject]@{ Batch = $ActualMid; Locked = $false; Reads = 0 }
    $recorder | Add-Member ScriptMethod AcquireExclusiveAccess {
        param($Force, $Client)
        if ($Force -or $Client -ne 'discprobe' -or $this.Locked) { throw 'Unexpected exclusive access request' }
        $this.Locked = $true
    }
    $recorder | Add-Member ScriptMethod ReadBatch {
        if (-not $this.Locked) { throw 'ATIP read without exclusive recorder access' }
        $this.Reads += 1
        return $this.Batch
    }
    $recorder | Add-Member ScriptMethod ReleaseExclusiveAccess { $this.Locked = $false }
    $fmt = [PSCustomObject]@{
        CurrentPhysicalMediaType = $Kind
        MediaHeuristicallyBlank = $true
        FreeSectorsOnMedia = 1000000
        TotalSectorsOnMedia = 1000000
        NextWritableAddress = 0
        SupportedWriteSpeedDescriptors = @([PSCustomObject]@{ WriteSpeed = 600; RotationTypeIsPureCAV = $false })
    }
    try {
        $lines = & $gate
        if ($Refusal -or $lines[-1] -ne 'passed') { throw "Unexpected gate result for type $Kind" }
    } catch {
        if (-not $Refusal -or $_.Exception.Message -notlike "*$Refusal*") { throw }
    }
    if ($recorder.Locked -or $recorder.Reads -ne [int][bool]$ExpectedMid) { throw 'Unexpected ATIP access' }
    Write-Output "IMAPI fixture: type $Kind, expected $Media, $Refusal"
}

Check-Gate 9 'cd' '' '' 'the drive holds DVD-R. Insert a blank CD'
Check-Gate 8 'cd' '' '' 'the drive holds DVD+R DL. Insert a blank CD'
Check-Gate 2 'cd' '' '' ''
Check-Gate 2 'cd' 'ATIP 97:26:66' 'ATIP 97:26:66' ''
Check-Gate 2 'cd' 'ATIP 97:26:66' 'ATIP 97:27:00' 'Wrong CD batch'
Check-Gate 2 'cd' 'ATIP 97:26:66' '' ''   # an unreadable batch only warns
Check-Gate 2 'dvd' '' '' 'the drive holds CD-R. Insert a blank DVD'
Check-Gate 9 'dvd' '' '' ''
