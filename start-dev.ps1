# Start both Medisphere backend (port 8000) and frontend (port 5173)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"

Write-Host "Applying database migrations and seeding synthetic demo data..."
Push-Location $backendDir
& .\.venv\Scripts\alembic.exe upgrade head
& .\.venv\Scripts\python.exe -m app.seed
Pop-Location

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$backendDir'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:PATH = 'C:\Program Files\nodejs;' + `$env:PATH; cd '$frontendDir'; npm.cmd run dev"
Write-Host "Started Medisphere backend (http://127.0.0.1:8000) and frontend (http://localhost:5173)."
