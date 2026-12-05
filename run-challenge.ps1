$ErrorActionPreference = 'Stop'
$timer = [System.Diagnostics.Stopwatch]::StartNew()
docker build -t yubi-portfolio .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
New-Item -ItemType Directory -Force -Path results | Out-Null
$results = (Resolve-Path results).Path
docker run --rm --mount "type=bind,source=$results,target=/app/results" yubi-portfolio
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$timer.Stop()
Write-Host "Build and execution seconds: $($timer.Elapsed.TotalSeconds)"
