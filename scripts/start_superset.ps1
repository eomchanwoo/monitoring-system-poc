$ErrorActionPreference = "Stop"

docker compose up -d --build
python scripts/setup_superset_assets.py

Write-Host ""
Write-Host "Superset is running at http://localhost:8088"
Write-Host "Username: admin"
Write-Host "Password: admin"
