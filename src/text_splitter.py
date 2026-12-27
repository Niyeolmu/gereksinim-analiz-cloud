import re
from dataclasses import dataclass


@dataclass
class Requirement:
    """Tek bir gereksinimi temsil eden veri modeli (Java'daki record / POJO gibi)."""
    req_id: str
    text: str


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

        # Tek satırda birden fazla cümle varsa nokta/soru/ünlem sonrası böl
        sentences = re.split(r"(?<=[.!?])\s+", cleaned)

        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence.split()) < 3:
                continue

            req_id = f"G-{counter:02d}"  # G-01, G-02 formatında ID üretir
            requirements.append(Requirement(req_id=req_id, text=sentence))
            counter += 1

    return requirements