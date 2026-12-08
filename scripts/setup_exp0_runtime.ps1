param([string]$BootstrapPython = "python")
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    New-Item -ItemType Directory -Force .tmp | Out-Null
    $env:TEMP = Join-Path $repoRoot '.tmp'
    $env:TMP = $env:TEMP
    $env:MPLCONFIGDIR = Join-Path $repoRoot '.runtime\exp0\matplotlib'
    & $BootstrapPython scripts/prepare_exp0_runtime.py
    if ($LASTEXITCODE -ne 0) { throw "Runtime preparation failed; nothing will be substituted." }
    $exp0Python = Join-Path $repoRoot '.runtime\exp0\python\python.exe'
    & $exp0Python -m pip install --no-index --find-links .runtime/exp0/downloads --no-deps --no-compile --no-warn-script-location -r configs/exp0/requirements-loading.txt .runtime/exp0/downloads/torch-1.2.0+cpu-cp37-cp37m-win_amd64.whl
    if ($LASTEXITCODE -ne 0) { throw "Pinned native dependency installation failed." }
    & $exp0Python -c "import pkg_resources; assert pkg_resources.get_distribution('fastai').version == '1.0.59'; assert pkg_resources.get_distribution('wfdb').version == '2.2.1'"
    if ($LASTEXITCODE -ne 0) {
        & $exp0Python -m pip install --no-index --no-deps --no-build-isolation --no-compile --no-cache-dir --no-warn-script-location .runtime/exp0/downloads/fastai-1.0.59.tar.gz .runtime/exp0/downloads/wfdb-2.2.1.tar.gz
        if ($LASTEXITCODE -ne 0) { throw "Official source-package installation failed." }
    }
    & $exp0Python scripts/verify_exp0_loading.py
    if ($LASTEXITCODE -ne 0) { throw "Strict model loading failed; inspect loading_result.json." }
} finally {
    Pop-Location
}
