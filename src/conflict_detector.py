import re
from dataclasses import dataclass
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.text_splitter import Requirement
from src.ambiguity_detector import turkish_lower


@dataclass
class ConflictCandidate:
    """Çelişme ihtimali taşıyan iki gereksinimi ve analiz sonucunu tutar."""
    req_a_id: str
    req_a_text: str
    req_b_id: str
    req_b_text: str
    conflict_type: str
    similarity: float
    reason: str
    suggestion: str


# Birim normalize sözlüğü (ör. 'sn' ve 'saniye' aynı birim sayılsın)
UNIT_ALIASES = {
    "sn": "saniye",
    "saniye": "saniye",
    "ms": "milisaniye",
    "milisaniye": "milisaniye",
    "dk": "dakika",
    "dakika": "dakika",
    "saat": "saat",
    "gün": "gün",
    "mb": "mb",
    "gb": "gb",
    "kb": "kb",
    "kullanıcı": "kullanıcı",
    "kişi": "kullanıcı",
    "karakter": "karakter",
    "%": "yüzde",
    "yüzde": "yüzde",
}

# Olumsuz / yasaklayıcı yüklem kalıpları
NEGATIVE_PATTERNS = [
    r"\w+memeli\w*",
    r"\w+mamalı\w*",
    r"\w+emez\b",
    r"\w+amaz\b",
    r"\byasak\w*",
    r"\bizin verilme\w*",
    r"\bdevre dışı\b",
    r"\bdesteklenme\w*",
]

# Olumlu / izin verici yüklem kalıpları
POSITIVE_PATTERNS = [
    r"\w+ebilmeli\w*",
    r"\w+abilmeli\w*",
    r"\w+ebil\w*",
    r"\w+abil\w*",
    r"\bizin verilir\b",
    r"\bserbest\w*",
    r"\bdesteklen\w*",
]

# Zıt kavram çiftleri
ANTONYM_PAIRS = [
    ("zorunlu", "opsiyonel"),
    ("zorunlu", "isteğe bağlı"),
    ("şifreli", "şifresiz"),
    ("çevrimiçi", "çevrimdışı"),
    ("online", "offline"),
    ("ücretsiz", "ücretli"),
    ("açık", "kapalı"),
    ("otomatik", "manuel"),
    ("herkes", "yalnızca"),
    ("herkes", "sadece"),
]


def extract_number_units(text: str) -> list[tuple[float, str]]:
    """Metindeki 'sayı + birim' çiftlerini çıkarır (ör. '2 saniye' -> (2.0, 'saniye'))."""
    lower = turkish_lower(text)
    results = []

    # Örn: "2 saniye", "5.5 gb", "100 kullanıcı"
    pattern = r"(\d+(?:[.,]\d+)?)\s*(sn|saniye|ms|milisaniye|dk|dakika|saat|gün|mb|gb|kb|kullanıcı|kişi|karakter|%)"
    for match in re.finditer(pattern, lower):
        num = float(match.group(1).replace(",", "."))
        unit = UNIT_ALIASES.get(match.group(2), match.group(2))
        results.append((num, unit))

    # Örn: "%99.9" gibi yüzde işareti başta olanlar
    for match in re.finditer(r"%\s*(\d+(?:[.,]\d+)?)", lower):
        num = float(match.group(1).replace(",", "."))
        results.append((num, "yüzde"))

    return results


def get_polarity(text: str) -> str:
    """Cümlenin izin/yasak kutbunu belirler: NEGATIVE, POSITIVE veya NEUTRAL."""
    lower = turkish_lower(text)
    has_neg = any(re.search(p, lower) for p in NEGATIVE_PATTERNS)
    if has_neg:
        return "NEGATIVE"
    has_pos = any(re.search(p, lower) for p in POSITIVE_PATTERNS)
    if has_pos:
        return "POSITIVE"
    return "NEUTRAL"


