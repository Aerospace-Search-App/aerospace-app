// Expo hesabına tarayıcıyla giriş (Windows düzeltmesi).
//
// Expo CLI giriş sayfasını `cmd /c start "" <adres>` ile açıyor; adresteki "&" işaretleri cmd'de komut
// ayırıcı sayıldığı için tarayıcı eksik adresle açılıyor ve CLI hata verip girişi beklemeden kapanıyor.
// Burada CLI, BROWSER=none ile çalıştırılır (tarayıcıyı kendisi açmaz, adresi yazıp bekler); yazdığı
// adres yakalanıp tarayıcıda kabuk kullanmadan, doğru şekilde açılır.
const { spawn } = require('child_process');
const path = require('path');

const cli = process.env.AEROSTD_EXPO_CLI || path.join(__dirname, '..', 'mobile', 'node_modules', 'expo', 'bin', 'cli');
// --browser açıkça verilir: çıktı yönlendirildiğinde CLI kendini "etkileşimsiz" sayıp şifre sormaya geçmesin
const child = spawn(process.execPath, [cli, 'login', '--browser', ...process.argv.slice(2)], {
  env: { ...process.env, BROWSER: 'none' },
  stdio: ['inherit', 'pipe', 'pipe'],
});

let buffer = '';
let opened = false;

function openUrl(url) {
  opened = true;
  try {
    if (process.platform === 'win32') {
      // rundll32 adresi tek argüman olarak alır; cmd ayrıştırması yok → "&" sorun olmaz
      spawn('rundll32.exe', ['url.dll,FileProtocolHandler', url], { detached: true, stdio: 'ignore' }).unref();
    } else if (process.env.AEROSTD_OPENER) {
      spawn(process.env.AEROSTD_OPENER, [url], { stdio: 'inherit' });
    } else {
      spawn(process.platform === 'darwin' ? 'open' : 'xdg-open', [url], { detached: true, stdio: 'ignore' }).unref();
    }
    process.stdout.write('\n  >> Giriş sayfası tarayıcıda açıldı. Açılmadıysa yukarıdaki https://expo.dev/login?... adresini kopyalayıp tarayıcıya yapıştırın.\n\n');
  } catch (e) {
    process.stdout.write('\n  >> Tarayıcı açılamadı; yukarıdaki https://expo.dev/login?... adresini kopyalayıp tarayıcıya yapıştırın.\n\n');
  }
}

function watch(stream, out) {
  stream.on('data', (d) => {
    out.write(d);
    if (opened) return;
    buffer += d.toString();
    const m = buffer.match(/https:\/\/expo\.dev\/login\?[^\s"'<>]+/);
    if (m) openUrl(m[0]);
  });
}
watch(child.stdout, process.stdout);
watch(child.stderr, process.stderr);

child.on('exit', (code) => process.exit(code ?? 1));
child.on('error', (e) => {
  console.error('Expo CLI çalıştırılamadı:', e.message);
  process.exit(1);
});
