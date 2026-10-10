$ErrorActionPreference = "Stop"

# 1. Check Ollama version
Write-Host "`n[1/4] Checking Ollama version..." -ForegroundColor Cyan
ollama --version

# 2. Pull MedGemma model
Write-Host "`n[2/4] Pulling MedGemma model..." -ForegroundColor Cyan
ollama pull medgemma1.5:latest

# 3. List installed models
Write-Host "`n[3/4] Listing installed models..." -ForegroundColor Cyan
ollama ls

# 4. Run MedGemma
Write-Host "`n[4/4] Starting MedGemma..." -ForegroundColor Cyan
ollama run medgemma1.5:latest
