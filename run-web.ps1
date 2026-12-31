param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [ValidateSet("mock", "real")]
    [string]$PipelineMode = "mock"
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path

$env:MITOGEX_ROOT_DIR = $RootDir
$env:MITOGEX_PIPELINE_MODE = $PipelineMode
$env:MITOGEX_SERVE_FRONTEND = "true"

# Use local Windows AppData for SQLite/data when running from a UNC/WSL path to avoid 9P locking quirks
if (-not $env:MITOGEX_DATA_DIR) {
    if ($RootDir.StartsWith("\\")) {
        $LocalStateDir = Join-Path $env:LOCALAPPDATA "mitogex"
        New-Item -ItemType Directory -Force -Path $LocalStateDir | Out-Null
        $env:MITOGEX_DATA_DIR = Join-Path $LocalStateDir "data"
        if (-not $env:DATABASE_URL) {
            $DbPath = (Join-Path $LocalStateDir "mitogex.db") -replace "\\", "/"
            $env:DATABASE_URL = "sqlite:///$DbPath"
        }
    } else {
        $env:MITOGEX_DATA_DIR = Join-Path $RootDir "data"
    }
}

Write-Host "Starting MitoGEx Web Platform at http://${BindHost}:${Port} (mode=$PipelineMode)" -ForegroundColor Cyan
Set-Location (Join-Path $RootDir "backend")
python -m uvicorn app.main:app --host $BindHost --port $Port
