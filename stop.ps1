$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    # zastavi vsechny kontejnery aplikace a jejich potomky; zachova datove svazky.
    docker compose down --timeout 20
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose shutdown failed.' }
} finally { Pop-Location }
