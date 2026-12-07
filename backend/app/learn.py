"""Eğitim modülü içeriği: "Biliyor muydun?" kartları ve proje türüne göre standart rehber profilleri.

İçerik bilinçli olarak küçük ve elle derlenmiştir; her şey katalogdaki standartlara (backend/data/standards_catalog.json)
dayanır. Rehber bir *başlangıç haritasıdır*: kesin hüküm için kaynak madde (RAG) ve güncel resmî metin esas alınır.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# "Biliyor muydun?" kartları
# ask: kartın altındaki "Asistana sor" düğmesinin göndereceği soru (RAG sohbeti)
# ---------------------------------------------------------------------------
FACTS: list[dict] = [
    {"id": 1, "topic": "Yazılım", "code": "DO-178C",
     "title": "Yazılımın seviyesi, arızanın sonucuna göre belirlenir",
     "text": "DO-178C'de yazılım Level A'dan E'ye ayrılır. Arızası felaket sonuç doğurabilen yazılım Level A'dır; "
             "seviye yükseldikçe istenen doğrulama faaliyeti ve bağımsızlık artar.",
     "ask": "DO-178C yazılım seviyeleri nasıl belirlenir ve AC 20-115D ne öngörür?"},
    {"id": 2, "topic": "Yazılım", "code": "DO-178C",
     "title": "Level A için MC/DC kapsamı beklenir",
     "text": "Yapısal kapsam analizi seviyeye göre artar: Level C'de ifade, B'de karar, "
             "A'da ise MC/DC kapsamı beklenir. Testlerin kodun neresini çalıştırdığı kanıtlanmalıdır.",
     "ask": "Yazılım seviyesine göre yapısal kapsam gereksinimleri nelerdir?"},
    {"id": 3, "topic": "Genel", "code": "Okuma rehberi",
     "title": "\"Shall\" zorunlu, \"should\" tavsiyedir",
     "text": "Standartlarda \"shall\" bir zorunluluğu, \"should\" ise önerilen uygulamayı bildirir. Uyumluluk "
             "çalışmasında hangi cümlenin hangisi olduğunu ayırmak, gereksiz iş yükünü de eksik kalmayı da önler.",
     "ask": None},
    {"id": 4, "topic": "Genel", "code": "FAA AC",
     "title": "Advisory Circular kanun değildir",
     "text": "FAA'nın AC'leri uyum için kabul edilebilir bir yol gösterir; tek yol değildir. "
             "Farklı bir yöntem seçeceksen otoriteyle önceden mutabık kalmalısın.",
     "ask": "AC 20-115D hangi yazılım standardını kabul edilebilir uyum yolu olarak tanıyor?"},
    {"id": 5, "topic": "Emniyet", "code": "MIL-STD-882E",
     "title": "Tehlike şiddeti dört kategoriye ayrılır",
     "text": "MIL-STD-882E'de şiddet: Catastrophic, Critical, Marginal, Negligible. Olasılık ise Frequent'ten "
             "Improbable'a A–E harfleriyle, ortadan kaldırılmış tehlike için F'ye kadar gider. İkisinin kesişimi risk seviyesini verir.",
     "ask": "MIL-STD-882E severity categories Catastrophic Critical Marginal Negligible TABLE I"},
    {"id": 6, "topic": "Emniyet", "code": "MIL-STD-882E",
     "title": "Önce tasarımla yok et, en son prosedüre güven",
     "text": "882E'nin azaltım sırası: tehlikeyi tasarımla ortadan kaldır → tasarımla riski düşür → emniyet cihazı ekle → "
             "uyarı ver → prosedür ve eğitim. \"Operatöre uyarı yazalım\" listenin en altındaki çözümdür.",
     "ask": "MIL-STD-882E'de risk azaltım öncelik sırası nedir?"},
    {"id": 7, "topic": "EMC", "code": "MIL-STD-461G",
     "title": "Test kodları harf harf okunur",
     "text": "461G'de C = iletilen, R = ışınımlı, E = emisyon, S = bağışıklık. "
             "Yani RE102 ışınımlı emisyon, CS114 iletilen bağışıklık testidir.",
     "ask": "MIL-STD-461G RE102 ışınım emisyonu testi neyi ölçer ve hangi frekans aralığında uygulanır?"},
    {"id": 8, "topic": "EMC", "code": "MIL-STD-464C",
     "title": "461 cihaz içindir, 464 sistemin tamamı için",
     "text": "MIL-STD-461 ekipman/alt sistem düzeyinde EMI sınırlarını verir. MIL-STD-464 ise sistemin bütününde "
             "elektromanyetik çevre etkilerini: yıldırım, statik boşalma, EMP gibi etkileri ele alır.",
     "ask": "MIL-STD-464C sistem seviyesinde hangi elektromanyetik çevre etkilerini kapsar?"},
    {"id": 9, "topic": "Çevresel", "code": "MIL-STD-810H",
     "title": "810H'yi \"olduğu gibi\" değil, uyarlayarak uygularsın",
     "text": "MIL-STD-810H bir test menüsüdür: önce cihazın yaşam döngüsünde karşılaşacağı ortamlar belirlenir, "
             "sonra yalnızca ilgili yöntemler ve seviyeler seçilir. Hepsini koşmak zorunda değilsin.",
     "ask": "MIL-STD-810H'de test uyarlama süreci nasıl yapılır?"},
    {"id": 10, "topic": "Donanım", "code": "AC 20-152A",
     "title": "Karmaşık elektronik donanımın da güvence seviyesi var",
     "text": "AC 20-152A, DO-254'ü kabul eder: FPGA ve ASIC gibi karmaşık donanım için tasarım güvence seviyeleri "
             "A–E, yazılımdaki mantığa benzer şekilde uygulanır.",
     "ask": "AC 20-152A elektronik donanım için tasarım güvence seviyelerini nasıl tanımlıyor?"},
    {"id": 11, "topic": "Donanım", "code": "AC 20-193",
     "title": "Çok çekirdekli işlemcide asıl risk girişimdir",
     "text": "Çok çekirdekli bir işlemcide çekirdekler paylaşılan kaynakları ortak kullanır; bu yüzden bir "
             "yazılımın çalışma süresi diğerinden etkilenebilir. AC 20-193 bu girişimin analizini ister.",
     "ask": "AC 20-193'e göre çok çekirdekli işlemci kullanımında hangi girişim analizleri gerekir?"},
    {"id": 12, "topic": "Sistem", "code": "AC 25.1309-1B",
     "title": "Felaket sonuçlu arıza \"son derece olası değil\" olmalı",
     "text": "Nakliye sınıfı hava araçları için 25.1309 yaklaşımında en ağır arıza durumları "
             "\"extremely improbable\" olmalıdır; bu genellikle uçuş saati başına 10⁻⁹ düzeyiyle ifade edilir.",
     "ask": "AC 25.1309-1B'de arıza durumlarının sınıflandırması ve kabul edilebilir olasılıklar nelerdir?"},
    {"id": 13, "topic": "Sistem", "code": "AC 20-174",
     "title": "Önce sistemi geliştir, sonra yazılımı ve donanımı",
     "text": "AC 20-174 sivil hava aracı ve sistemlerinin geliştirilmesi için bir çerçeve sunar. Yazılım (DO-178C) ve "
             "donanım (DO-254) güvencesi, bu sistem seviyesindeki gereksinimlerden ve emniyet analizinden beslenir.",
     "ask": "AC 20-174 sistem geliştirme sürecini nasıl tanımlıyor?"},
    {"id": 14, "topic": "Kalite", "code": "İzlenebilirlik",
     "title": "Gereksinimden teste izlenebilirlik",
     "text": "Havacılık standartlarının ortak beklentisi: her gereksinim bir tasarım öğesine, koda ve teste "
             "bağlanabilmeli; her test de bir gereksinime. İzlenebilirlik sonradan değil baştan kurulur.",
     "ask": "DO-178C'de gereksinim izlenebilirliği nasıl sağlanır?"},
    {"id": 15, "topic": "SMS", "code": "14 CFR Part 5",
     "title": "SMS dört sütunlu bir yapıdır",
     "text": "Emniyet Yönetim Sistemi: emniyet politikası, emniyet risk yönetimi, emniyet güvencesi ve emniyet "
             "teşviki. Sadece prosedür yazmak değil, geri bildirim döngüsü kurmak gerekir.",
     "ask": "14 CFR Part 5'e göre SMS'nin dört bileşeni nelerdir?"},
    {"id": 16, "topic": "Bakım", "code": "SHT-66",
     "title": "Bakım yapan kişi de kuruluş da onaylıdır",
     "text": "Bakım personelinin yetkinliği SHT-66 lisans talimatıyla, bakım yapan kuruluşun şartları SHT-145 ile, "
             "uçağın sürekli uçuşa elverişliliğinin yönetimi SHT-CAM ile ele alınır.",
     "ask": "SHT-145'e göre onaylı bakım kuruluşunda sorumlu müdür ve sertifikalandırma personeli şartları nelerdir?"},
    {"id": 17, "topic": "Bakım", "code": "AC 43.13-1B",
     "title": "Kabul edilebilir bakım ve onarım yöntemleri",
     "text": "AC 43.13-1B, hava aracı muayenesi ve onarımında kabul edilebilir yöntemleri, teknikleri ve uygulamaları "
             "toplar. Üreticinin dokümanı varsa önce o esastır; AC 43.13 genel bir referanstır.",
     "ask": "AC 43.13-1B hangi bakım ve onarım yöntemlerini kapsıyor?"},
    {"id": 18, "topic": "Sertifikasyon", "code": "MIL-HDBK-516C",
     "title": "Askeri hava aracının uçuşa elverişliliği de kriterlerle ölçülür",
     "text": "MIL-HDBK-516C, DoD hava araçları için uçuşa elverişlilik sertifikasyon kriterlerini; yapılar, sistem "
             "emniyeti, yazılım, elektromanyetik etkiler gibi bölümler altında toplar.",
     "ask": "MIL-HDBK-516C yazılım ve sistem emniyeti kriterleri nelerdir?"},
    {"id": 19, "topic": "Yazılım", "code": "NASA-STD-8739.8B",
     "title": "Yazılım emniyeti ayrı bir iştir",
     "text": "NASA-STD-8739.8B yazılım güvencesi ile yazılım emniyetini birlikte ele alır: "
             "yazılımın tehlikeye katkısı belirlenir ve ona göre analiz ve doğrulama düzeyi seçilir.",
     "ask": "NASA-STD-8739.8B yazılım emniyeti için hangi faaliyetleri ister?"},
    {"id": 20, "topic": "Genel", "code": "Revizyon",
     "title": "Standart adındaki harf revizyondur",
     "text": "461G, 810H, 882E gibi adlardaki son harf revizyonu gösterir. Projen hangi revizyona göre belgelenmiş "
             "olursa olsun, sözleşmede veya sertifikasyon planında revizyonu açıkça yazmak gerekir.",
     "ask": None},
    {"id": 21, "topic": "Güç", "code": "MIL-STD-704F",
     "title": "Hava aracı elektrik gücü de standartlaştırılmıştır",
     "text": "MIL-STD-704F, hava aracı elektrik güç karakteristiklerini tanımlar: gerilim, frekans, anormal durumlar, geçici "
             "olaylar. Cihazın besleme bozulmalarına dayanıklılığı bu tanıma göre doğrulanır.",
     "ask": "MIL-STD-704F hava aracı elektrik gücü için hangi karakteristikleri tanımlıyor?"},
    {"id": 22, "topic": "Genel", "code": "V&V",
     "title": "Verification ile validation aynı şey değildir",
     "text": "Verification: \"ürünü gereksinimlere göre doğru mu yaptık?\" Validation: \"gereksinimler doğru mu, doğru "
             "ürünü mü yaptık?\" Standartlar ikisini de ister; birini yapmak diğerinin yerine geçmez.",
     "ask": None},
]

# ---------------------------------------------------------------------------
# Rehber profilleri
# keywords: ASCII-katlanmış (ç→c, ğ→g, ı→i, ö→o, ş→s, ü→u) küçük harf kökler
# ---------------------------------------------------------------------------
def _s(code: str, why: str, todo: list[str], issuer: str = "", title: str = "") -> dict:
    return {"code": code, "issuer": issuer, "title": title, "why": why, "todo": todo}


PROFILES: dict[str, dict] = {
    "drone": {
        "label": "İHA / Dron",
        "keywords": ["dron", "drone", "iha", "uav", "uas", "kopter", "copter", "insansiz", "otonom", "autonomous"],
        "includes": ["safety", "sw", "emc", "env"],
        "standards": [
            _s("SHGM İHA Talimatı SHT-İHA", "Sivil bir İHA'nın Türkiye'de nasıl kayıt edileceğini, hangi sınıfta sayılacağını ve "
               "hangi izinle uçurulacağını belirler.",
               ["Ağırlık ve operasyon sınıfını belirle", "Kayıt, pilot ve uçuş izni şartlarını kontrol et",
                "Güncel talimat sürümünü SHGM'den doğrula"], issuer="SHGM"),
            _s("EU 2019/947 • SORA", "Avrupa'da operasyon açık / özel / sertifikalı kategoriye ayrılır; özel kategoride "
               "risk, SORA yöntemiyle değerlendirilir.",
               ["Operasyonunu kategori bazında sınıflandır", "Yer ve hava riski için SORA çalışması planla"], issuer="EASA / JARUS"),
        ],
        "pitfalls": ["Kategoriye karar vermeden sivil/askeri ayrımı ve ağırlık netleşmeden tasarıma başlamak",
                     "Veri bağı ve otonom uçuş modlarının arıza senaryolarını, örneğin link veya GPS kaybını, analiz etmemek"],
        "questions": ["Araç sivil mi askeri mi?", "Kalkış ağırlığı ve uçuş bölgesi ne: şehir, kırsal, kontrollü hava sahası?",
                      "Otonom uçuş veya insan üstünde uçuş var mı?"],
    },
    "safety": {
        "label": "Sistem Emniyeti",
        "keywords": ["emniyet", "risk", "tehlike", "hazard", "safety", "fha", "arıza", "ariza", "can guvenligi", "kaza"],
        "includes": [],
        "standards": [
            _s("MIL-STD-882E", "Tehlikeleri sistematik olarak tanımlayıp şiddet ve olasılığa göre riski sınıflandırmanın "
               "en yaygın çerçevesi.", ["Tehlike günlüğü başlat", "Şiddet × olasılık matrisini projene uyarla",
                                          "Azaltımı önce tasarımla yap, uyarı ve prosedür en sona kalsın"], "DoD"),
            _s("AC 25.1309-1B", "Arıza durumlarını sınıflandırıp kabul edilebilir olasılıkla ilişkilendiren sivil sistem "
               "emniyeti yaklaşımı; nakliye sınıfı için yazılmıştır.",
               ["Fonksiyonel tehlike analizi FHA yap", "Arıza durumlarının etki sınıfını belirle"], "FAA"),
        ],
        "pitfalls": ["Emniyet analizini en sonda, belgelemek için yapmak", "Tek bir arızayı değil, arıza kombinasyonlarını da düşünmemek"],
        "questions": ["Bir arıza sonucu can kaybı veya yaralanma olabilir mi?", "Sistemin hangi fonksiyonu kritik?"],
    },
    "sw": {
        "label": "Yazılım Güvencesi",
        "keywords": ["yazilim", "software", "firmware", "kod", "ucus kontrol", "flight control", "otopilot", "autopilot",
                     "do-178", "do178", "algoritma", "gomulu", "embedded"],
        "includes": [],
        "standards": [
            _s("AC 20-115D", "FAA'nın havacılık yazılımı için DO-178C'yi kabul ettiği belge: yazılım seviyesine göre ne kanıtlayacağını söyler.",
               ["Arızanın etkisinden yazılım seviyesini A–E arasında belirle", "Gereksinim → tasarım → kod → test izlenebilirliğini kur",
                "Seviyeye uygun yapısal kapsam planla"], "FAA"),
            _s("AC 00-69", "DO-178C uygulamasında en iyi uygulamalar ve sık yapılan hatalar.",
               ["Planlama belgelerini PSAC, SDP ve SVP kodlamadan önce hazırla"], "FAA"),
            _s("NASA-STD-8739.8B", "Yazılımın emniyete katkısını ve buna göre yazılım güvence düzeyini belirleme yaklaşımı.",
               ["Yazılımın tehlikeye katkısını analiz et"], "NASA"),
        ],
        "pitfalls": ["Kodu yazıp gereksinimleri sonradan çıkarmak", "Test kapsamı kanıtını son haftaya bırakmak"],
        "questions": ["Yazılımın arızası uçuş güvenliğini etkiler mi?", "Hangi dil ve işlemci, tek mi çok çekirdekli mi, kullanılıyor?"],
    },
    "hw": {
        "label": "Elektronik Donanım",
        "keywords": ["donanim", "hardware", "fpga", "asic", "pcb", "kart", "islemci", "elektronik", "do-254", "do254",
                     "veri yolu", "databus", "mikrodenetleyici", "controller"],
        "includes": [],
        "standards": [
            _s("AC 20-152A", "Karmaşık elektronik donanım, örneğin FPGA ve ASIC, için tasarım güvence seviyelerini ve DO-254'ü kabul eder.",
               ["Donanımın tasarım güvence seviyesini belirle", "Gereksinim ve doğrulama planını baştan yaz"], "FAA"),
            _s("AC 20-156", "Veri yolu tasarımının güvence beklentileri.", ["Veri yolu arıza modlarını analiz et"], "FAA"),
            _s("AC 20-193", "Çok çekirdekli işlemci kullanılacaksa girişim analizi şartları.",
               ["Çekirdekler arası girişimi analiz et"], "FAA"),
        ],
        "pitfalls": ["Karmaşık donanımı \"basit\" sayıp güvenceyi atlamak", "Tek çekirdek varsayımıyla tasarlayıp sonra çok çekirdeğe geçmek"],
        "questions": ["FPGA veya özel tasarım yonga var mı?", "Veri yolu olarak ne kullanılıyor?"],
    },
    "emc": {
        "label": "EMI / EMC",
        "keywords": ["emc", "emi", "elektromanyetik", "girisim", "isinim", "radyo", "parazit", "461", "464", "sizinti", "gurultu"],
        "includes": [],
        "standards": [
            _s("MIL-STD-461G", "Cihaz/alt sistem düzeyinde EMI emisyon ve bağışıklık testlerini tanımlar.",
               ["Platform türüne göre uygulanacak test kodlarını, örneğin RE102 ve CS114, seç", "Kablo ve topraklama tasarımını erken planla"], "DoD"),
            _s("MIL-STD-464C", "Sistem seviyesinde elektromanyetik çevre etkileri: yıldırım, statik boşalma, EMP vb.",
               ["Sistem seviyesinde E3 gereksinimlerini listele"], "DoD"),
            _s("AC 20-136B", "Elektrik/elektronik sistemlerde yıldırım için sivil korunma yaklaşımı.", ["Yıldırımın doğrudan ve dolaylı etkilerini değerlendir"], "FAA"),
        ],
        "pitfalls": ["EMC testini prototip bitince düşünmek; düzeltmesi çok pahalıdır", "Cihaz testini sistem seviyesi uyumla karıştırmak"],
        "questions": ["Sivil mi askeri platform mu?", "Cihaz hangi platforma takılacak: uçak, helikopter, İHA?"],
    },
    "env": {
        "label": "Çevresel Dayanım",
        "keywords": ["sicaklik", "titresim", "nem", "cevresel", "sok", "darbe", "810", "toz", "yagmur", "irtifa", "tuz", "dayanim"],
        "includes": [],
        "standards": [
            _s("MIL-STD-810H", "Cihazın yaşam döngüsündeki ortamlara göre sıcaklık, titreşim, şok ve nem laboratuvar testleri.",
               ["Çevre profilini çıkar: taşıma, depolama, görev", "Yalnızca ilgili test yöntemlerini seç"], "DoD"),
        ],
        "pitfalls": ["Tüm testleri körü körüne uygulamak veya hiç uyarlamamak", "Test seviyelerini gerçek görev profiline bağlamamak"],
        "questions": ["Cihaz hangi ortamlarda çalışacak ve taşınacak?"],
    },
    "maint": {
        "label": "Bakım & Onaylı Kuruluş",
        "keywords": ["bakim", "onarim", "repair", "maintenance", "145", "atolye", "mro", "lisans", "kuruluş", "kurulus", "sertifikalandirma"],
        "includes": [],
        "standards": [
            _s("SHT-145", "Onaylı hava aracı bakım kuruluşunun şartları; Türkiye için geçerlidir.",
               ["Sorumlu müdür, tesis, alet ve personel şartlarını kontrol et", "Bakım organizasyon el kitabını hazırla"], "SHGM"),
            _s("SHT-66", "Bakım personeli lisans ve yetkilendirme şartları.", ["Sertifikalandırma personelinin lisanslarını doğrula"], "SHGM"),
            _s("SHT-CAM", "Hava aracının sürekli uçuşa elverişliliğinin yönetimi.", ["Bakım programı ve kayıt sistemini kur"], "SHGM"),
            _s("AC 43.13-1B", "Muayene ve onarımda kabul edilebilir yöntemler; üretici dokümanı yoksa genel referanstır.", [], "FAA"),
            _s("14 CFR Part 145", "ABD onaylı bakım istasyonu şartları.", [], "FAA"),
        ],
        "pitfalls": ["Üretici dokümanı yerine genel referansa dayanmak", "Personel yetkisini ve kayıtları dağınık tutmak"],
        "questions": ["SHGM mi, FAA mi onayı hedefleniyor?", "Hangi hava aracı tipi bakılacak?"],
    },
    "sms": {
        "label": "Emniyet Yönetimi",
        "keywords": ["sms", "emniyet yonetim", "emniyet kulturu", "safety management", "raporlama", "olay bildirimi"],
        "includes": [],
        "standards": [
            _s("SHY-SMS", "Türkiye'de sivil havacılıkta Emniyet Yönetim Sistemi yönetmeliği.", ["Dört bileşenin kuruluşta nasıl karşılandığını eşleştir"], "SHGM"),
            _s("14 CFR Part 5", "ABD'de SMS gereklilikleri.", [], "FAA"),
            _s("AC 120-92B", "Hizmet sağlayıcılar için SMS uygulama rehberi.", [], "FAA"),
        ],
        "pitfalls": ["SMS'yi sadece doküman seti sanmak", "Raporlama kültürünü kurmadan prosedür yazmak"],
        "questions": ["Kuruluşun faaliyeti nedir: bakım, işletme, üretim?"],
    },
    "cert": {
        "label": "Sertifikasyon & Uçuşa Elverişlilik",
        "keywords": ["sertifika", "certification", "uygunluk", "ucusa elverisli", "airworthiness", "stc", "tip sertifika", "onay", "type cert"],
        "includes": [],
        "standards": [
            _s("14 CFR Part 21", "Ürün ve parça sertifikasyon prosedürleri: tip sertifikası, STC ve benzeri.", ["Sertifikasyon yolunu: TC, STC veya ETSO belirle"], "FAA"),
            _s("AC 21-40A", "Ek tip sertifikası STC edinme rehberi.", [], "FAA"),
            _s("AC 20-174", "Sivil hava aracı ve sistemleri geliştirme çerçevesi.", ["Sistem seviyesi gereksinimleri ve emniyet analizini bağla"], "FAA"),
            _s("MIL-HDBK-516C", "DoD hava araçları için uçuşa elverişlilik sertifikasyon kriterleri.", [], "DoD"),
        ],
        "pitfalls": ["Sertifikasyon otoritesiyle geç temas kurmak", "Uyum yöntemini baştan kararlaştırmamak"],
        "questions": ["Sivil mi askeri mi onay hedefleniyor?", "Yeni bir ürün mü, mevcut uçakta değişiklik mi?"],
    },
    "power": {
        "label": "Elektrik Gücü",
        "keywords": ["guc", "besleme", "voltaj", "gerilim", "704", "28v", "power", "jenerator"],
        "includes": [],
        "standards": [
            _s("MIL-STD-704F", "Hava aracı elektrik güç karakteristikleri; cihazın beslemeye dayanıklılığı buna göre doğrulanır.",
               ["Normal ve anormal besleme koşullarını listele", "Güç kesintisi ve geçici olaylarda davranışı doğrula"], "DoD"),
        ],
        "pitfalls": ["Sadece nominal gerilimde test etmek"],
        "questions": ["Cihaz hangi besleme: DC mi AC mi? ile çalışacak?"],
    },
}

_FOLD = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})


def fold(text: str) -> str:
    t = text.replace("İ", "i").replace("I", "ı").lower().translate(_FOLD)
    return re.sub(r"\s+", " ", t)


def _hit(key: str, text: str) -> bool:
    # Kısa kısaltmalar ("iha", "uas", "emc") başka kelimelerin içinde eşleşmesin
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(key) + r"(?:lar|ler|si|i|in)?(?![a-z0-9])", text)) if len(key) <= 4 else key in text


def detect_profiles(text: str) -> list[str]:
    """Metindeki anahtar kelimelere göre eşleşen profilleri (en güçlüden zayıfa) döndürür."""
    t = fold(text)
    scores: dict[str, int] = {}
    for pid, p in PROFILES.items():
        n = sum(1 for k in p["keywords"] if _hit(fold(k), t))
        if n:
            scores[pid] = n
    ordered = sorted(scores, key=lambda k: (-scores[k], list(PROFILES).index(k)))
    # İHA gibi kapsayıcı profillerin alt konularını ekle
    out: list[str] = []
    for pid in ordered:
        for x in [pid, *PROFILES[pid]["includes"]]:
            if x not in out:
                out.append(x)
    return out


def build_guide(profile_ids: list[str], limit: int = 8) -> dict:
    """Profillerden tekrarsız standart listesi, tuzaklar ve soru önerileri toplar."""
    standards: list[dict] = []
    seen: set[str] = set()
    pitfalls: list[str] = []
    questions: list[str] = []
    for pid in profile_ids:
        p = PROFILES[pid]
        for s in p["standards"]:
            if s["code"] not in seen and len(standards) < limit:
                seen.add(s["code"])
                standards.append({**s, "topic": p["label"]})
        pitfalls += [x for x in p["pitfalls"] if x not in pitfalls]
        questions += [x for x in p["questions"] if x not in questions]
    return {
        "topics": [PROFILES[p]["label"] for p in profile_ids],
        "standards": standards,
        "pitfalls": pitfalls[:4],
        "questions": questions[:3],
    }
