# Yönetici olarak çalışır (başlatıcı gerekirse kendisi çağırır): telefonun bilgisayardaki Metro (8081)
# ve API (8000) portlarına erişmesine izin verir. Okul/kafe Wi-Fi'ları Windows'ta genelde "Ortak" ağ
# sayıldığından Metro kuralı tüm ağ profilleri için eklenir.
$rules = @(
    @{ Name = 'AeroStandart Metro 8081 (tum aglar)'; Port = 8081; Profile = 'Any' },
    @{ Name = 'AeroStandart API 8000'; Port = 8000; Profile = 'Private,Domain' }
)
foreach ($r in $rules) {
    if (-not (Get-NetFirewallRule -DisplayName $r.Name -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -DisplayName $r.Name -Direction Inbound -Protocol TCP -LocalPort $r.Port -Action Allow -Profile $r.Profile | Out-Null
    }
}
Write-Host 'Güvenlik duvarı kuralları hazır (8081, 8000).' -ForegroundColor Green
Start-Sleep -Seconds 2
