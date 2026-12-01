# AeroStandart AI — tek tıkla başlatıcı (AeroStandart.bat bu dosyayı çalıştırır)
#  1) Docker Desktop'ı açar, veritabanı + API'yi başlatır
#  2) Gemini anahtarını gerçek bir çağrıyla test eder
#  3) Mobil uygulamayı başlatır ve QR kodunu gösterir
#     - Ders / sunum modu : telefon hangi ağda olursa olsun QR ile açılır (Expo tüneli)
#     - Aynı Wi-Fi modu   : telefon ile bilgisayar aynı ağdaysa, daha hızlı
$ErrorActionPreference = 'Continue'   # native komutların stderr çıktısı PS 5.1'de hata sayılmasın
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Host.UI.RawUI.WindowTitle = 'AeroStandart AI'
$ModeFile = Join-Path $PSScriptRoot '.son-mod'

function Say($text, $color = 'Gray') { Write-Host $text -ForegroundColor $color }
function Step($n, $text) { Write-Host ''; Write-Host "[$n/4] $text" -ForegroundColor Cyan }
function Good($text) { Write-Host "  [OK] $text" -ForegroundColor Green }
function Warn($text) { Write-Host "  [!]  $text" -ForegroundColor Yellow }
function Bad($text) { Write-Host "  [X]  $text" -ForegroundColor Red }
function Stop-WithMessage($text) {
    Bad $text
    Write-Host ''
    Read-Host 'Kapatmak için Enter tuşuna basın' | Out-Null
    exit 1
}

function Get-LanIp {
    # Varsayılan ağ geçidi olan (Wi-Fi/Ethernet) arayüzün IPv4 adresi — VirtualBox/WSL sanal ağlarını atlar
    try {
        $cfg = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1
        if ($cfg) { return ($cfg.IPv4Address | Select-Object -First 1).IPAddress }
    } catch { }
    return $null
}

function Set-EnvValue($name, $value) {
    $path = Join-Path $Root '.env'
    $lines = @(Get-Content $path -Encoding UTF8)
    $found = $false
    $lines = $lines | ForEach-Object { if ($_ -match "^$name=") { $found = $true; "$name=$value" } else { $_ } }
    if (-not $found) { $lines += "$name=$value" }
    [System.IO.File]::WriteAllLines($path, [string[]]$lines, (New-Object System.Text.UTF8Encoding($false)))
}

# Windows PowerShell 5.1, charset belirtilmemiş JSON'u Latin-1 sanıp Türkçe karakterleri bozar: baytları UTF-8 oku
function Get-Health {
    $r = Invoke-WebRequest -Uri 'http://localhost:8000/api/health' -UseBasicParsing -TimeoutSec 4
    return ([System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray()) | ConvertFrom-Json)
}

function Wait-Health($seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        try { return Get-Health } catch { Start-Sleep -Seconds 2; Write-Host '.' -NoNewline }
    }
    return $null
}

function Get-GeminiStatus {
    # Açılış testi bitene kadar bekle (en fazla ~45 sn)
    for ($i = 0; $i -lt 23; $i++) {
        try {
            $h = Get-Health
            if ($h.gemini -and $h.gemini.state -ne 'checking') { return $h }
        } catch { }
        Start-Sleep -Seconds 2
    }
    return $h
}

function Show-Gemini($h) {
    $g = $h.gemini
    switch ($g.state) {
        'ok'       { Good "Gemini BAĞLI: $($g.message)"; return $true }
        'quota'    { Good 'Gemini anahtarı ÇALIŞIYOR (Google kabul etti).'; Warn "Ancak şu an kota dolu: $($g.message)"; return $true }
        'disabled' { Warn 'Gemini KAPALI: .env dosyasında GEMINI_API_KEY yok. Uygulama çalışır ama cevaplar yalnızca alıntı olur.'; return $false }
        default    { Bad "Gemini HATA: $($g.message)"; return $false }
    }
}

Clear-Host
Write-Host ''
Write-Host '  ====================================================================' -ForegroundColor Red
Write-Host '     A E R O S T A N D A R T   A I   -   Havacılık & Savunma Standart Asistanı' -ForegroundColor Red
Write-Host '  ====================================================================' -ForegroundColor Red
Say '   Bu pencere açık kaldığı sürece uygulama çalışır. Kapatmak için pencereyi kapatın.' 'DarkGray'

