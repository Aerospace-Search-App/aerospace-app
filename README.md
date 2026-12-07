# AeroStandart AI — Sivil Havacılık & Savunma Standart Asistanı

Kullanıcıların projelerine ilişkin bilmeleri gereken standartları **madde ve sayfa atfıyla** önüne getiren, RAG (Retrieval-Augmented Generation) tabanlı mobil asistan.

| Katman | Teknoloji |
|---|---|
| Mobil | React Native + **Expo SDK 58** (TypeScript, Expo Router) — Expo Go ile çalışır |
| Backend | Python **FastAPI** (Swagger: `/docs`), JWT kimlik doğrulama |
| Veritabanı | **PostgreSQL 16 + pgvector** (tam metin `tsvector` + vektör, tek tabloda) |
| LLM / Embedding | Google **Gemini** (`gemini-flash-latest`, `gemini-embedding-2`, 768 boyut) |
| PDF ayrıştırma | PyMuPDF — madde (clause) bazlı parçalama |
| Web yönetim paneli | `/admin` — PDF yükleme, indeksleme durumu, arama testi |

---

## Hızlı başlangıç (Windows) — tek tık

**Gerekenler (bir kez kurulur):** Docker Desktop, Node.js 20+ (LTS), telefonda **Expo Go** (mağazadaki güncel sürüm — SDK 58), ücretsiz bir Gemini API anahtarı ([aistudio.google.com/apikey](https://aistudio.google.com/apikey); yeni anahtarlar `AQ.` ile başlar, normaldir).

**`AeroStandart.bat` dosyasına çift tıklayın** (ilk çalıştırmadan sonra masaüstündeki **AeroStandart** kısayolu da olur). Başlatıcı sırasıyla:

1. Docker Desktop kapalıysa açar ve bekler,
2. veritabanı + API'yi başlatır (ilk seferde `.env` oluşturur),
3. **Gemini'yi gerçek bir çağrıyla test eder** ve sonucu yazar: `BAĞLI` / `KOTA DOLU` / `HATA: <neden>`; anahtar yoksa ya da hatalıysa yenisini orada yapıştırabilirsiniz,
4. bağlantı türünü sorar ve QR kodunu gösterir:

| Seçenek | Ne zaman? | Not |
|---|---|---|
| **[1] Ders / sunum modu** | Hoca, misafir, okul Wi-Fi'ı — telefon **hangi ağda olursa olsun** | Expo tüneli. İlk seferde bir kerelik **ücretsiz Expo hesabı** girişi ister ([expo.dev/signup](https://expo.dev/signup)), sonra hatırlanır. |
| **[2] Aynı Wi-Fi modu** | Telefon ile bilgisayar aynı ağda (ev, telefon hotspot'u) | Daha hızlı. İlk seferde güvenlik duvarı izni için yönetici onayı ister. |

Telefonda: **Android** → Expo Go → *Scan QR code*; **iPhone** → Kamera ile QR'ı okutun. Pencere açık kaldığı sürece uygulama çalışır; sunucuyu tamamen kapatmak için **`Durdur.bat`** (veriler silinmez).

> **Nasıl tek tünel yetiyor?** Telefon uygulamayı Metro'dan (8081) yükler; Metro, `/api` isteklerini bilgisayardaki API'ye (8000) iletir (`mobile/metro.config.js`). Uygulama sunucu adresini Metro'nun adresinden kendisi çıkarır; ayar gerekmez.
>
> **Ders öncesi:** Başlatıcıyı bir kez evde çalıştırın — ilk açılışta Docker imajı derlenir ve standartlar indirilir (5-15 dk). Derste açılış ~1 dk sürer.

- Yönetim paneli: `http://localhost:8000/admin` — `admin@aerostd.dev` / `Admin12345!` (`.env` → `ADMIN_EMAIL`, `ADMIN_PASSWORD`). Panelin üstünde Gemini durumu ve **Tekrar test et** düğmesi vardır.
- Swagger: `http://localhost:8000/docs` → `/api/auth/login` ile token alın, **Authorize**'a yapıştırın.
- Gemini'yi komutla test etmek: `docker compose exec api python -m app.cli gemini`
- Eski yöntem hâlâ çalışır: `.\start-backend.ps1` ardından `.\start-mobile.ps1`.

### Manuel çalıştırma (Docker olmadan / macOS / Linux)

```bash
# PostgreSQL 16 + pgvector kurulu olmalı
cd backend && python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://kullanici:parola@localhost:5432/aerostd GEMINI_API_KEY=...
uvicorn app.main:app --host 0.0.0.0 --port 8000

cd ../mobile && npm install && npx expo start
```

---

## Mimari

```
 Expo Go (telefon)                     FastAPI                               PostgreSQL + pgvector
 ┌──────────────────┐   JWT/HTTPS   ┌───────────────────────────┐        ┌──────────────────────────┐
 │ Giriş / Kayıt     │──────────────▶│ /api/auth  (bcrypt + JWT) │        │ users, projects          │
 │ Sohbet (RAG)      │──────────────▶│ /api/chat ─┐              │        │ documents  (standartlar) │
 │ Kaynak detayı     │               │            ▼              │        │ chunks: madde metni      │
 │ Kaydedilenler     │               │  1. Sorgu analizi (Gemini)│        │   + tsvector (EN/TR)     │
 │ Projeler / öneri  │               │  2. Hibrit arama ─────────┼──SQL──▶│   + embedding vector(768)│
 └──────────────────┘               │  3. Kaynaklı cevap (Gemini)│        │ conversations, messages  │
 Web yönetim paneli ──PDF yükle────▶│ /api/admin → ingest işçisi │        │ saved_items              │
                                     └───────────────────────────┘        └──────────────────────────┘
```

### RAG hattı — neden bu tasarım?

Havacılık/savunma standartları **hiyerarşik madde numaralarıyla** yazılır ve kullanıcıların ihtiyacı "hangi maddede, hangi sayfada?" sorusunun cevabıdır. Bu yüzden sabit uzunluklu parçalama yerine:

1. **Madde bazlı parçalama** (`backend/app/rag/parser.py`)
   - Tanınan yapılar: `4.3.2 Başlık` (MIL-STD, FAA AC, NASA), `2-3. GENERAL.` (eski FAA AC), `§ 21.17` (eCFR), `145.A.30` / `AMC1 145.A.30(e)` / `M.A.201` / `CAMO.A.300` (EASA, SHGM), `Amaç` + `MADDE 1 –` (SHGM talimatları), `APPENDIX A` / `METHOD 501.7` / `CHAPTER 3` / `EK-1` / `BÖLÜM 2`.
   - Numara sırası tutarlılığı + yazı stili (kalın/büyük punto) ile gövde satırları başlık sanılmaz ("3 hours of exposure…").
   - Tekrarlayan üst/alt bilgiler ve içindekiler sayfaları atılır.
   - Uzun maddeler paragraf sınırından bölünür (en fazla ~420 kelime, 40 kelime örtüşme); madde atfı ve **başlık yolu** (`4 GENERAL › 4.3 Hazard analysis`) her parçada korunur.
   - Yapı bulunamazsa sayfa pencereli parçalamaya düşülür (atıf yine `s. 12` olarak kalır).
2. **Hibrit arama** (`backend/app/rag/search.py`)
   - Tam metin: `tsvector` = kod/madde no (A) + başlık yolu (A) + içerik (B, dile göre `english`/`turkish` kök bulma) + içerik (`simple`, kesin terimler için).
   - Vektör: Gemini embedding + pgvector HNSW (kosinüs).
   - **Reciprocal Rank Fusion** ile birleştirme, ardından yeniden sıralama:
     - **Standart adı / numarası**: "882", "AC 20-115", "MIL-STD-461" geçen sorularda o standart öne çıkar; yalnızca numara yazılırsa standardın giriş maddeleri gelir.
     - **Madde numarası ile doğrudan bulma**: `145.A.30` (alt fıkralar ve AMC/GM dahil), `§ 21.17`, `Madde 12`; `4.3.2` veya `3-2` gibi ondalık atıflar standart koduyla birlikte yazıldığında.
     - **Kavram kapsaması**: sorudaki kavramların (TR/EN eş anlamlılarıyla) kaçının maddede geçtiği; tam ifade eşleşmesine ek puan.
     - Proje alanları, kaydedilen standartlar; aynı maddenin devam parçaları tekrarlanmaz, sohbet bağlamında bir standarttan en fazla 3 madde (çeşitlilik).
   - **Türkçe soru ↔ İngilizce standart**: ~100 terimlik havacılık sözlüğü (`glossary.py`: "yazılım doğrulama" → *software verification*, "yıldırım" → *lightning*, "bakım kuruluşu" → *maintenance organisation*…) Gemini kapalıyken bile çapraz dil araması yapar; Gemini açıkken ayrıca sorguyu bağımsızlaştırır ve anahtar terim üretir.
   - Sık sorulan sorguların embedding'i ve analizi bellekte önbelleklenir (LRU).
3. **Kaynaklı cevap** (`backend/app/rag/answer.py`): Gemini yalnızca getirilen maddelere dayanarak, her hükmü `[n]` atfıyla yazar. Geçersiz atıflar temizlenir; uygulama atıfları **"Kaynak detayı"** paneline bağlar (madde metni, sürüm, vurgulu orijinal sayfa görüntüsü, PDF).
4. **Gemini anahtarı yoksa** sistem durmaz: yalnızca tam metin arama ve alıntı tabanlı cevap üretilir; anahtar eklenince eksik embedding'ler otomatik tamamlanır.

---

## Özellikler

- **Kayıt/giriş** (kullanıcı adı + e-posta, KVKK onayı), JWT, kullanıcı adıyla da giriş, kullanıcı adı ve **şifre değiştirme**
- **Sohbet**: kaynak filtresi (FAA / SHGM / DoD / NASA…), örnek sorular, takip soruları (sohbet bağlamı), "N kaynak tarandı", atıf etiketleri
- **Standartlar ekranı**: tek arama kutusu — kod, madde no veya serbest metin (TR/EN); eşleşen standartlar + vurgulu madde sonuçları, "daha fazla göster", sonuçtan tek dokunuşla **"Asistana sor"**; arama yokken kuruluşa göre gruplu liste
- **Standart içinde arama**: madde başlığı + içerik (sunucu tarafı hibrit arama)
- **Kaynak detayı**: madde metni, sürüm, sayfa; **orijinal PDF sayfası madde vurgulanmış olarak**; PDF'i ilgili sayfada açma; önceki/sonraki madde
- **Kaydedilenler**: yanıtlar ve standartlar/maddeler (yıldızlı sohbetler Sohbetler ekranının en üstünde)
- **Proje profilleri**: proje açıklaması + çalışma alanlarına göre "bilmen gereken standartlar" ve kritik maddeler; sohbeti projeye göre önceliklendirme
- **Sohbet geçmişi**: arama, gün gruplama, yıldızlama, silme
- **Tema**: Sistem / Açık / Koyu (Figma "Theme & Overlays")
- **Web yönetim paneli**: PDF yükleme (sürükle-bırak, yükleme yüzdesi), indeksleme ilerlemesi, yeniden indeksleme, silme, arama testi, **hazır standart kataloğu** (durum + "Eksikleri indir")
- **Eğitim modülü** (`backend/app/learn.py`, `/api/learn/*`, mobilde *Eğitim* ekranı): projeni sohbetle anlat; proje alanları (İHA, yazılım, donanım, EMC, çevresel, bakım, SMS, sertifikasyon…) tespit edilir ve her alan için standart, *neden önemli*, ilk adımlar ve sık yapılan hatalar kartları gelir. Gemini açıksa açıklama projeye göre kişiselleştirilir ama yalnızca elle derlenmiş aday listesindeki standartları kullanabilir; kapalıysa rehber modunda çalışır
- **"Biliyor muydun?" kartı**: giriş (boş sohbet) ekranında standartlardan 22 kısa bilgi, ~14 sn'de bir değişir; "Asistana sor" ile kaynaklı sohbete geçer
- **Misafir girişi**: hesapsız deneme; kaydetme, projeler ve ayarlar kapalı, misafir başına 15 soru (`GUEST_ENABLED=false` ile kapatılır, sınırlar `backend/app/config.py`)
- **Web sürümü**: `cd mobile && npx expo export --platform web` sonrası API, uygulamayı `/` adresinden sunar. İnternete açmadan önce `ADMIN_PASSWORD` ve `JWT_SECRET` mutlaka değiştirilmelidir
- **Sade gezinme**: profil menüsünde yalnızca Standartlar · Sohbetler · Kaydedilenler · Projelerim · Ayarlar

## Hazır gelen standartlar (`backend/data/standards_catalog.json`)

Sunucu **her açılışta** katalogdaki eksik standartları arka planda indirir (yönetim panelinden sildikleriniz hariç). 27 standart varsayılan, 2 büyük standart isteğe bağlıdır.

| Kod | Konu | Kaynak |
|---|---|---|
| AC 20-115D, AC 00-69 | Avionik yazılım güvencesi (DO-178C kabulü) ve en iyi uygulamalar | FAA |
| AC 20-152A | Elektronik donanım güvencesi (DO-254) | FAA |
| AC 20-193 | Çok çekirdekli işlemci kullanımı | FAA |
| AC 20-156 | Veri yolu (databus) güvencesi | FAA |
| AC 20-174 | Sivil hava aracı ve sistem geliştirme (ARP4754A) | FAA |
| AC 25.1309-1B | Sistem tasarımı ve emniyet analizi | FAA |
| AC 20-136B, AC 20-158A | Yıldırım koruması, HIRF | FAA |
| AC 21-40A | Ek tip sertifikası (STC) alma rehberi | FAA |
| AC 145-9A, AC 120-17B | Onarım istasyonu el kitapları, güvenilirlik programları | FAA |
| AC 120-92B | Emniyet Yönetim Sistemi (SMS) | FAA |
| 14 CFR Part 5 / 21 / 43 / 145 | SMS, sertifikasyon prosedürleri, bakım, onarım istasyonları (2025 baskısı) | FAA |
| SHT-145 | Onaylı Hava Aracı Bakım Kuruluşları Talimatı | SHGM |
| SHT-66 | Hava Aracı Bakım Personeli Lisans Talimatı | SHGM |
| SHT-CAM | Sürekli Uçuşa Elverişlilik Yönetimi Talimatı | SHGM |
| SHY-SMS | Sivil Havacılıkta Emniyet Yönetim Sistemi Yönetmeliği | SHGM |
| MIL-STD-882E | Sistem emniyeti | DoD |
| MIL-STD-461G, MIL-STD-464C | EMI/EMC, sistem seviyesi elektromanyetik çevre etkileri | DoD |
| MIL-STD-704F | Uçak elektrik gücü karakteristikleri | DoD |
| MIL-HDBK-516C | Uçuşa elverişlilik sertifikasyon kriterleri | DoD |
| NASA-STD-8739.8B | Yazılım güvencesi ve yazılım emniyeti | NASA |
| MIL-STD-810H, AC 43.13-1B *(isteğe bağlı, çok büyük)* | Çevresel testler; muayene ve onarım yöntemleri | DoD, FAA — panelden "Büyükleri de indir" veya `python -m app.cli seed --all` |

> **Lisans notu:** DO-178C, DO-254, ARP4754A, AS9100, ISO gibi standartlar ücretli/telif korumalıdır; projeye eklenmedi. Kurumunuzun lisanslı kopyalarını yönetim panelinden yükleyebilirsiniz.

## Komutlar

```bash
docker compose exec api python -m app.cli status            # doküman durumları
docker compose exec api python -m app.cli seed --all         # büyük standartlar dahil indir
docker compose exec api python -m app.cli reindex            # anahtar sonradan eklendiyse embedding tamamla
docker compose logs -f api                                   # API kayıtları
```

## Testler

```bash
cd backend && pip install pytest reportlab
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/aerostd_test pytest -q   # 12 test: ayrıştırıcı, sözlük, arama, uçtan uca API
cd mobile && npx tsc --noEmit                                                            # tip kontrolü
```

## Klasör yapısı

```
backend/
  app/main.py            FastAPI, Swagger, yaşam döngüsü (şema, admin, işçi, otomatik indirme)
  app/schema.sql         PostgreSQL şeması (pgvector, tsvector, HNSW/GIN indeksleri)
  app/routers/           auth, documents+search, chat, projects, saved, admin
  app/rag/               parser (madde bazlı), ingest (işçi), search (hibrit/RRF), gemini, answer
  app/static/admin/      Web yönetim paneli
  data/standards_catalog.json
  tests/                 ayrıştırıcı ve uçtan uca API testleri
mobile/
  src/app/               Expo Router ekranları: (auth)/login, register · (app)/home, chat/[id], history,
                         saved, profile, library, document/[id], source/[id], projects, project/[id], project/edit
  src/components/        Tasarım sistemi (ui.tsx), ChatView, overlays (çekmece, tema, kaynak detayı)
  src/theme/             Figma "Foundations" tokenları + açık/koyu tema
  src/lib/               API istemcisi, oturum (SecureStore), tipler
```
