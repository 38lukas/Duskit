# Build dist/duskit/duskit.exe: full check first, then PyInstaller (onedir).
# Stops with exit code 1 on the first failure; short output.
$ErrorActionPreference = 'Continue'
Set-Location (Join-Path $PSScriptRoot '..')

& powershell -NoProfile -File scripts/check.ps1
if ($LASTEXITCODE -ne 0) {
    Write-Host 'FAIL check (build skipped)'
    exit 1
}

$output = & uv run --quiet pyinstaller packaging/duskit.spec --noconfirm --clean `
    --distpath dist --workpath build/pyinstaller --log-level WARN 2>&1 |
    ForEach-Object { "$_" }
if ($LASTEXITCODE -ne 0) {
    Write-Host "FAIL pyinstaller (exit $LASTEXITCODE)"
    $output | Where-Object { $_.Trim() -ne '' } | Select-Object -Last 40 |
        ForEach-Object { Write-Host $_ }
    exit 1
}

$exe = 'dist/duskit/duskit.exe'
if (-not (Test-Path $exe)) {
    Write-Host "FAIL missing $exe"
    exit 1
}
$mb = [math]::Round((Get-ChildItem dist/duskit -Recurse -File |
    Measure-Object Length -Sum).Sum / 1MB, 1)
Write-Host "OK   built $exe ($mb MB)"
exit 0
