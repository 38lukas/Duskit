# Full check: ruff, format, mypy, import-linter, pytest with core coverage gate.
# Stops at the first failure, prints one line per passing step and at most
# 60 lines of relevant output for the failing step. Exit code 1 on failure.
$ErrorActionPreference = 'Continue'
Set-Location (Join-Path $PSScriptRoot '..')

$maxLines = 60
$steps = @(
    @{ Name = 'ruff check';    Cmd = @('ruff', 'check', '--output-format=concise'); Tail = $false },
    @{ Name = 'ruff format';   Cmd = @('ruff', 'format', '--check');               Tail = $false },
    @{ Name = 'mypy';          Cmd = @('mypy');                                     Tail = $false },
    @{ Name = 'import-linter'; Cmd = @('lint-imports', '--no-cache');               Tail = $false },
    @{ Name = 'pytest';        Cmd = @('pytest', '-q', '--tb=short', '--cov');      Tail = $true }
)

foreach ($step in $steps) {
    $cmd = $step.Cmd
    $output = & uv run --quiet @cmd 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    if ($code -eq 0) {
        Write-Host "OK   $($step.Name)"
        continue
    }
    Write-Host "FAIL $($step.Name) (exit $code)"
    $lines = @($output | Where-Object { $_.Trim() -ne '' })
    if ($step.Tail) {
        $lines = $lines | Select-Object -Last $maxLines
    } else {
        $lines = $lines | Select-Object -First $maxLines
    }
    $lines | ForEach-Object { Write-Host $_ }
    exit 1
}
Write-Host 'All checks passed.'
exit 0