# İlk çalıştırmada masaüstüne kısayol
try {
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'AeroStandart.lnk'
    if (-not (Test-Path $lnk)) {
        $sh = New-Object -ComObject WScript.Shell
        $sc = $sh.CreateShortcut($lnk)
        $sc.TargetPath = Join-Path $Root 'AeroStandart.bat'
        $sc.WorkingDirectory = $Root
        $sc.IconLocation = (Join-Path $PSScriptRoot 'aerostandart.ico') + ',0'
        $sc.Description = 'AeroStandart AI - sunucuyu ve mobil uygulamayı başlat'
        $sc.Save()
        Say '   Masaüstüne "AeroStandart" kısayolu eklendi.' 'DarkGray'
    }
} catch { }

# ---------------------------------------------------------------------------
Step 1 'Docker Desktop'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Stop-WithMessage 'Docker bulunamadı. Docker Desktop kurun: https://www.docker.com/products/docker-desktop/'
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $exe) {
        Write-Host '  Docker Desktop açılıyor (ilk açılış 1-2 dakika sürebilir)' -NoNewline
        Start-Process $exe | Out-Null
        $ready = $false
        for ($i = 0; $i -lt 90; $i++) {
            Start-Sleep -Seconds 3
            Write-Host '.' -NoNewline
            docker info *> $null
            if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        }
        Write-Host ''
        if (-not $ready) { Stop-WithMessage 'Docker Desktop başlamadı. Elle açıp tekrar deneyin.' }
    } else {
        Stop-WithMessage 'Docker Desktop çalışmıyor. Açıp birkaç saniye bekleyin, sonra tekrar deneyin.'
    }
}
Good 'Docker çalışıyor'

# ---------------------------------------------------------------------------
Step 2 'Sunucu (veritabanı + API)'
if (-not (Test-Path (Join-Path $Root '.env'))) {
    $lines = Get-Content (Join-Path $Root '.env.example') -Encoding UTF8
    $chars = [char[]](48..57 + 65..90 + 97..122)
    $secret = -join (1..48 | ForEach-Object { $chars | Get-Random })
    $lines = $lines -replace '^JWT_SECRET=.*', "JWT_SECRET=$secret"
    [System.IO.File]::WriteAllLines((Join-Path $Root '.env'), [string[]]$lines, (New-Object System.Text.UTF8Encoding($false)))
    Good '.env oluşturuldu'
}

$built = $false
for ($try = 1; $try -le 3; $try++) {
    if ($try -gt 1) { Warn "Tekrar deneniyor ($try/3)..."; Start-Sleep -Seconds 5 }
    docker compose up -d --build
    if ($LASTEXITCODE -eq 0) { $built = $true; break }
}
if (-not $built) {
    Stop-WithMessage 'Sunucu başlatılamadı. İnternet bağlantısını kontrol edin; VPN açıksa kapatıp tekrar deneyin. Ayrıntı: docker compose logs api'
}
Write-Host '  API bekleniyor' -NoNewline
$h = Wait-Health 180
Write-Host ''
if (-not $h) { Stop-WithMessage 'API yanıt vermedi. Ayrıntı için: docker compose logs api' }
Good "API hazır  (yönetim paneli: http://localhost:8000/admin)"

