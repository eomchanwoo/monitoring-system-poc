$ErrorActionPreference = "Stop"

docker compose up -d --build
python scripts/setup_superset_assets.py
python scripts/build_superset_dashboard.py

Write-Host ""
Write-Host "Superset is running at http://localhost:8088"
Write-Host "Username: admin"
Write-Host "Password: admin"
Write-Host "Dashboard: http://localhost:8088/superset/dashboard/early-warning-monitoring-poc/"
