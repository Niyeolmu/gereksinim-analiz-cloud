import re
from dataclasses import dataclass


@dataclass
class Requirement:
    """Tek bir gereksinimi temsil eden veri modeli (Java'daki record / POJO gibi)."""
    req_id: str
    text: str


_DOT_PLACEHOLDER = "\uE000"

_KISALTMALAR = (
    "vb", "vs", "vd", "ör", "örn", "bkz", "mad", "md", "no", "syf", "sf",
    "dr", "prof", "doç", "yrd", "av", "müh", "ltd", "şti", "inc", "corp",
    "sn", "dk", "sa", "yy", "yakl", "maks", "min", "ort",
)
_KISALTMA_RE = re.compile(
    r"\b(?:" + "|".join(_KISALTMALAR) + r")\.(?=\s)",
    flags=re.IGNORECASE | re.UNICODE,
)
_NOKTALI_KISALTMA_RE = re.compile(
    r"\b(?:[A-Za-zÇĞİÖŞÜçğıöşü]\.){2,}(?=\s)",
    flags=re.UNICODE,
)
_SIRA_SAYI_RE = re.compile(
    r"\b(\d+)\.(?=\s+[a-zçğıöşü])",
    flags=re.UNICODE,
)


def _protect_abbreviations(text: str) -> str:
    """Cümle bölme öncesinde Türkçe kısaltma ve sıra sayılarındaki noktaları korur."""
    text = _NOKTALI_KISALTMA_RE.sub(lambda m: m.group(0).replace(".", _DOT_PLACEHOLDER), text)
    text = _KISALTMA_RE.sub(lambda m: m.group(0).replace(".", _DOT_PLACEHOLDER), text)
    text = _SIRA_SAYI_RE.sub(lambda m: f"{m.group(1)}{_DOT_PLACEHOLDER}", text)
    return text


def split_into_requirements(raw_text: str) -> list[Requirement]:
    """Ham belge metnini temizler ve numaralı gereksinim listesine böler."""
    requirements = []
    counter = 1

    # Önce satır satır böl
    lines = raw_text.splitlines()

    for line in lines:
        cleaned = line.strip()
        if not cleaned:
            continue

        # Satır başındaki madde işaretlerini veya numaraları temizle (örn: "1. ", "- ", "G-1: ")
        cleaned = re.sub(r"^\s*(?:[A-Za-zÇĞİÖŞÜçğıöşü]+-\d+\s*[:\.\-]?|\d+[\.\)]\s*|[-•*]\s*)", "", cleaned).strip()

        # Çok kısa satırları (başlık, sayfa numarası vb.) atla
        if len(cleaned.split()) < 3:
            continue

        # Kısaltmaları koru; tek satırda birden fazla cümle varsa yalnızca gerçek cümle sonundan böl
        protected = _protect_abbreviations(cleaned)
        sentences = re.split(r"(?:(?<=[!?])\s+|(?<=\.)\s+(?=[A-ZÇĞİÖŞÜ0-9\"'«(]))", protected)

        for sentence in sentences:
            sentence = sentence.replace(_DOT_PLACEHOLDER, ".").strip()
            if len(sentence.split()) < 3:
                continue

            req_id = f"G-{counter:02d}"  # G-01, G-02 formatında ID üretir
            requirements.append(Requirement(req_id=req_id, text=sentence))
            counter += 1

    return requirements