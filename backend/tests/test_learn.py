"""Eğitim modülü — veritabanı gerektirmeyen birim testleri."""
from app.learn import FACTS, PROFILES, build_guide, detect_profiles


def test_drone_project_pulls_related_topics():
    ids = detect_profiles("Bir dron projesi yapıyorum, otonom uçacak")
    assert ids[0] == "drone" and {"safety", "sw", "emc"} <= set(ids)


def test_short_keywords_do_not_match_inside_words():
    assert detect_profiles("ihale hazırlıyorum") == []


def test_turkish_case_folding():
    assert "hw" in detect_profiles("FPGA KARTI tasarlıyorum")


def test_guide_has_no_duplicate_standards_and_is_capped():
    g = build_guide(list(PROFILES), limit=8)
    codes = [s["code"] for s in g["standards"]]
    assert len(codes) == len(set(codes)) <= 8


def test_facts_are_well_formed():
    assert len({f["id"] for f in FACTS}) == len(FACTS)
    assert all(f["title"] and f["text"] and f["code"] for f in FACTS)
