param([switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath '.env')) { throw 'Create .env with POSTGRES_PASSWORD first.' }
    if ($SkipBuild) { docker compose up -d } else { docker compose up -d --build }
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose startup failed.' }
    docker compose exec -T backend python init_db.py
    if ($LASTEXITCODE -ne 0) { throw 'Database initialization failed.' }
    docker compose exec -T backend python migrate_db.py
    if ($LASTEXITCODE -ne 0) { throw 'Database upgrade failed.' }
    Write-Output 'Frontend: http://localhost:5173 | API: http://localhost:8000/docs'
} finally { Pop-Location }
