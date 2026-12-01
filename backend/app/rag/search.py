"""Hibrit arama: PostgreSQL tam metin (tsvector, ts_rank_cd) + pgvector (kosinüs) sonuçları
Reciprocal Rank Fusion (RRF) ile birleştirilir, ardından alan bilgisiyle yeniden sıralanır.

Neden hibrit?  Standartlarda kesin kodlar ("RE102", "145.A.30", "MC/DC", "Level A") lexical aramada,
anlam benzerliği ("yazılım doğrulama kapsamı" ↔ "structural coverage analysis") vektör aramada güçlüdür.

Sıralamaya eklenen sinyaller:
  * Standart kodu eşleşmesi   — "882", "MIL-STD-461", "AC 20-115" geçen sorularda o dokümana öncelik
  * Madde numarası eşleşmesi  — "145.A.30", "§ 21.17", "Madde 12", "4.3.2" (kod ile birlikte) doğrudan bulunur
  * Kavram kapsaması          — sorudaki kavramların (TR/EN eş anlamlılarıyla) kaçı maddede geçiyor
  * Tam ifade                 — soru metni maddede aynen geçiyorsa
  * Proje alanları / kaydedilen standartlar
  * Doküman çeşitliliği       — tek bir standardın tüm sonuçları doldurması engellenir
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .. import db
from ..config import get_settings
from .glossary import expand

STOP = {
    # en
    "the", "a", "an", "of", "to", "in", "for", "and", "or", "is", "are", "be", "on", "by", "with", "what", "which",
    "how", "when", "does", "do", "should", "shall", "must", "can", "this", "that", "it", "as", "at", "from", "i", "we",
    "my", "our", "about", "need", "required", "requirements", "there", "any", "all", "under", "per",
    # tr
    "ve", "ile", "bir", "bu", "şu", "için", "ne", "nedir", "nasıl", "hangi", "mi", "mı", "mu", "mü", "de", "da",
    "ki", "gibi", "olarak", "olan", "veya", "ya", "daha", "en", "çok", "var", "yok", "gerekir", "gerekiyor",
    "gereken", "neler", "nelerdir", "kadar", "göre", "ilgili", "hakkında", "benim", "bana", "projemde", "projem",
    "nelerdir", "midir", "mıdır", "yapmalıyım", "olmalı", "olmalıdır", "açıkla", "anlat", "özetle", "standart",
    "standardı", "standartlar", "standartları", "standardında", "maddesi", "madde", "kısaca",
}
WORD_RE = re.compile(r"[0-9A-Za-zÇĞİÖŞÜçğıöşü]+")
CODE_RE = re.compile(
    r"\b((?:MIL|DOD)-(?:STD|HDBK|PRF|DTL)-\d+[A-Z]?|DO-\d{3}[A-Z]?|ED-\d{2,3}[A-Z]?|ARP\s?\d{4}[A-Z]?|"
    r"AC\s?\d{2,3}[-.]\d+[A-Z\-\d.]*|SH[TY]-[\wÇĞİÖŞÜ.]+|CS-\d+|(?:14\s?CFR\s?)?Part[- ]\d+|AS\d{4}[A-Z]?|"
    r"NASA-STD-[\d.]+[A-Z]?)\b",
    re.I,
)
# Soru içinde madde numarası: "145.A.30", "M.A.201", "§ 21.17", "Madde 12", "4.3.2"
CLAUSE_Q_RE = re.compile(
    r"(?P<easa>\b(?:\d{2,3}|[A-Z]{1,5})\.[A-Z]{1,2}\.\d{1,3}[A-Z]?\b)"
    r"|(?:§\s*(?P<cfr>\d{1,3}\.\d{1,4}[a-z]?))"
    r"|(?:\b[Mm]adde\s+(?P<madde>\d{1,3}))"
    r"|(?P<dec>\b\d{1,2}(?:\.\d{1,3}){1,5}\b|\b\d{1,2}-\d{1,3}\b)"
)
NUM_RE = re.compile(r"\b\d{3,4}\b")


@dataclass
class SearchOptions:
    k: int = 8
    document_ids: list[int] | None = None
    category: str | None = None             # civil / defense
    issuer: str | None = None               # FAA, SHGM, DoD ...
    boost_domains: list[str] = field(default_factory=list)
    boost_document_ids: list[int] = field(default_factory=list)
    candidate_k: int | None = None
    max_per_doc: int | None = None          # bir standarttan en fazla kaç madde
    offset: int = 0


def _lower(w: str) -> str:
    return w.replace("İ", "i").replace("I", "ı").lower() if not w.isascii() else w.lower()


def tokens_for(query: str, extra_terms: list[str] | None = None) -> list[str]:
    seen: list[str] = []
    for src in [query, *(extra_terms or [])]:
        for w in WORD_RE.findall(src):
            lw = _lower(w)
            if lw in STOP or (len(lw) < 2 and not lw.isdigit()):
                continue
            if lw not in seen:
                seen.append(lw)
    return seen[:48]


def detect_codes(text: str) -> list[str]:
    return list(dict.fromkeys(m.group(1).upper().replace(" ", "") for m in CODE_RE.finditer(text)))


def _norm_code(c: str) -> str:
    return re.sub(r"[\s\-_.]", "", c).upper()


def detect_clauses(text: str) -> tuple[list[str], list[str]]:
    """(kesin atıflar, ondalık atıflar). Ondalık olanlar yalnızca standart kodu da varsa kullanılır."""
    strong, dec = [], []
    for m in CLAUSE_Q_RE.finditer(text):
        if m.group("easa"):
            strong.append(m.group("easa").upper())
        elif m.group("cfr"):
            strong.append(f"§{m.group('cfr')}")
        elif m.group("madde"):
            strong.append(f"MADDE{m.group('madde')}")
        elif m.group("dec"):
            dec.append(m.group("dec"))
    return list(dict.fromkeys(strong)), list(dict.fromkeys(dec))


def match_documents(query: str, codes: list[str]) -> list[int]:
    """Soruda adı (ya da numarası) geçen standartlar. "882" → MIL-STD-882E, "AC 20-115" → AC 20-115D."""
    docs = db.fetch_all("SELECT id, code FROM documents WHERE status <> 'failed'")
    nums = NUM_RE.findall(query)
    out: list[int] = []
    for d in docs:
        dc = _norm_code(d["code"])
        hit = any(len(nc) >= 4 and (nc in dc or dc in nc) for nc in map(_norm_code, codes))
        if not hit and nums:
            digits = re.findall(r"\d+", d["code"])
            hit = any(n in digits or any(g.startswith(n) and len(n) >= 3 for g in digits) for n in nums)
        if hit:
            out.append(d["id"])
    return out


def _tsquery(tokens: list[str]) -> tuple[str, str]:
    """(stem'lenecek sorgu, önek sorgusu). Uzun kelimeler önek olarak da aranır: "doğrula" → "doğrulama"."""
    plain = " | ".join(tokens)
    prefix = " | ".join(f"{t}:*" if len(t) >= 5 and not t.isdigit() else t for t in tokens)
    return plain, prefix


def _filters(opts: SearchOptions, params: dict) -> str:
    where = ["d.status <> 'failed'"]
    if opts.document_ids:
        where.append("d.id = ANY(%(doc_ids)s)")
        params["doc_ids"] = opts.document_ids
    if opts.category in ("civil", "defense"):
        where.append("d.category = %(category)s")
        params["category"] = opts.category
    if opts.issuer:
        where.append("lower(d.issuer) = lower(%(issuer)s)")
        params["issuer"] = opts.issuer
    return " AND ".join(where)


def lexical_search(tokens: list[str], opts: SearchOptions, limit: int) -> list[int]:
    if not tokens:
        return []
    plain, prefix = _tsquery(tokens)
    params: dict = {"q": plain, "qp": prefix, "limit": limit}
    sql = f"""
        WITH q AS (
            SELECT to_tsquery('english', %(q)s) || to_tsquery('turkish', %(q)s)
                   || to_tsquery('simple', %(qp)s) AS query
        )
        SELECT c.id
        FROM chunks c JOIN documents d ON d.id = c.document_id, q
        WHERE c.tsv @@ q.query AND {_filters(opts, params)}
        ORDER BY ts_rank_cd(c.tsv, q.query, 32) DESC, c.id
        LIMIT %(limit)s
    """
    return [r["id"] for r in db.fetch_all(sql, params)]


def vector_search(vec: list[float] | None, opts: SearchOptions, limit: int) -> list[int]:
    if vec is None:
        return []
    params: dict = {"v": str(vec), "limit": limit}
    sql = f"""
        SELECT c.id
        FROM chunks c JOIN documents d ON d.id = c.document_id
        WHERE c.embedding IS NOT NULL AND {_filters(opts, params)}
        ORDER BY c.embedding <=> %(v)s::vector
        LIMIT %(limit)s
    """
    with db.get_conn() as conn:
        conn.execute("SET LOCAL hnsw.ef_search = 100")
        return [r["id"] for r in conn.execute(sql, params).fetchall()]


def clause_lookup(strong: list[str], dec: list[str], doc_ids: list[int], opts: SearchOptions) -> list[int]:
    """Madde numarasıyla doğrudan bulma. Ondalık numaralar ("4.3.2") yalnızca adı geçen standartta aranır."""
    exact = [r.replace(" ", "").upper() for r in strong]
    # EASA tipi atıflarda alt fıkralar ve AMC/GM'ler de gelsin: "145.A.30" → "145.A.30(a)", "AMC1 145.A.30(e)"
    like = [f"%{r}%" for r in exact if not r.startswith(("MADDE", "§"))]
    dec_refs = [r.upper() for r in dec] if doc_ids else []
    if not exact and not dec_refs:
        return []
    never = "@@yok@@"  # boş liste yerine hiçbir maddeyle eşleşmeyen değer
    params: dict = {"exact": exact or [never], "like": like or [never], "dec": dec_refs or [never],
                    "scope": doc_ids or [0]}
    sql = f"""
        WITH c AS (SELECT c.*, upper(replace(c.clause_ref, ' ', '')) AS ref FROM chunks c)
        SELECT c.id FROM c JOIN documents d ON d.id = c.document_id
        WHERE ((c.ref = ANY(%(exact)s) OR c.ref LIKE ANY(%(like)s))
               OR ((c.ref = ANY(%(dec)s) OR c.ref LIKE ANY(SELECT x || '.%%' FROM unnest(%(dec)s::text[]) x WHERE x <> '@@yok@@'))
                   AND d.id = ANY(%(scope)s)))
          AND {_filters(opts, params)}
        ORDER BY (c.ref = ANY(%(exact)s) OR c.ref = ANY(%(dec)s)) DESC, c.part, length(c.ref), c.ord
        LIMIT 12
    """
    return [r["id"] for r in db.fetch_all(sql, params)]


def _snippet(content: str, terms: list[str], size: int = 260) -> str:
    text = " ".join(content.split())
    low = _lower(text)
    positions = [low.find(t) for t in terms if len(t) > 3]
    pos = min((p for p in positions if p >= 0), default=0)
    start = max(0, pos - 60)
    if start > 0:
        sp = text.find(" ", start)
        start = sp + 1 if 0 <= sp < pos else start
    out = text[start : start + size]
    if start + size < len(text):
        cut = out.rfind(" ")
        out = out[: cut if cut > size * 0.7 else size]
    return ("…" if start > 0 else "") + out + ("…" if start + len(out) < len(text) else "")


def _concept_coverage(text: str, concepts: list[set[str]]) -> float:
    if not concepts:
        return 0.0
    hit = 0
    for group in concepts:
        for term in group:
            stem = term if len(term) <= 5 else term[: max(5, len(term) - 2)]
            if stem in text:
                hit += 1
                break
    return hit / len(concepts)


def hybrid_search(
    query: str,
    opts: SearchOptions,
    *,
    extra_terms: list[str] | None = None,
    codes: list[str] | None = None,
    query_vec: list[float] | None = None,
) -> tuple[list[dict], dict]:
    s = get_settings()
    cand = opts.candidate_k or s.candidate_k
    gloss_terms, concepts = expand(" ".join([query, *(extra_terms or [])]))
    tokens = tokens_for(query, [*(extra_terms or []), *gloss_terms])
    codes = list(dict.fromkeys([*(codes or []), *detect_codes(query)]))
    strong_refs, dec_refs = detect_clauses(query)
    named_docs = match_documents(query, codes)
    if opts.document_ids:
        named_docs = [d for d in named_docs if d in opts.document_ids]

    # Gloss'ta olmayan her anlamlı sorgu kelimesi de ayrı bir kavramdır
    covered = {t for g in concepts for t in g}
    code_words = {w.lower() for c in codes for w in WORD_RE.findall(c)}
    covered_words = {w for c in covered for w in c.split() if len(w) >= 4}
    topic_query = CLAUSE_Q_RE.sub(" ", CODE_RE.sub(" ", query))  # kod ve madde no'ları konu değildir
    for t in tokens_for(topic_query):
        if t in covered or t in code_words or t.isdigit() or len(t) < 3:
            continue
        if any(t.startswith(w) or (len(t) >= 4 and w.startswith(t)) for w in covered_words):
            continue  # "araç" zaten "araç nitelendirme" kavramının parçası
        concepts.append({t})

    lex = lexical_search(tokens, opts, cand)
    vec = vector_search(query_vec, opts, cand)
    direct = clause_lookup(strong_refs, dec_refs, named_docs, opts)
    in_named: list[int] = []
    if named_docs and not opts.document_ids:
        # Adı geçen standardın içinden de aday topla (genel sonuçlarda geri planda kalmasın)
        topic = [t for t in tokens_for(topic_query, [*(extra_terms or []), *gloss_terms]) if not t.isdigit()]
        sub = SearchOptions(document_ids=named_docs, category=opts.category, issuer=opts.issuer)
        in_named = lexical_search(topic, sub, 15) if topic else []
        if query_vec is not None and topic:
            in_named += [c for c in vector_search(query_vec, sub, 15) if c not in in_named]
        if not topic and not direct:
            # Yalnızca standart adı/numarası yazıldı ("882"): standardın giriş maddelerini göster
            in_named = [r["id"] for r in db.fetch_all(
                """SELECT DISTINCT ON (document_id, ord) id, document_id, ord FROM chunks
                   WHERE document_id = ANY(%s) AND clause_ref <> '' AND part = 1
                   ORDER BY document_id, ord LIMIT 8""", (named_docs,))]

    scores: dict[int, float] = {}
    lex_rank = {cid: i + 1 for i, cid in enumerate(lex)}
    vec_rank = {cid: i + 1 for i, cid in enumerate(vec)}
    for ranks in (lex_rank, vec_rank):
        for cid, r in ranks.items():
            scores[cid] = scores.get(cid, 0) + 1 / (s.rrf_k + r)
    for i, cid in enumerate(in_named):
        scores[cid] = scores.get(cid, 0) + 1 / (s.rrf_k + 5 + i)
    for i, cid in enumerate(direct):
        scores[cid] = scores.get(cid, 0) + 0.06 - i * 0.002  # madde numarası doğrudan eşleşti

    mode = "hybrid" if vec else "lexical"
    info = {"tokens": tokens, "codes": codes, "mode": mode, "clauses": strong_refs,
            "named_documents": named_docs, "total": 0}
    if not scores:
        return [], info

    rows = db.fetch_all(
        """SELECT c.id AS chunk_id, c.document_id, c.clause_ref, c.heading, c.heading_path, c.page_start, c.page_end,
                  c.content, c.part, d.code, d.title AS doc_title, d.domains, d.category, d.issuer, d.version
           FROM chunks c JOIN documents d ON d.id = c.document_id WHERE c.id = ANY(%s)""",
        (list(scores),),
    )
    phrase = " ".join(_lower(w) for w in WORD_RE.findall(query))
    for r in rows:
        sc = scores[r["chunk_id"]]
        text = _lower(f"{r['heading_path']} {r['heading']} {r['content']}")
        cov = _concept_coverage(text, concepts)
        sc *= 0.7 + 0.6 * cov
        if len(phrase.split()) >= 2 and len(phrase) <= 80 and phrase in " ".join(WORD_RE.findall(text)):
            sc += 0.01
        if r["document_id"] in named_docs:
            sc = sc * 1.35 + 0.005
        if not r["clause_ref"] and r["heading"] == "Ön bölüm":
            sc *= 0.6  # kapak / ön söz sayfaları asıl maddelerin önüne geçmesin
        if len(r["content"].split()) < 25 and r["chunk_id"] not in direct:
            sc *= 0.85  # başlık-ağırlıklı çok kısa parçalar
        if opts.boost_domains and set(r["domains"]) & set(opts.boost_domains):
            sc *= 1.15
        if r["document_id"] in opts.boost_document_ids:
            sc *= 1.1
        r["score"] = round(sc, 5)
        r["coverage"] = round(cov, 2)
        r["lexical_rank"] = lex_rank.get(r["chunk_id"])
        r["vector_rank"] = vec_rank.get(r["chunk_id"])
        r["snippet"] = _snippet(r["content"], [t for g in concepts for t in g] + tokens)
    rows.sort(key=lambda r: r["score"], reverse=True)

    # Aynı maddenin devam parçalarını ve tek standardın baskınlığını sınırla
    cap = None if named_docs else opts.max_per_doc  # standart adı verildiyse o standarda odaklan
    out, per_doc, seen_clause = [], {}, set()
    for r in rows:
        key = (r["document_id"], r["clause_ref"]) if r["clause_ref"] else None
        if key and key in seen_clause:
            continue
        if cap and per_doc.get(r["document_id"], 0) >= cap:
            continue
        if key:
            seen_clause.add(key)
        per_doc[r["document_id"]] = per_doc.get(r["document_id"], 0) + 1
        out.append(r)
    info["total"] = len(out)
    info["highlight"] = sorted({t for g in concepts for t in g if len(t) >= 3} | {t for t in tokens if len(t) >= 3},
                               key=len, reverse=True)[:30]
    return out[opts.offset : opts.offset + opts.k], info