# ---------------------------------------------------------------------------
Step 3 'Gemini (yapay zekâ cevapları)'
$h = Get-GeminiStatus
$geminiOk = Show-Gemini $h
if (-not $geminiOk) {
    Say '  Anahtar almak için: https://aistudio.google.com/apikey  (ücretsiz; AQ. veya AIza ile başlar)' 'DarkGray'
    $ans = Read-Host '  Yeni bir Gemini anahtarı girmek ister misiniz? (E/H, varsayılan H)'
    if ($ans -match '^[eEyY]') {
        $key = (Read-Host '  Anahtarı yapıştırın').Trim().Trim('"')
        if ($key) {
            Set-EnvValue 'GEMINI_API_KEY' $key
            Say '  Anahtar kaydedildi, API yeniden başlatılıyor...' 'DarkGray'
            docker compose up -d api 2>&1 | Out-Null
            Start-Sleep -Seconds 3
            Write-Host '  API bekleniyor' -NoNewline
            $null = Wait-Health 120
            Write-Host ''
            $h = Get-GeminiStatus
            $geminiOk = Show-Gemini $h
        }
    }
}
$docs = [int]$h.documents
if ($docs -eq 0) {
    Warn 'Henüz hazır standart yok: sunucu standartları arka planda indiriyor (ilk açılışta 5-15 dk).'
} elseif ([int]$h.processing -gt 0) {
    Good "$docs standart hazır, $($h.processing) tanesi hâlâ işleniyor (uygulama bu sırada kullanılabilir)"
} else {
    Good "$docs standart hazır"
}
$chunks = [int]$h.chunks; $emb = [int]$h.embedded
if ($chunks -gt 0 -and $h.gemini.state -ne 'disabled') {
    $pct = [math]::Floor(100 * $emb / $chunks)
    if ($pct -ge 100) {
        Good "Yapay zekâ (anlamsal) indeksi tamam: $emb madde"
    } else {
        Warn "Yapay zekâ indeksi: %$pct ($emb / $chunks madde) - arka planda devam ediyor."
        Say '       Ücretsiz Gemini kotasının çoğu bu indekslemeye gider; o sırada "kota doldu" görmeniz normaldir.' 'DarkGray'
        Say '       Uygulama bu arada çalışır (cevaplar alıntı olarak gelir). Günlük kota biterse ertesi gün açılışta kaldığı yerden devam eder.' 'DarkGray'
    }
}

# ---------------------------------------------------------------------------
Step 4 'Mobil uygulama (Expo Go)'
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Stop-WithMessage 'Node.js bulunamadı. https://nodejs.org adresinden LTS sürümünü kurup tekrar deneyin.'
}
$Mobile = Join-Path $Root 'mobile'
Set-Location $Mobile
$lockHash = (Get-FileHash 'package-lock.json' -Algorithm SHA1).Hash
$stamp = Join-Path $Mobile 'node_modules\.aerostd-lock'
# Expo CLI doğrudan node ile çalıştırılır (kullanıcı klasöründe boşluk / Türkçe harf olunca npx bulamayabiliyor)
$ExpoCli = Join-Path $Mobile 'node_modules\expo\bin\cli'
if (-not (Test-Path $ExpoCli) -or -not (Test-Path $stamp) -or ((Get-Content $stamp -ErrorAction SilentlyContinue) -ne $lockHash)) {
    Say '  Bağımlılıklar kuruluyor (ilk seferde birkaç dakika)...' 'DarkGray'
    npm install --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage 'npm install başarısız oldu. İnternet bağlantısını kontrol edip tekrar deneyin.' }
    Set-Content -Path $stamp -Value $lockHash
}
if (-not (Test-Path $ExpoCli)) { Stop-WithMessage 'Expo kurulamadı (mobile\node_modules\expo yok). mobile klasöründe "npm install" çalıştırıp tekrar deneyin.' }
function Invoke-Expo { & node $ExpoCli @args }

$last = if (Test-Path $ModeFile) { (Get-Content $ModeFile -ErrorAction SilentlyContinue | Select-Object -First 1) } else { '1' }
if ($last -ne '2') { $last = '1' }
Write-Host ''
Write-Host '  Nasıl bağlanılsın?' -ForegroundColor White
Write-Host '    [1] Ders / sunum modu  - hocanın telefonu hangi ağda olursa olsun QR ile açılır' -ForegroundColor White
Write-Host '    [2] Aynı Wi-Fi modu    - telefon ile bilgisayar aynı ağda; daha hızlı' -ForegroundColor White
$mode = Read-Host "  Seçim (Enter = $last)"
if ($mode -ne '1' -and $mode -ne '2') { $mode = $last }
Set-Content -Path $ModeFile -Value $mode

# Uygulama API'ye Metro üzerinden ulaşır (mobile/metro.config.js) — sabit adres verilmesin
Remove-Item Env:EXPO_PUBLIC_API_URL -ErrorAction SilentlyContinue
Remove-Item Env:CI -ErrorAction SilentlyContinue
Remove-Item Env:EXPO_OFFLINE -ErrorAction SilentlyContinue

