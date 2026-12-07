from __future__ import annotations

import random

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from .. import db
from ..deps import get_current_user
from ..guest import limit_questions
from ..learn import FACTS, PROFILES, build_guide, detect_profiles
from ..rag import gemini

router = APIRouter(prefix="/api/learn", tags=["Eğitim"])


class FactOut(BaseModel):
    id: int
    topic: str
    code: str
    title: str
    text: str
    ask: str | None = None


class CoachTurn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=2000)


class CoachIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[CoachTurn] = Field(default_factory=list, max_length=12)


class CoachStandard(BaseModel):
    code: str
    issuer: str = ""
    topic: str = ""
    why: str
    todo: list[str] = []
    document_id: int | None = None  # kütüphanede varsa Standartlar ekranına bağlanır
    ask: str | None = None  # "Asistana sor" ile derinleşmek için hazır soru


class CoachOut(BaseModel):
    reply: str
    topics: list[str]
    standards: list[CoachStandard]
    pitfalls: list[str]
    questions: list[str]  # proje hakkında netleştirici sorular (dokunulabilir)
    mode: str  # "ai" | "rehber"


@router.get("/facts", response_model=list[FactOut], summary="Biliyor muydun? kartları (karışık sırada)")
def facts(exclude: list[int] = Query(default=[]), limit: int = Query(8, ge=1, le=50),
          user: dict = Depends(get_current_user)):
    pool = [f for f in FACTS if f["id"] not in set(exclude)] or FACTS
    random.shuffle(pool)
    return pool[:limit]


STARTERS = [
    "Bir dron projesi yapıyorum; hangi standartlara dikkat etmeliyim?",
    "Askeri bir elektronik cihaz geliştiriyorum, EMC ve çevresel testler için nereden başlamalıyım?",
    "Uçuş kontrol yazılımı geliştiriyorum, hangi güvence seviyesine bakmalıyım?",
    "Küçük bir bakım atölyesi kuruyorum; onay için hangi şartlar var?",
]


@router.get("/starters", response_model=list[str], summary="Eğitim sohbeti için örnek başlangıç cümleleri")
def starters(user: dict = Depends(get_current_user)):
    return STARTERS


COACH_SYSTEM = """Sen "AeroStandart Eğitmen"sin: havacılık ve savunma standartlarını ilk kez duyan bir mühendis/öğrenciye
proje üzerinden kısaca öğreten sabırlı bir mentorsun. Kullanıcının projesini anla, ona ADAY STANDARTLAR listesinden
neye neden dikkat etmesi gerektiğini sade Türkçeyle anlat.
Kurallar:
- YALNIZCA verilen ADAY STANDARTLAR'ın kodlarını kullan; listede olmayan standart, madde numarası veya sayı UYDURMA.
- reply: 2-4 cümle. Projeyi yansıt, en önemli 1-2 noktayı vurgula, jargon geçerse bir cümleyle açıkla.
- why: her kod için bu projeye özgü TEK cümle (en fazla 25 kelime). Yalnızca listedeki kodlar için yaz.
- Parantez içi açıklama kullanma; gerekiyorsa ayrı cümle kur.
- questions: projeyi netleştirmek için en fazla 3 kısa soru (zaten cevaplanmış olanı sorma).
- Bu bir başlangıç rehberidir; kesin hüküm için kaynak maddeye bakılmalı.
Yalnızca şu JSON'u döndür: {"reply": "...", "why": {"KOD": "..."}, "questions": ["..."]}"""


def _library_ids(codes: list[str]) -> dict[str, int]:
    rows = db.fetch_all("SELECT id, code FROM documents WHERE code = ANY(%s) AND chunk_count > 0", (codes,))
    return {r["code"]: r["id"] for r in rows}


def _template_reply(topics: list[str], n: int) -> str:
    kinds = ", ".join(topics[:3])
    return (f"Anlattığına göre projen şu alanlara dokunuyor: {kinds}. Aşağıda başlaman gereken {n} standardı, "
            "her birinin neden önemli olduğunu ve ilk adımları topladım. Kartlara dokunup ilgili maddeleri asistana sorabilirsin.")


@router.post("/coach", response_model=CoachOut, summary="Projeni anlat, hangi standartlara dikkat etmen gerektiğini öğren")
def coach(body: CoachIn, user: dict = Depends(limit_questions)):
    user_text = " ".join([t.content for t in body.history if t.role == "user"] + [body.message])
    ids = detect_profiles(user_text)

    if not ids:
        return CoachOut(
            reply=("Projeni biraz daha anlatır mısın? Ne yaptığını — dron, uçuş kontrol yazılımı, elektronik kart, "
                   "bakım atölyesi gibi —, sivil mi askeri mi olduğunu ve nerede kullanılacağını yazarsan hangi standartlara "
                   "bakman gerektiğini birlikte çıkaralım."),
            topics=[], standards=[], pitfalls=[],
            questions=["Sivil mi askeri mi?", "Hangi sistem/ürün?", "Kritik bir fonksiyonu var mı?"],
            mode="rehber",
        )

    guide = build_guide(ids)
    in_lib = _library_ids([s["code"] for s in guide["standards"]])
    reply, why, questions, mode = _template_reply(guide["topics"], len(guide["standards"])), {}, guide["questions"], "rehber"

    hist = "\n".join(f"{t.role}: {t.content[:500]}" for t in body.history[-6:])
    cand = "\n".join(f"- {s['code']}: {s['why']}" for s in guide["standards"])
    ai = gemini.generate_json(
        f"Önceki konuşma:\n{hist or '(yok)'}\n\nKullanıcının son mesajı: {body.message}\n\nADAY STANDARTLAR:\n{cand}",
        COACH_SYSTEM,
    )
    if ai and isinstance(ai.get("reply"), str) and ai["reply"].strip():
        reply, mode = ai["reply"].strip()[:900], "ai"
        if isinstance(ai.get("why"), dict):
            why = {str(k): str(v)[:300] for k, v in ai["why"].items()}
        if isinstance(ai.get("questions"), list):
            qs = [str(q).strip()[:140] for q in ai["questions"] if str(q).strip()]
            questions = qs[:3] or questions

    standards = []
    for s in guide["standards"]:
        doc_id = in_lib.get(s["code"])
        standards.append(CoachStandard(
            code=s["code"], issuer=s["issuer"], topic=s["topic"], why=why.get(s["code"]) or s["why"], todo=s["todo"],
            document_id=doc_id,
            ask=(f"{s['code']} kapsamında projem için hangi maddeler ve gereksinimler önemli? Proje: {user_text[:300]}"
                 if doc_id else None),
        ))
    return CoachOut(reply=reply, topics=guide["topics"], standards=standards, pitfalls=guide["pitfalls"],
                    questions=questions, mode=mode)
