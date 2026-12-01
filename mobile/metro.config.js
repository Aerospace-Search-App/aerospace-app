// Metro yapılandırması: Expo varsayılanları + backend API'si için ters vekil (reverse proxy).
//
// Telefon uygulamayı Metro'dan (8081) yükler. /api ve /admin isteklerini de Metro alıp
// bilgisayardaki backend'e (localhost:8000) iletir. Böylece:
//   • Aynı Wi-Fi'da yalnızca tek port (8081) yeterli olur,
//   • "Ders modu"nda (Expo tüneli) telefon hangi ağda olursa olsun API'ye de tünel üzerinden ulaşır.
const { getDefaultConfig } = require('expo/metro-config');
const http = require('http');

const config = getDefaultConfig(__dirname);

const target = new URL(process.env.AEROSTD_API_TARGET || 'http://127.0.0.1:8000');
const PREFIXES = ['/api/', '/admin', '/docs', '/openapi.json'];
const HOP_BY_HOP = ['connection', 'keep-alive', 'proxy-connection', 'transfer-encoding', 'upgrade', 'te', 'trailer'];

function proxy(req, res) {
  const headers = { ...req.headers, host: target.host, 'x-forwarded-host': req.headers.host || '' };
  for (const h of HOP_BY_HOP) delete headers[h];
  const upstream = http.request(
    { hostname: target.hostname, port: target.port || 80, method: req.method, path: req.url, headers, timeout: 180000 },
    (up) => {
      const out = { ...up.headers };
      for (const h of HOP_BY_HOP) delete out[h];
      res.writeHead(up.statusCode || 502, out);
      up.pipe(res);
    },
  );
  upstream.on('timeout', () => upstream.destroy(new Error('timeout')));
  upstream.on('error', () => {
    if (!res.headersSent) res.writeHead(502, { 'content-type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ detail: 'Bilgisayardaki sunucuya (backend) ulaşılamadı. Docker Desktop açık ve AeroStandart çalışıyor mu?' }));
  });
  req.pipe(upstream);
}

const previous = config.server?.enhanceMiddleware;
config.server = {
  ...config.server,
  enhanceMiddleware: (middleware, server) => {
    const base = previous ? previous(middleware, server) : middleware;
    return (req, res, next) => {
      if (req.url && PREFIXES.some((p) => req.url.startsWith(p))) return proxy(req, res);
      return base(req, res, next);
    };
  },
};

module.exports = config;
