# CogniTrack Local Server Setup & Launch Script

$venvDir = "venv"

if (-not (Test-Path $venvDir)) {
    Write-Host "Creating python virtual environment..." -ForegroundColor Cyan
    python -m venv $venvDir
}

Write-Host "Activating virtual environment..." -ForegroundColor Cyan
. .\venv\Scripts\Activate.ps1

Write-Host "Installing/Updating required dependencies..." -ForegroundColor Cyan
python -m pip install --upgrade pip
pip install -r requirements.txt

Write-Host "Starting CogniTrack Backend on port 5000..." -ForegroundColor Green
python app.py
