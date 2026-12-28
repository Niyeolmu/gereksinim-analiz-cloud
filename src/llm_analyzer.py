import json
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from src.text_splitter import Requirement


class LLMAmbiguity(BaseModel):
    req_id: str = Field(description="Gereksinim ID'si (ör. G-01)")
    ambiguous_phrase: str = Field(description="Belirsiz veya ölçülemez ifade")
    category: str = Field(description="Belirsizlik kategorisi")
    reason: str = Field(description="Neden belirsiz veya test edilemez olduğu")
    rewritten_requirement: str = Field(
        description="Gereksinimin ölçülebilir, net ve doğrudan belgeye koyulabilecek yeniden yazılmış hali"
    )


class LLMConflict(BaseModel):
    req_a_id: str = Field(description="Birinci gereksinim ID'si")
    req_b_id: str = Field(description="İkinci gereksinim ID'si")
    conflict_type: str = Field(description="Çelişki türü (Sayısal, Mantıksal, Rol/Yetki, Kapsam vb.)")
    reason: str = Field(description="İki gereksinimin neden birbiriyle çeliştiğinin açıklaması")
    resolution_suggestion: str = Field(description="Çelişkiyi gidermek için somut düzeltme önerisi")


class LLMAnalysisResult(BaseModel):
    ambiguities: list[LLMAmbiguity] = Field(default_factory=list)
    conflicts: list[LLMConflict] = Field(default_factory=list)
    general_summary: str = Field(description="Belgenin genel gereksinim kalitesi hakkında 2 cümlelik Türkçe özet")


_TR_UPPER = {"i": "İ", "ı": "I", "ğ": "Ğ", "ü": "Ü", "ş": "Ş", "ö": "Ö", "ç": "Ç"}
_KUCUK_BAGLACLAR = {"ve", "veya", "ile", "için"}


def _tr_baslik_duzelt(text: str) -> str:
    """Kategori ve çelişki türü etiketlerinin baş harflerini Türkçe uyumlu düzeltir."""
    kelimeler = str(text).strip().split()
    sonuc = []
    for idx, k in enumerate(kelimeler):
        if k in {"/", "-", "—"}:
            sonuc.append(k)
        elif k.isupper() and len(k) >= 2:
            sonuc.append(k)
        elif idx > 0 and k.lower() in _KUCUK_BAGLACLAR:
            sonuc.append(k.lower())
        else:
            parcalar = k.split("/")
            duzeltilmis = []
            for p in parcalar:
                if not p:
                    duzeltilmis.append(p)
                elif p.isupper() and len(p) >= 2:
                    duzeltilmis.append(p)
                else:
                    ilk = _TR_UPPER.get(p[0], p[0].upper())
                    duzeltilmis.append(ilk + p[1:])
            sonuc.append("/".join(duzeltilmis))
    return " ".join(sonuc)


def _temizle_metin(text: str) -> str:
    """Ufak Türkçe yazım sürçmelerini düzeltir."""
    return (
        str(text)
        .strip()
        .replace("Olumluk", "Olumluluk")
        .replace("olumluk", "olumluluk")
    )


def _normalize_result(result: LLMAnalysisResult) -> LLMAnalysisResult:
    for item in result.ambiguities:
        item.req_id = item.req_id.strip()
        item.ambiguous_phrase = item.ambiguous_phrase.strip()
        item.category = _tr_baslik_duzelt(_temizle_metin(item.category))
        item.reason = _temizle_metin(item.reason)
        item.rewritten_requirement = _temizle_metin(item.rewritten_requirement)

    for item in result.conflicts:
        item.req_a_id = item.req_a_id.strip()
        item.req_b_id = item.req_b_id.strip()
        item.conflict_type = _tr_baslik_duzelt(_temizle_metin(item.conflict_type))
        item.reason = _temizle_metin(item.reason)
        item.resolution_suggestion = _temizle_metin(item.resolution_suggestion)

    result.general_summary = _temizle_metin(result.general_summary)
    return result


def _parse_json_guvenli(content: str) -> dict:
    """Kod bloğu veya fazladan metin varsa ayıklayarak JSON nesnesini ayrıştırır."""
    metin = content.strip()
    if metin.startswith("```"):
        lines = metin.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        metin = "\n".join(lines).strip()

    try:
        parsed = json.loads(metin, strict=False)
    except json.JSONDecodeError:
        ilk = metin.find("{")
        son = metin.rfind("}")
        if ilk != -1 and son != -1 and son > ilk:
            parsed = json.loads(metin[ilk : son + 1], strict=False)
        else:
            raise

    if not isinstance(parsed, dict):
        raise ValueError("JSON çıktısı nesne (dict) biçiminde değil.")
    return parsed


