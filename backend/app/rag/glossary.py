"""Türkçe ↔ İngilizce havacılık terimleri sözlüğü.

Standartların çoğu İngilizce, SHGM mevzuatı Türkçedir. Gemini kapalıyken (veya sorgu analizi
başarısız olduğunda) bile "yazılım doğrulama" sorusunun "software verification" maddelerini,
"maintenance organisation" sorusunun da SHT-145 maddelerini bulabilmesi için sorgu bu sözlükle
genişletilir. Türkçe sondan eklemeli olduğundan eşleşme kök (önek) üzerinden yapılır:
"yazılımın", "yazılımları" → "yazılım".
"""
from __future__ import annotations

# (Türkçe kökler, İngilizce karşılıklar). Çok kelimeli kökler sorgu metninde aranır.
PAIRS: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (("yazılım",), ("software",)),
    (("donanım",), ("hardware", "electronic hardware")),
    (("emniyet yönetim", "emniyet yönetimi"), ("safety management system", "sms")),
    (("emniyet", "güvenlik"), ("safety",)),
    (("siber",), ("cybersecurity", "security")),
    (("tehlike",), ("hazard",)),
    (("risk",), ("risk",)),
    (("doğrula",), ("verification",)),
    (("geçerle", "validasyon"), ("validation",)),
    (("test",), ("test", "testing")),
    (("sertifika",), ("certification", "certificate")),
    (("tip sertifika",), ("type certificate",)),
    (("ek tip sertifika",), ("supplemental type certificate", "stc")),
    (("sürekli uçuşa elverişlilik",), ("continuing airworthiness",)),
    (("uçuşa elverişlilik", "uçuşa elverişli"), ("airworthiness",)),
    (("elverişlilik direktif",), ("airworthiness directive",)),
    (("bakım",), ("maintenance",)),
    (("onarım", "tamir"), ("repair",)),
    (("onarım istasyon",), ("repair station",)),
    (("tadilat", "değişiklik", "modifikasyon"), ("alteration", "modification", "change")),
    (("gereksinim", "gereklilik", "şartlar"), ("requirement",)),
    (("izlenebilir",), ("traceability",)),
    (("yapısal kapsam",), ("structural coverage",)),
    (("kapsam",), ("scope", "coverage")),
    (("yapılandırma", "konfigürasyon"), ("configuration management",)),
    (("kalite",), ("quality assurance",)),
    (("plan",), ("plan", "planning")),
    (("elektromanyetik",), ("electromagnetic", "emi", "emc")),
    (("girişim", "parazit"), ("interference",)),
    (("yıldırım",), ("lightning",)),
    (("hirf", "yüksek yoğunluklu"), ("hirf", "high intensity radiated fields")),
    (("radyasyon", "ışıma", "yayınım"), ("radiated", "radiation")),
    (("emisyon", "yayılım"), ("emission",)),
    (("duyarlılık", "bağışıklık"), ("susceptibility",)),
    (("çevresel", "çevre koşul"), ("environmental",)),
    (("titreşim",), ("vibration",)),
    (("sıcaklık",), ("temperature",)),
    (("nem",), ("humidity",)),
    (("şok",), ("shock",)),
    (("irtifa", "basınç"), ("altitude", "pressure")),
    (("elektrik güc", "güç kaynağ"), ("electric power", "power")),
    (("gerilim", "voltaj"), ("voltage",)),
    (("uçak", "hava aracı", "hava araç"), ("aircraft", "airplane")),
    (("helikopter",), ("rotorcraft", "helicopter")),
    (("motor",), ("engine",)),
    (("pervane",), ("propeller",)),
    (("parça",), ("part", "article")),
    (("komponent", "bileşen"), ("component",)),
    (("sistem",), ("system",)),
    (("arıza",), ("failure",)),
    (("arıza mod", "fmea", "fmeca"), ("failure mode", "effects analysis")),
    (("hata",), ("error", "fault")),
    (("analiz",), ("analysis",)),
    (("kritik",), ("critical", "criticality")),
    (("seviye",), ("level",)),
    (("tasarım",), ("design",)),
    (("üretim",), ("production", "manufacturing")),
    (("denetim", "teftiş"), ("audit", "surveillance", "oversight")),
    (("muayene",), ("inspection",)),
    (("kayıt", "kayıtlar"), ("records",)),
    (("personel",), ("personnel", "staff")),
    (("onaylayıcı",), ("certifying staff",)),
    (("eğitim",), ("training",)),
    (("lisans",), ("license", "licence")),
    (("el kitab",), ("manual", "exposition")),
    (("kuruluş", "organizasyon"), ("organisation", "organization")),
    (("işletme", "operatör"), ("operator",)),
    (("kaza",), ("accident",)),
    (("olay",), ("incident", "occurrence")),
    (("raporla", "bildirim"), ("reporting",)),
    (("çok çekirdek",), ("multi-core", "multicore")),
    (("işlemci",), ("processor",)),
    (("veri yolu",), ("databus", "data bus")),
    (("mimari",), ("architecture",)),
    (("güvenilirlik",), ("reliability",)),
    (("olasılık",), ("probability",)),
    (("nitelendirme", "yeterlilik"), ("qualification",)),
    (("araç nitelendirme",), ("tool qualification",)),
    (("gözden geçir", "inceleme"), ("review",)),
    (("belge", "dokümantasyon"), ("documentation", "document")),
    (("yönetim",), ("management",)),
    (("sorumlu",), ("responsibilities", "accountable")),
    (("ömür", "süre sınır"), ("life limit", "time limitation")),
    (("program",), ("program", "programme")),
    (("takip", "izleme"), ("tracking", "monitoring")),
    (("uyumluluk", "uygunluk"), ("compliance",)),
    (("kanıt",), ("evidence",)),
    (("bağımsız",), ("independence", "independent")),
    (("güvence",), ("assurance",)),
    (("sorumlu müdür",), ("accountable manager",)),
    (("tesis",), ("facility", "facilities")),
    (("ekipman", "teçhizat"), ("equipment",)),
    (("değerlendirme",), ("assessment", "evaluation")),
    (("önlem", "azaltma"), ("mitigation",)),
    (("koruma",), ("protection",)),
]


