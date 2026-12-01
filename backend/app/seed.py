"""Kamuya açık standart PDF'lerini indirip sisteme ekler (data/standards_catalog.json)."""
from __future__ import annotations

import json
import logging
import re
import threading
from pathlib import Path

import httpx

from . import db
from .config import BASE_DIR, get_settings
from .rag.ingest import DuplicateDocument, register_document, worker

log = logging.getLogger(__name__)
CATALOG = BASE_DIR / "data" / "standards_catalog.json"
DOWNLOAD_DIR = BASE_DIR / "data" / "downloads"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AeroStdAsistan/1.0 (academic project)"}


def load_catalog() -> list[dict]:
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _link_from_page(client: httpx.Client, page: str) -> str | None:
    html = client.get(page).text
    m = re.search(r'href="([^"]*download\.php\?spec=[^"]+\.pdf)"', html) or re.search(r'href="([^"]+\.pdf)"', html, re.I)
    return str(httpx.URL(page).join(m.group(1))) if m else None


def _fetch_pdf(client: httpx.Client, url: str, dest: Path, referer: str | None) -> bool:
    headers = {"Referer": referer} if referer else {}
    tmp = dest.with_suffix(".part")
    with client.stream("GET", url, headers=headers) as r:
        if r.status_code >= 400:
            log.warning("%s -> HTTP %s", url, r.status_code)
            return False
        with open(tmp, "wb") as f:
            for chunk in r.iter_bytes(1 << 16):
                f.write(chunk)
    with open(tmp, "rb") as f:
        ok = f.read(5) == b"%PDF-"
    if ok:
        tmp.replace(dest)
    else:
        tmp.unlink(missing_ok=True)
        log.warning("%s: PDF yerine başka içerik döndü", url)
    return ok


def _dest(item: dict) -> Path:
    return DOWNLOAD_DIR / (re.sub(r"[^A-Za-z0-9._-]+", "_", item["code"]) + ".pdf")


def download(item: dict, client: httpx.Client) -> Path | None:
    """Doğrudan bağlantıları sırayla dener; olmazsa standardın sayfasından indirme bağlantısını bulur."""
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest = _dest(item)
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    page = item.get("page_url")
    candidates: list[str] = [u for u in [item.get("url"), *item.get("alt_urls", [])] if u]
    for url in candidates:
        try:
            if _fetch_pdf(client, url, dest, page):
                return dest
        except httpx.HTTPError as e:
            log.warning("%s: %s", url, e)
    if page:
        try:
            link = _link_from_page(client, page)
            if link and link not in candidates and _fetch_pdf(client, link, dest, page):
                return dest
        except httpx.HTTPError as e:
            log.warning("%s sayfası açılamadı: %s", page, e)
    log.warning("%s indirilemedi", item["code"])
    return None


# Katalogdan çıkarılan (iptal edilmiş / erişilemeyen) standartlar: otomatik eklenmişse kaldırılır.
RETIRED = {"SHT-17.3", "AC 23.1309-1E"}

_sync_lock = threading.Lock()
_sync_state: dict = {"running": False, "last": None, "current": None}


def _cleanup_retired() -> None:
    for r in db.fetch_all("SELECT id, code, file_name FROM documents WHERE code = ANY(%s) AND uploaded_by IS NULL",
                          (list(RETIRED),)):
        db.execute("DELETE FROM documents WHERE id = %s", (r["id"],))
        (get_settings().storage_dir / r["file_name"]).unlink(missing_ok=True)
        log.info("Katalogdan çıkarılan standart kaldırıldı: %s", r["code"])


def _refresh_metadata(item: dict) -> None:
    """Katalogdaki başlık/alan/sürüm bilgisi değiştiyse otomatik eklenmiş kaydı günceller."""
    db.execute(
        """UPDATE documents SET title = %(title)s, issuer = %(issuer)s, category = %(category)s,
                  domains = %(domains)s, version = %(version)s, published_on = %(published_on)s, updated_at = now()
           WHERE code = %(code)s AND uploaded_by IS NULL
             AND (title, issuer, category, domains, version, published_on)
                 IS DISTINCT FROM (%(title)s, %(issuer)s, %(category)s, %(domains)s, %(version)s, %(published_on)s)""",
        {"code": item["code"], "title": item["title"], "issuer": item.get("issuer", ""),
         "category": item.get("category", "civil"), "domains": item.get("domains", []),
         "version": item.get("version", ""), "published_on": item.get("published_on", "")},
    )