def _format_nlp_hints(
    nlp_ambiguities: list | None = None,
    nlp_conflicts: list | None = None,
) -> str:
    """1. katman NLP bulgularını madde bazlı özetleyerek LLM'e ön tarama ipucu hazırlar."""
    sections = []

    if nlp_ambiguities:
        gruplu: dict[str, dict[str, list[str]]] = {}
        for item in nlp_ambiguities:
            rid = getattr(item, "req_id", "")
            term = getattr(item, "matched_term", "")
            cat = getattr(item, "category", "")
            if not rid:
                continue
            entry = gruplu.setdefault(rid, {"terms": [], "cats": []})
            if term and term not in entry["terms"]:
                entry["terms"].append(term)
            if cat and cat not in entry["cats"]:
                entry["cats"].append(cat)

        if gruplu:
            lines = [
                f"- {rid}: {', '.join(repr(t) for t in data['terms'])} ({' / '.join(data['cats'])})"
                for rid, data in gruplu.items()
            ]
            sections.append("NLP Belirsizlik Adayları:\n" + "\n".join(lines))

    if nlp_conflicts:
        lines = []
        for c in nlp_conflicts:
            a = getattr(c, "req_a_id", "")
            b = getattr(c, "req_b_id", "")
            ctype = getattr(c, "conflict_type", "")
            if a and b:
                lines.append(f"- {a} <-> {b} ({ctype})")
        if lines:
            sections.append("NLP Çelişki Adayları:\n" + "\n".join(lines))

    if not sections:
        return ""
    return "\n\nNLP ÖN TARAMA (doğrula, eksikleri tamamla, yanlış pozitif ekleme):\n" + "\n\n".join(sections)


def _build_prompt(
    requirements: list[Requirement],
    nlp_ambiguities: list | None = None,
    nlp_conflicts: list | None = None,
) -> str:
    formatted_reqs = "\n".join(f"{r.req_id}: {r.text}" for r in requirements)
    nlp_hints = _format_nlp_hints(nlp_ambiguities, nlp_conflicts)

    return f"""
Sen IEEE 830 ve ISO/IEC/IEEE 29148 standartlarına hakim kıdemli bir Yazılım Gereksinim Analistisin.
Gereksinimleri incele, kısa ve öz akademik Türkçe ile JSON üret:

1. `ambiguities`: Yalnızca ölçülemez/öznel ifade geçen maddeleri al (NLP adaylarını atlama; aynı madde için TEK kayıt üret). Net sayısal/yetki kurallarını buraya EKLEME. `rewritten_requirement` öznel kelime içermeyen, olumlu ve ölçülebilir tek bir cümle olsun (süre, yüzde, adım sayısı, AES-256, TLS 1.3 vb.).
2. `conflicts`: Sayısal eşik, yetki/rol ve kapsam/mantıksal çelişkileri (örtük olanlar dahil) bildir.
3. Tüm gerekçe ve öneriler tek kısa cümle, `general_summary` en fazla 2 cümle olsun.
4. Belgede belirsizlik veya çelişki yoksa `ambiguities` ve/veya `conflicts` listelerini boş (`[]`) döndür; sayısal ve net maddelerden zorla bulgu üretme.

GEREKSİNİMLER:
{formatted_reqs}{nlp_hints}
""".strip()


def analyze_with_gemini(
    requirements: list[Requirement],
    api_key: str,
    model_name: str = "gemini-4-hydrogen",
    nlp_ambiguities: list | None = None,
    nlp_conflicts: list | None = None,
) -> LLMAnalysisResult:
    """Gereksinim listesini Gemini API ile anlamsal olarak analiz eder."""
    if not api_key or not api_key.strip():
        raise ValueError("Gemini API anahtarı boş olamaz.")

    prompt = _build_prompt(requirements, nlp_ambiguities, nlp_conflicts)
    client = genai.Client(api_key=api_key.strip())

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=LLMAnalysisResult,
            temperature=0.1,
        ),
    )

    if not response.text:
        raise RuntimeError("Gemini API boş yanıt döndürdü.")

    return _normalize_result(LLMAnalysisResult.model_validate(_parse_json_guvenli(response.text)))