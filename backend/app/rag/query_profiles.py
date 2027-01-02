"""Bounded, opt-in multilingual lexical expansion; not semantic embeddings."""
import re
from backend.app.rag.normalizer import normalize_for_search

PROFILES = ("original", "bilingual-glossary")
# Deliberately small technical vocabulary. Version 1.
GLOSSARY = (
    ("encryption", "تشفير"), ("authentication", "مصادقة"),
    ("backup", "نسخ احتياطي"), ("restore", "استعادة"),
    ("firewall", "جدار حماية"), ("router", "موجه"),
    ("database", "قاعدة بيانات"), ("transaction", "معاملة"),
    ("certificate", "شهادة"), ("packet", "حزمة"),
    ("retransmission", "إعادة الإرسال"), ("cache", "ذاكرة مؤقتة"),
    ("dns", "نظام أسماء النطاقات"), ("network", "شبكة"),
)


def validate_profile(profile: str) -> None:
    if profile not in PROFILES:
        raise ValueError("Unknown retrieval profile")


def expand_query(query: str, profile: str = "original") -> str:
    validate_profile(profile)
    if not isinstance(query, str):
        raise TypeError("Query must be text")
    if len(query) > 2000:
        raise ValueError("Query exceeds size limit")
    if profile == "original":
        return query
    normalized = normalize_for_search(query)
    extra = []
    for en, ar in GLOSSARY:
        a, b = normalize_for_search(en), normalize_for_search(ar)
        if re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", normalized):
            extra.append(ar)
        if re.search(r"(?<!\w)" + re.escape(b) + r"(?!\w)", normalized):
            extra.append(en)
    candidate = query + (" " + " ".join(dict.fromkeys(extra)) if extra else "")
    return candidate if len(candidate) <= 2000 else query
