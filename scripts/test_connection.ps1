$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$skillRoot = Resolve-Path (Join-Path $scriptDir '..')
$runner = Join-Path $scriptDir 'run_python.ps1'

if (-not (Test-Path $runner -PathType Leaf)) {
  throw "Python runner not found: $runner"
}

$configPath = Join-Path $skillRoot 'config\config.yaml'
Write-Host "Testing connection with config: $configPath"
& $runner 'api_client.py' '--config' $configPath 'ping'
exit $LASTEXITCODE
