import re
from dataclasses import dataclass
from src.text_splitter import Requirement


@dataclass
class AmbiguityIssue:
    """Tespit edilen tek bir belirsizlik sorununu tutar."""
    req_id: str
    requirement_text: str
    matched_term: str
    category: str
    reason: str
    suggestion: str


def turkish_lower(text: str) -> str:
    """Türkçe I/İ harflerini bozmadan küçük harfe çevirir."""
    return text.replace("I", "ı").replace("İ", "i").lower()


# Akademik olarak savunulabilir 5 belirsizlik kategorisi (IEEE 830 / ISO 29148 ölçülebilirlik ilkeleri)
AMBIGUITY_RULES = [
    {
        "category": "Ölçülemez Performans / Zaman",
        "patterns": [
            r"\bhızlı\w*",
            r"\bçabuk\w*",
            r"\bmümkün olduğunca\b",
            r"\bkısa süre\w*",
            r"\banında\b",
            r"\bgecikmesiz\b",
            r"\byüksek performans\w*",
            r"\bmakul süre\w*",
        ],
        "reason": "Sayısal bir zaman veya performans eşiği belirtilmediği için test edilemez.",
        "suggestion": "Net bir sayısal sınır ekleyin (ör. 'en fazla 2 saniye içinde', 'saniyede en az 100 istek').",
    },
    {
        "category": "Öznel / Yoruma Açık Kalite",
        "patterns": [
            r"\bkolay\w*",
            r"\bkullanıcı dostu\b",
            r"\bbasit\w*",
            r"\bzorlanma\w*",
            r"\bmodern\b",
            r"\bşık\b",
            r"\bverimli\w*",
            r"\byeterli\b",
            r"\buygun\b",
            r"\bkaliteli\b",
        ],
        "reason": "Kişiden kişiye değişen öznel bir ifadedir; kabul kriteri belirsizdir.",
        "suggestion": "Ölçülebilir kullanılabilirlik veya kalite kriteri tanımlayın (ör. 'yeni kullanıcı ilk işlemi en fazla 3 adımda tamamlamalıdır').",
    },
    {
        "category": "Belirsiz Güvenlik / Güvenilirlik",
        "patterns": [
            r"\bgüvenli\b",
            r"\bgüvenilir\b",
            r"\bkesintisiz\b",
            r"\bhatasız\b",
            r"\bsağlam\b",
        ],
        "reason": "Hangi güvenlik standardının veya erişilebilirlik oranının hedeflendiği belirtilmemiştir.",
        "suggestion": "Somut standart veya oran belirtin (ör. 'AES-256 şifreleme', 'TLS 1.3', '%99.9 erişilebilirlik').",
    },
    {
        "category": "Belirsiz Miktar / Kapsam",
        "patterns": [
            r"\bbazı\b",
            r"\bbirkaç\b",
            r"\bbirçok\b",
            r"\bçoğu\b",
            r"\bgenellikle\b",
            r"\bnadiren\b",
            r"\bgerektiğinde\b",
            r"\bvb\.",
            r"\bvs\.",
        ],
        "reason": "Kapsam veya sıklık net değildir; hangi durumların dahil olduğu açık bırakılmıştır.",
        "suggestion": "Belirsiz kapsam ifadelerini kaldırıp tüm koşulları veya kesin sayıları açıkça listeleyin.",
    },
    {
        "category": "Zayıf / Bağlayıcı Olmayan İfade",
        "patterns": [
            r"\btercihen\b",
            r"\bideal olarak\b",
            r"\bolabilir\b",
            r"\byapılabilir\b",
            r"\bmümkünse\b",
        ],
        "reason": "Gereksinimin zorunlu mu yoksa isteğe bağlı mı olduğu net değildir.",
        "suggestion": "Zorunlu ise '-melidir / -malıdır' kullanın; isteğe bağlı ise 'öncelik: düşük (opsiyonel)' şeklinde etiketleyin.",
    },
]


def detect_ambiguities(requirements: list[Requirement]) -> list[AmbiguityIssue]:
    """Gereksinim listesini tarar ve tüm belirsizlik bulgularını döndürür."""
    issues = []

    for req in requirements:
        lower_text = turkish_lower(req.text)
        seen_matches = set()  # Aynı cümlede aynı kelimeyi iki kez raporlamamak için

        for rule in AMBIGUITY_RULES:
            for pattern in rule["patterns"]:
                for match in re.finditer(pattern, lower_text):
                    matched_term = match.group(0)
                    key = (req.req_id, matched_term)
                    if key in seen_matches:
                        continue
                    seen_matches.add(key)

                    issues.append(
                        AmbiguityIssue(
                            req_id=req.req_id,
                            requirement_text=req.text,
                            matched_term=matched_term,
                            category=rule["category"],
                            reason=rule["reason"],
                            suggestion=rule["suggestion"],
                        )
                    )

    return issues


# Test bloğu
if __name__ == "__main__":
    from src.file_reader import extract_text_from_path
    from src.text_splitter import split_into_requirements

    ham_metin = extract_text_from_path("ornek_belgeler/ornek_gereksinimler.txt")
    gereksinimler = split_into_requirements(ham_metin)
    sorunlar = detect_ambiguities(gereksinimler)

    print(f"Toplam Gereksinim: {len(gereksinimler)}")
    print(f"Tespit Edilen Belirsizlik: {len(sorunlar)}\n" + "=" * 50)

    for s in sorunlar:
        print(f"[{s.req_id}] Yakalanan: '{s.matched_term}' ({s.category})")
        print(f"   Cümle : {s.requirement_text}")
        print(f"   Neden : {s.reason}")
        print(f"   Öneri : {s.suggestion}\n")