def seed(include_optional: bool = False, process_inline: bool = False, codes: list[str] | None = None) -> dict:
    """Katalogdaki eksik standartları indirir ve kaydeder.

    codes verilirse yalnızca onlar (yönetici isteği: daha önce silinmiş olsalar bile) işlenir.
    process_inline=False ise ayrıştırma/indeksleme arka plan işçisine bırakılır.
    """
    from .rag.ingest import process_document

    result = {"added": [], "skipped": [], "failed": []}
    _cleanup_retired()
    existing = {r["code"] for r in db.fetch_all("SELECT code FROM documents")}
    dismissed = {r["code"] for r in db.fetch_all("SELECT code FROM catalog_dismissed")}
    wanted = set(codes or [])
    with httpx.Client(headers=UA, follow_redirects=True, timeout=180) as client:
        for item in load_catalog():
            code = item["code"]
            if wanted and code not in wanted:
                continue
            if not wanted and ((item.get("optional") and not include_optional) or code in dismissed):
                continue
            if code in existing:
                _refresh_metadata(item)
                result["skipped"].append(code)
                continue
            _sync_state["current"] = code
            try:
                path = download(item, client)
                if not path:
                    result["failed"].append(code)
                    continue
                meta = {**item, "source_url": item.get("url") or item.get("page_url", "")}
                doc_id = register_document(path, meta)
                db.execute("DELETE FROM catalog_dismissed WHERE code = %s", (code,))
                result["added"].append(code)
                log.info("Eklendi: %s (#%s)", code, doc_id)
                if process_inline:
                    process_document(doc_id)
                else:
                    worker.enqueue(doc_id)
            except DuplicateDocument:
                result["skipped"].append(code)
            except Exception as e:  # noqa: BLE001 — bir standardın hatası diğerlerini durdurmasın
                log.warning("%s indirilemedi: %s", code, e)
                result["failed"].append(code)
    _sync_state["current"] = None
    return result


def sync_catalog(include_optional: bool = False, codes: list[str] | None = None) -> dict | None:
    """seed() çağrısını tek seferde bir tane çalışacak şekilde sarar (başlangıç + yönetim paneli)."""
    if not _sync_lock.acquire(blocking=False):
        return None
    _sync_state["running"] = True
    try:
        res = seed(include_optional=include_optional, codes=codes)
        _sync_state["last"] = res
        log.info("Katalog eşitleme: %s", res)
        return res
    except Exception as e:  # noqa: BLE001
        log.warning("Katalog eşitleme başarısız: %s", e)
        _sync_state["last"] = {"added": [], "skipped": [], "failed": [], "error": str(e)}
        return None
    finally:
        _sync_state["running"] = False
        _sync_state["current"] = None
        _sync_lock.release()


def sync_in_background(include_optional: bool = False, codes: list[str] | None = None) -> bool:
    if _sync_state["running"]:
        return False
    threading.Thread(target=sync_catalog, args=(include_optional, codes), name="catalog-sync", daemon=True).start()
    return True


def catalog_status() -> dict:
    docs = {r["code"]: r for r in db.fetch_all(
        "SELECT id, code, status, chunk_count, embedded_count FROM documents ORDER BY id")}
    dismissed = {r["code"] for r in db.fetch_all("SELECT code FROM catalog_dismissed")}
    items = []
    for it in load_catalog():
        d = docs.get(it["code"])
        state = "present" if d else ("dismissed" if it["code"] in dismissed else ("optional" if it.get("optional") else "missing"))
        items.append({
            "code": it["code"], "title": it["title"], "issuer": it.get("issuer", ""), "category": it.get("category"),
            "optional": bool(it.get("optional")), "note": it.get("note", ""), "state": state,
            "document_id": d["id"] if d else None, "doc_status": d["status"] if d else None,
        })
    return {"items": items, "running": _sync_state["running"], "current": _sync_state["current"],
            "last": _sync_state["last"]}


def mark_dismissed(code: str) -> None:
    if any(it["code"] == code for it in load_catalog()):
        db.execute("INSERT INTO catalog_dismissed (code) VALUES (%s) ON CONFLICT DO NOTHING", (code,))


def auto_seed() -> None:
    """Her açılışta katalogdaki eksik standartları arka planda indirir (silinenler hariç)."""
    log.info("Standart kataloğu kontrol ediliyor...")
    sync_catalog()


def ensure_admin() -> None:
    from .security import hash_password

    s = get_settings()
    if not s.admin_email or not s.admin_password:
        return
    if db.fetch_one("SELECT 1 FROM users WHERE email = %s", (s.admin_email.lower(),)):
        return
    db.execute(
        """INSERT INTO users (email, username, full_name, password_hash, role)
           VALUES (%s, CASE WHEN EXISTS (SELECT 1 FROM users WHERE lower(username) = 'admin') THEN NULL ELSE 'admin' END,
                   %s, %s, 'admin')""",
        (s.admin_email.lower(), "Sistem Yöneticisi", hash_password(s.admin_password)),
    )
    log.info("Admin hesabı oluşturuldu: %s", s.admin_email)
