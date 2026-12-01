# AeroStandart AI — sunucuyu durdurur (veriler silinmez; tekrar AeroStandart.bat ile açılır)
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
Set-Location (Split-Path -Parent $PSScriptRoot)
Write-Host ''
Write-Host 'AeroStandart sunucusu durduruluyor...' -ForegroundColor Cyan
docker compose stop
if ($LASTEXITCODE -eq 0) {
    Write-Host '[OK] Durduruldu. Standartlar, kullanıcılar ve sohbetler korunuyor.' -ForegroundColor Green
} else {
    Write-Host '[!] Docker Desktop kapalıysa sunucu zaten çalışmıyordur.' -ForegroundColor Yellow
}
Write-Host ''
Start-Sleep -Seconds 3
