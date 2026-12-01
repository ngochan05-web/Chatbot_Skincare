$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
$envFile = Join-Path $projectRoot '.env'
$launcher = Join-Path $projectRoot 'scripts\launch_chatbot.py'
foreach ($requiredFile in @($pythonExe, $envFile, $launcher)) {
    if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
        throw "Missing required project file: $requiredFile"
    }
}
$exitCode = 1
Push-Location -LiteralPath $projectRoot
try {
    & $pythonExe $launcher --env-file $envFile @args
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $exitCode
