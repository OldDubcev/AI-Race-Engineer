# Upload original approved transparent PNGs to the ARE 0.9 feature branch.
# Never touches main, releases, launcher or user Data. Requires an authorized
# git credential on the developer's PC and the original archive.
param(
    [Parameter(Mandatory=$true)][string]$Archive,
    [string]$Repository = "https://github.com/OldDubcev/AI-Race-Engineer.git"
)
$ErrorActionPreference = "Stop"
$branch = "feature/are-090-race-control-peloton-fidelity"
$archivePath = (Resolve-Path -LiteralPath $Archive).Path
Add-Type -AssemblyName System.IO.Compression.FileSystem
$expected = @{
    "assets/race_control/car-top.png" = "04cefedeef3781acebf963d65e0c74f032b47ac20fd7ad3661b12d61dc8c7d2a"
    "assets/race_control/hud-radar.png" = "812ba92bbeadf3e7968cc3da2298d81d75d25c60eb8fefc1a39072441c0e4469"
}
$folder = Join-Path ([System.IO.Path]::GetTempPath()) ("ARE-090-asset-upload-" + [guid]::NewGuid().ToString("N"))
$checkout = Join-Path $folder "repo"
[void](New-Item -ItemType Directory -Force -Path $folder)
try {
    $zip = [System.IO.Compression.ZipFile]::OpenRead($archivePath)
    try {
        foreach ($entryName in $expected.Keys) {
            $entry = $zip.GetEntry($entryName)
            if ($null -eq $entry -or $entry.Length -gt 4MB) {
                throw "Archive missing or oversized entry: $entryName"
            }
            $dest = Join-Path $folder ($entryName.Replace("/","\"))
            [void](New-Item -ItemType Directory -Force -Path (Split-Path $dest))
            $stream = [System.IO.File]::Create($dest)
            try {
                $src = $entry.Open()
                try { $src.CopyTo($stream) } finally { $src.Dispose() }
            } finally { $stream.Dispose() }
            $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $dest).Hash.ToLowerInvariant()
            if ($digest -ne $expected[$entryName]) {
                throw "Approved visual SHA-256 mismatch: $entryName"
            }
        }
    } finally { $zip.Dispose() }
    & git clone --branch $branch --single-branch $Repository $checkout
    if ($LASTEXITCODE -ne 0) { throw "Git clone failed" }
    foreach ($entryName in $expected.Keys) {
        $srcPath = Join-Path $folder ($entryName.Replace("/","\"))
        $destPath = Join-Path $checkout ($entryName.Replace("/","\"))
        [void](New-Item -ItemType Directory -Force -Path (Split-Path $destPath))
        if (Test-Path -LiteralPath $destPath) {
            $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $destPath).Hash.ToLowerInvariant()
            if ($digest -ne $expected[$entryName]) { throw "Refusing to overwrite nonmatching repository file: $entryName" }
        } else {
            Copy-Item -LiteralPath $srcPath -Destination $destPath
        }
    }
    & git -C $checkout add -- assets/race_control/car-top.png assets/race_control/hud-radar.png
    if ($LASTEXITCODE -ne 0) { throw "Git add failed" }
    & git -C $checkout diff --cached --quiet
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Approved assets already committed to $branch"
    } else {
        & git -C $checkout commit -m "assets(0.9): commit approved car and HUD PNG with verified checksums"
        if ($LASTEXITCODE -ne 0) { throw "Git commit failed" }
        & git -C $checkout push origin "HEAD:refs/heads/$branch"
        if ($LASTEXITCODE -ne 0) { throw "Git push failed; changes remain in temporary checkout" }
        Write-Host "Uploaded approved PNG assets to $branch"
    }
} finally {
    if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
}