if ($mode -eq '1') {
    Remove-Item Env:REACT_NATIVE_PACKAGER_HOSTNAME -ErrorAction SilentlyContinue
    Invoke-Expo whoami *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host ''
        Warn 'Ders modu için bir kerelik ÜCRETSİZ Expo hesabıyla giriş gerekiyor (bu bilgisayarda hatırlanır).'
        Write-Host '       1) Birazdan tarayıcıda Expo giriş sayfası açılacak.' -ForegroundColor White
        Write-Host '       2) Hesabınız yoksa sayfadaki "Sign up" ile e-posta + kullanıcı adı + şifre girip hesap açın' -ForegroundColor White
        Write-Host '          (ya da "Continue with GitHub/Google"). E-postanıza gelen doğrulamayı onaylayın.' -ForegroundColor White
        Write-Host '       3) Giriş yapınca "Success" yazısını görüp bu pencereye dönün; gerisi otomatik.' -ForegroundColor White
        Read-Host '       Hazırsanız Enter' | Out-Null
        # Expo'nun Windows'ta tarayıcıyı açarken adresi bozma hatasını aşan yardımcı (scripts/expo-login.js)
        & node (Join-Path $PSScriptRoot 'expo-login.js')
        Invoke-Expo whoami *> $null
        if ($LASTEXITCODE -ne 0) {
            Warn 'Expo girişi yapılamadı; Aynı Wi-Fi moduna geçiliyor (telefon bilgisayarla AYNI Wi-Fi''da olmalı, mobil veri çalışmaz).'
            $mode = '2'
        }
    }
}

if ($mode -eq '2') {
    $ip = Get-LanIp
    if ($ip) { $env:REACT_NATIVE_PACKAGER_HOSTNAME = $ip }
    $rule = Get-NetFirewallRule -DisplayName 'AeroStandart Metro 8081 (tum aglar)' -ErrorAction SilentlyContinue
    if (-not $rule) {
        Say '  Telefonun bağlanabilmesi için Windows güvenlik duvarına izin ekleniyor (bir kez, yönetici onayı istenir)...' 'DarkGray'
        try {
            Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $Root 'allow-firewall.ps1')`"" | Out-Null
        } catch { Warn 'Güvenlik duvarı izni eklenemedi; telefon bağlanamazsa allow-firewall.ps1 dosyasını yönetici olarak çalıştırın.' }
    }
}

Write-Host ''
Write-Host '  ====================================================================' -ForegroundColor Red
if ($mode -eq '1') {
    Write-Host '   DERS MODU: QR kodu birazdan aşağıda çıkacak (tünel ~10-30 sn).' -ForegroundColor White
} else {
    Write-Host "   AYNI WI-FI MODU: bilgisayar IP $ip  — telefon aynı ağda olmalı." -ForegroundColor White
}
Write-Host '   Telefonda:  Android -> Expo Go uygulamasında "Scan QR code"' -ForegroundColor White
Write-Host '               iPhone  -> normal Kamera uygulamasıyla QR okutun' -ForegroundColor White
Write-Host '   Expo Go: Play Store / App Store''dan ücretsiz (SDK 58 destekli güncel sürüm).' -ForegroundColor DarkGray
Write-Host '   Expo Go açmazsa (ör. iPhone''da "incompatible"): uygulama telefon TARAYICISINDA da açılır:' -ForegroundColor Yellow
if ($mode -eq '1') {
    Write-Host '     aşağıda çıkacak "Metro: exp://...." adresindeki exp:// yerine https:// yazıp Safari/Chrome''da açın' -ForegroundColor Yellow
} else {
    Write-Host "     telefonda Safari/Chrome ile  http://${ip}:8081  adresini açın (açılmıyorsa ağ engelliyor -> [1] Ders modu)" -ForegroundColor Yellow
}
Write-Host '  ====================================================================' -ForegroundColor Red
Write-Host ''

# Önbelleği yalnızca bir kez temizle (eski sürümün sabit API adresi önbellekte kalmasın); sonraki açılışlar hızlı olur
$clearStamp = Join-Path $Mobile '.expo\aerostd-v2'
$expoArgs = @('start', $(if ($mode -eq '1') { '--tunnel' } else { '--lan' }))
if (-not (Test-Path $clearStamp)) {
    $expoArgs += '--clear'
    New-Item -ItemType Directory -Force -Path (Split-Path $clearStamp) | Out-Null
    Set-Content -Path $clearStamp -Value 'ok'
}
& node $ExpoCli @expoArgs

Write-Host ''
Say 'Mobil sunucu durdu. Sunucu (Docker) arka planda çalışmaya devam ediyor; tamamen kapatmak için Durdur.bat.' 'DarkGray'
Read-Host 'Kapatmak için Enter tuşuna basın' | Out-Null