def _norm(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower() if not text.isascii() else text.lower()


def expand(query: str) -> tuple[list[str], list[set[str]]]:
    """Sorguya eklenecek karşılık terimleri ve sorgudaki 'kavram' gruplarını döndürür.

    Kavram grubu: bir sorgu kavramının tüm yazılışları (ör. {"yazılım", "software"}). Arama sonucu
    sıralamasında "sorgudaki kavramların kaçı bu maddede geçiyor" ölçüsü için kullanılır.
    """
    q = _norm(query)
    words = q.split()
    extra: list[str] = []
    concepts: list[set[str]] = []
    used_spans: list[str] = []
    # uzun kökler önce: "sürekli uçuşa elverişlilik" > "uçuşa elverişlilik"
    for tr, en in sorted(PAIRS, key=lambda p: -max(len(s) for s in p[0])):
        hit_tr = next((s for s in tr if (" " in s and s in q) or any(w.startswith(s) for w in words)), None)
        hit_en = next((e for e in en if (" " in e and e in q) or e in words or (len(e) > 4 and any(w.startswith(e) for w in words))), None)
        if not (hit_tr or hit_en):
            continue
        span = hit_tr or hit_en
        if any(span in u for u in used_spans):
            continue  # "emniyet yönetim" eşleştiyse tek başına "emniyet"i tekrar sayma
        used_spans.append(span)
        group = {*tr, *en}
        concepts.append(group)
        for term in (en if hit_tr else tr):
            if term not in extra:
                extra.append(term)
    return extra, concepts