def detect_conflicts(requirements: list[Requirement]) -> list[ConflictCandidate]:
    """Gereksinimler arası olası çelişki adaylarını tespit eder."""
    if len(requirements) < 2:
        return []

    # 1. Karakter n-gram tabanlı TF-IDF ile benzerlik matrisi hesapla
    texts = [turkish_lower(r.text) for r in requirements]
    vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
    tfidf_matrix = vectorizer.fit_transform(texts)
    sim_matrix = cosine_similarity(tfidf_matrix)

    conflicts = []
    n = len(requirements)

    # 2. Her (i, j) çiftini sadece bir kez karşılaştır (j = i + 1)
    for i in range(n):
        for j in range(i + 1, n):
            sim = float(sim_matrix[i, j])
            req_a = requirements[i]
            req_b = requirements[j]

            # Kural 1: Sayısal / Eşik Çakışması (benzerlik >= 0.18 yeterli)
            if sim >= 0.18:
                nums_a = extract_number_units(req_a.text)
                nums_b = extract_number_units(req_b.text)
                numeric_found = False

                for val_a, unit_a in nums_a:
                    for val_b, unit_b in nums_b:
                        if unit_a == unit_b and val_a != val_b:
                            conflicts.append(
                                ConflictCandidate(
                                    req_a_id=req_a.req_id,
                                    req_a_text=req_a.text,
                                    req_b_id=req_b.req_id,
                                    req_b_text=req_b.text,
                                    conflict_type="Sayısal / Eşik Çakışması",
                                    similarity=round(sim, 2),
                                    reason=(
                                        f"Benzer konudaki iki gereksinim aynı birimde ({unit_a}) "
                                        f"farklı değerler belirtiyor: {val_a:g} {unit_a} vs {val_b:g} {unit_a}."
                                    ),
                                    suggestion=(
                                        f"{req_a.req_id} ve {req_b.req_id} için tek bir standart eşik belirleyin "
                                        f"veya farklı senaryoları (ör. normal/yoğun yük) açıkça ayırın."
                                    ),
                                )
                            )
                            numeric_found = True
                            break
                    if numeric_found:
                        break
                if numeric_found:
                    continue

            # Kural 2: Olumluluk / Olumsuzluk Çakışması (daha yüksek benzerlik >= 0.35)
            if sim >= 0.35:
                pol_a = get_polarity(req_a.text)
                pol_b = get_polarity(req_b.text)
                if {pol_a, pol_b} == {"POSITIVE", "NEGATIVE"}:
                    conflicts.append(
                        ConflictCandidate(
                            req_a_id=req_a.req_id,
                            req_a_text=req_a.text,
                            req_b_id=req_b.req_id,
                            req_b_text=req_b.text,
                            conflict_type="Olumluluk / Olumsuzluk Çakışması",
                            similarity=round(sim, 2),
                            reason="Yüksek benzerliğe sahip iki gereksinimden biri eylemi yasaklarken diğeri izin veriyor.",
                            suggestion=(
                                f"{req_a.req_id} ve {req_b.req_id} arasındaki istisna veya rol farkını netleştirin "
                                f"(ör. 'Misafir kullanıcılar hariç tüm kullanıcılar...')."
                            ),
                        )
                    )
                    continue

            # Kural 3: Zıt Kavram Çakışması (benzerlik >= 0.22)
            if sim >= 0.22:
                lower_a = texts[i]
                lower_b = texts[j]
                for w1, w2 in ANTONYM_PAIRS:
                    if (w1 in lower_a and w2 in lower_b) or (w2 in lower_a and w1 in lower_b):
                        conflicts.append(
                            ConflictCandidate(
                                req_a_id=req_a.req_id,
                                req_a_text=req_a.text,
                                req_b_id=req_b.req_id,
                                req_b_text=req_b.text,
                                conflict_type="Zıt Kavram Çakışması",
                                similarity=round(sim, 2),
                                reason=f"Benzer konudaki iki gereksinimde zıt kısıtlar bulunuyor: '{w1}' ve '{w2}'.",
                                suggestion=(
                                    f"'{w1}' ve '{w2}' ifadelerinin hangi koşullarda geçerli olduğunu "
                                    f"ayırın veya çelişen ifadeyi kaldırın."
                                ),
                            )
                        )
                        break

    return conflicts


# Test bloğu
if __name__ == "__main__":
    from src.file_reader import extract_text_from_path
    from src.text_splitter import split_into_requirements

    ham_metin = extract_text_from_path("ornek_belgeler/ornek_gereksinimler.txt")
    gereksinimler = split_into_requirements(ham_metin)
    celiskiler = detect_conflicts(gereksinimler)

    print(f"Toplam Gereksinim: {len(gereksinimler)}")
    print(f"Tespit Edilen Çelişki Adayı: {len(celiskiler)}\n" + "=" * 50)

    for c in celiskiler:
        print(f"[{c.req_a_id} <-> {c.req_b_id}] {c.conflict_type} (Benzerlik: {c.similarity})")
        print(f"   {c.req_a_id}: {c.req_a_text}")
        print(f"   {c.req_b_id}: {c.req_b_text}")
        print(f"   Neden : {c.reason}")
        print(f"   Öneri : {c.suggestion}\n")