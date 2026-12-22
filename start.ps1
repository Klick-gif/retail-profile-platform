$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$retailPython = $null
foreach ($relativePath in @('.venv\Scripts\python.exe', '.conda\retail\python.exe')) {
    $candidate = Join-Path $PSScriptRoot $relativePath
    if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
        continue
    }
    try {
        & $candidate -c 'import dotenv, uvicorn' *> $null
        if ($LASTEXITCODE -eq 0) {
            $retailPython = $candidate
            break
        }
    }
    catch {
        continue
    }
}
if (-not $retailPython) {
    throw 'Project Python environment was not found. Run .\setup.ps1 first.'
}
if (-not (Test-Path -LiteralPath 'frontend\dist\index.html')) {
    & (Join-Path $PSScriptRoot 'setup.ps1')
}
& $retailPython run.py
exit $LASTEXITCODE
