# Launch Backend (FastAPI) and Frontend (Next.js) for Roblox AI Video Studio
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting Roblox AI Video Studio Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process -FilePath "$Root\backend\.venv\Scripts\python.exe" `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
  -WorkingDirectory "$Root\backend"

Write-Host "Starting Roblox AI Video Studio Frontend on http://localhost:3000 ..." -ForegroundColor Magenta
Start-Process -FilePath "npm.cmd" `
  -ArgumentList "run", "dev" `
  -WorkingDirectory "$Root\frontend"

Write-Host "Studio launched! Open http://localhost:3000 in your browser." -ForegroundColor Green
