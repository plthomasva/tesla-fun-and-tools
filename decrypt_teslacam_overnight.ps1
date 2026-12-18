<#
.SYNOPSIS
    Batch-decrypts Tesla EncryptedClips, verifies each MP4 with ffmpeg, and deletes verified originals.
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$Token,

    [string]$ArchiveRoot = "G:\My Drive\TeslaCam Archive\2026-12-17",

    [switch]$KeepOriginals
)

$ErrorActionPreference = "Stop"

$VendorDir = Join-Path $PSScriptRoot "vendor\tesla-dashcam-decrypt"
if (-not (Test-Path $VendorDir)) {
    Write-Host "Cloning XGxF3/tesla-dashcam-decrypt (MIT) into $VendorDir..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Path (Split-Path $VendorDir) -Force | Out-Null
    git clone --depth 1 https://github.com/XGxF3/tesla-dashcam-decrypt.git $VendorDir
    python -m venv (Join-Path $VendorDir ".venv")
    & (Join-Path $VendorDir ".venv\Scripts\pip.exe") install -r (Join-Path $VendorDir "requirements.txt")
}

$PythonExe = Join-Path $VendorDir ".venv\Scripts\python.exe"
$DecryptScript = Join-Path $VendorDir "tesla_dashcam_decrypt.py"
$RepoPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$HostPython = if (Test-Path $RepoPython) { $RepoPython } else { "python" }
$FfmpegExe = (& $HostPython -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())").Trim()

$EncryptedDir = Join-Path $ArchiveRoot "EncryptedClips"
$DecryptedDir = Join-Path $ArchiveRoot "DecryptedClips"

if (-not (Test-Path $EncryptedDir)) {
    throw "EncryptedClips folder not found at: $EncryptedDir"
}

Write-Host "=== Step 1: Batch-decrypting EncryptedClips -> DecryptedClips ===" -ForegroundColor Cyan
& $PythonExe $DecryptScript $EncryptedDir $DecryptedDir --token $Token --batch-size 20
if ($LASTEXITCODE -ne 0) {
    Write-Warning "tesla_dashcam_decrypt.py exited with code $LASTEXITCODE (token may have expired; safe to re-run with a fresh token)."
}

Write-Host "`n=== Step 2: Verifying decrypted MP4s and removing verified encrypted originals ===" -ForegroundColor Cyan
$DecryptedFiles = Get-ChildItem -Path $DecryptedDir -Recurse -File -Filter "*.mp4"
$VerifiedCount = 0
$DeletedCount = 0
$FailedCount = 0

foreach ($DecFile in $DecryptedFiles) {
    $RelPath = $DecFile.FullName.Substring($DecryptedDir.Length).TrimStart("\")
    $OrigFile = Join-Path $EncryptedDir $RelPath

    if ($DecFile.Length -lt 1024) {
        Write-Warning "Skipping suspiciously small file ($($DecFile.Length) bytes): $RelPath"
        $FailedCount++
        continue
    }

    $null = & $FfmpegExe -v error -i $DecFile.FullName -c copy -f null - 2>&1
    if ($LASTEXITCODE -eq 0) {
        $VerifiedCount++
        if ((-not $KeepOriginals) -and (Test-Path $OrigFile)) {
            Remove-Item -Path $OrigFile -Force
            $DeletedCount++
        }
    } else {
        Write-Warning "Verification failed for $RelPath — keeping original encrypted file."
        $FailedCount++
    }
}

Write-Host "`n=== Step 3: Syncing companion event.json metadata files ===" -ForegroundColor Cyan
$EventFiles = Get-ChildItem -Path $EncryptedDir -Recurse -File -Filter "event.json"
$SyncedEventsCount = 0

foreach ($EventFile in $EventFiles) {
    $RelPath = $EventFile.FullName.Substring($EncryptedDir.Length).TrimStart("\")
    $DestEventFile = Join-Path $DecryptedDir $RelPath
    $DestEventDir = Split-Path $DestEventFile -Parent

    if (-not (Test-Path $DestEventDir)) {
        continue
    }

    if ($KeepOriginals) {
        Copy-Item -Path $EventFile.FullName -Destination $DestEventFile -Force
    } else {
        Move-Item -Path $EventFile.FullName -Destination $DestEventFile -Force
    }
    $SyncedEventsCount++
}

Write-Host "`n=== Summary ===" -ForegroundColor Green
Write-Host "Verified decrypted MP4s : $VerifiedCount"
Write-Host "Deleted encrypted files : $DeletedCount"
Write-Host "Synced event.json files : $SyncedEventsCount"
Write-Host "Failed verifications    : $FailedCount"
