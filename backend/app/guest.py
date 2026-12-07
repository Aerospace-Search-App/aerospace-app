"""Misafir oturumu sınırları. Uygulama QR ile herkese açıldığında Gemini kotası tükenmesin diye.

Sayaçlar bellekte tutulur (tek sunucu süreci); sunucu yeniden başlayınca sıfırlanır.
"""
from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import Depends, HTTPException, status

from .config import get_settings
from .deps import get_current_user

_lock = threading.Lock()
_per_user: dict[int, int] = {}
_events: dict[str, deque] = {}


def _hit_hourly(name: str, limit: int, message: str) -> None:
    now = time.monotonic()
    with _lock:
        q = _events.setdefault(name, deque())
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)
        q.append(now)


def check_new_guest() -> None:
    s = get_settings()
    if not s.guest_enabled:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Misafir girişi kapalı")
    _hit_hourly("guests", s.guest_accounts_per_hour, "Şu an çok fazla misafir var. Biraz sonra tekrar deneyin.")


def require_member(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] == "guest":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu özellik için ücretsiz hesap oluşturun")
    return user


def limit_questions(user: dict = Depends(get_current_user)) -> dict:
    """Soru üreten uçlar (sohbet, eğitim): misafir için kişi başı ve toplam saatlik sınır."""
    if user["role"] != "guest":
        return user
    s = get_settings()
    with _lock:
        used = _per_user.get(user["id"], 0)
    if used >= s.guest_question_limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Misafir soru hakkın doldu. Devam etmek için ücretsiz hesap oluştur.")
    _hit_hourly("questions", s.guest_questions_per_hour, "Misafir kullanımı çok yoğun. Biraz sonra tekrar deneyin.")
    with _lock:
        _per_user[user["id"]] = used + 1
    return user
