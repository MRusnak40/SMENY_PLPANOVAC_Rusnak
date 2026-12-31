$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    # Stop all application containers and their child processes; keep data volumes.
    docker compose down --timeout 20
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose shutdown failed.' }
} finally { Pop-Location }
