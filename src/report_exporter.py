import io
from datetime import datetime
import pandas as pd
from docx import Document

from src.text_splitter import Requirement
from src.ambiguity_detector import AmbiguityIssue
from src.conflict_detector import ConflictCandidate
from src.llm_analyzer import LLMAnalysisResult


def build_docx_report(
    source_name: str,
    requirements: list[Requirement],
    ambiguities: list[AmbiguityIssue],
    conflicts: list[ConflictCandidate],
    llm_result: LLMAnalysisResult | None = None,
    model_name: str | None = None,
) -> bytes:
    """1. katman NLP ve 2. katman LLM sonuçlarından indirilebilir Word (.docx) raporu üretir."""
    doc = Document()
    req_map = {r.req_id: r.text for r in requirements}

    doc.add_heading("Yazılım Gereksinimleri Analiz Raporu", level=0)
    doc.add_paragraph(f"Analiz Edilen Kaynak: {source_name}")
    doc.add_paragraph(f"Rapor Tarihi: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    if llm_result is not None and model_name:
        doc.add_paragraph(f"Yapay Zeka Modeli: {model_name}")

    issue_ids = {b.req_id for b in ambiguities}
    for c in conflicts:
        issue_ids.add(c.req_a_id)
        issue_ids.add(c.req_b_id)
    if llm_result is not None:
        for b in llm_result.ambiguities:
            issue_ids.add(b.req_id)
        for c in llm_result.conflicts:
            issue_ids.add(c.req_a_id)
            issue_ids.add(c.req_b_id)

    clean_count = sum(1 for r in requirements if r.req_id not in issue_ids)
    clean_ratio = round((clean_count / len(requirements)) * 100) if requirements else 0

    doc.add_heading("1. Yönetici Özeti", level=1)
    summary_rows = [
        ("Metrik", "Değer"),
        ("Toplam Gereksinim Sayısı", str(len(requirements))),
        ("NLP Belirsizlik Bulgusu (1. Katman)", str(len(ambiguities))),
        ("NLP Çelişki Adayı (1. Katman)", str(len(conflicts))),
        (
            "LLM Belirsizlik Bulgusu (2. Katman)",
            str(len(llm_result.ambiguities)) if llm_result is not None else "Çalıştırılmadı",
        ),
        (
            "LLM Mantıksal / Anlamsal Çelişki (2. Katman)",
            str(len(llm_result.conflicts)) if llm_result is not None else "Çalıştırılmadı",
        ),
        ("Temiz Gereksinim Oranı", f"%{clean_ratio} ({clean_count}/{len(requirements)})"),
    ]
    summary_table = doc.add_table(rows=len(summary_rows), cols=2)
    summary_table.style = "Table Grid"
    for idx, (label, val) in enumerate(summary_rows):
        summary_table.rows[idx].cells[0].text = label
        summary_table.rows[idx].cells[1].text = val

    doc.add_heading("2. Yapay Zeka (LLM) Değerlendirmesi", level=1)
    if llm_result is None:
        doc.add_paragraph("Bu analizde yapay zeka katmanı çalıştırılmamıştır.")
    else:
        if llm_result.general_summary:
            p_sum = doc.add_paragraph()
            p_sum.add_run("Genel Değerlendirme: ").bold = True
            p_sum.add_run(llm_result.general_summary)

        doc.add_heading("2.1. Belirsiz İfadeler ve Yeniden Yazım Önerileri", level=2)
        if not llm_result.ambiguities:
            doc.add_paragraph("Yapay zeka katmanında belirsiz ifade tespit edilmemiştir.")
        else:
            for b in llm_result.ambiguities:
                p = doc.add_paragraph()
                p.add_run(f"[{b.req_id}] Belirsiz İfade: '{b.ambiguous_phrase}' ({b.category})").bold = True
                if b.req_id in req_map:
                    doc.add_paragraph(f"Orijinal Gereksinim: {req_map[b.req_id]}", style="List Bullet")
                doc.add_paragraph(f"Gerekçe: {b.reason}", style="List Bullet")
                doc.add_paragraph(f"Önerilen Gereksinim: {b.rewritten_requirement}", style="List Bullet")

        doc.add_heading("2.2. Mantıksal ve Anlamsal Çelişkiler", level=2)
        if not llm_result.conflicts:
            doc.add_paragraph("Yapay zeka katmanında mantıksal veya anlamsal çelişki tespit edilmemiştir.")
        else:
            for c in llm_result.conflicts:
                p = doc.add_paragraph()
                p.add_run(f"[{c.req_a_id} <-> {c.req_b_id}] {c.conflict_type}").bold = True
                if c.req_a_id in req_map:
                    doc.add_paragraph(f"{c.req_a_id}: {req_map[c.req_a_id]}", style="List Bullet")
                if c.req_b_id in req_map:
                    doc.add_paragraph(f"{c.req_b_id}: {req_map[c.req_b_id]}", style="List Bullet")
                doc.add_paragraph(f"Çelişki Nedeni: {c.reason}", style="List Bullet")
                doc.add_paragraph(f"Çözüm Önerisi: {c.resolution_suggestion}", style="List Bullet")

    doc.add_heading("3. 1. Katman NLP Belirsizlik Bulguları", level=1)
    if not ambiguities:
        doc.add_paragraph("Kural tabanlı motorda belirsiz ifade tespit edilmemiştir.")
    else:
        for b in ambiguities:
            p = doc.add_paragraph()
            p.add_run(f"[{b.req_id}] Yakalanan İfade: '{b.matched_term}' ({b.category})").bold = True
            doc.add_paragraph(f"Gereksinim: {b.requirement_text}", style="List Bullet")
            doc.add_paragraph(f"Sorun Nedeni: {b.reason}", style="List Bullet")
            doc.add_paragraph(f"Düzeltme Önerisi: {b.suggestion}", style="List Bullet")

    doc.add_heading("4. 1. Katman TF-IDF Çelişki Adayları", level=1)
    if not conflicts:
        doc.add_paragraph("TF-IDF ve kural tabanlı motorda çelişki adayı tespit edilmemiştir.")
    else:
        for c in conflicts:
            p = doc.add_paragraph()
            p.add_run(
                f"[{c.req_a_id} <-> {c.req_b_id}] {c.conflict_type} (Benzerlik: {c.similarity})"
            ).bold = True
            doc.add_paragraph(f"{c.req_a_id}: {c.req_a_text}", style="List Bullet")
            doc.add_paragraph(f"{c.req_b_id}: {c.req_b_text}", style="List Bullet")
            doc.add_paragraph(f"Neden: {c.reason}", style="List Bullet")
            doc.add_paragraph(f"Düzeltme Önerisi: {c.suggestion}", style="List Bullet")

    doc.add_heading("5. İncelenen Tüm Gereksinimler", level=1)
    req_table = doc.add_table(rows=1, cols=3)
    req_table.style = "Table Grid"
    hdr = req_table.rows[0].cells
    hdr[0].text = "ID"
    hdr[1].text = "Durum"
    hdr[2].text = "Gereksinim Metni"

    for r in requirements:
        row_cells = req_table.add_row().cells
        row_cells[0].text = r.req_id
        row_cells[1].text = "İncelenmeli" if r.req_id in issue_ids else "Temiz"
        row_cells[2].text = r.text

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def build_csv_report(
    ambiguities: list[AmbiguityIssue],
    conflicts: list[ConflictCandidate],
    requirements: list[Requirement] | None = None,
    llm_result: LLMAnalysisResult | None = None,
    model_name: str | None = None,
) -> bytes:
    """NLP ve LLM belirsizlik/çelişki bulgularını Excel uyumlu CSV olarak üretir."""
    req_map = {r.req_id: r.text for r in (requirements or [])}
    llm_etiket = f"LLM ({model_name})" if model_name else "LLM (2. Katman)"
    rows = []

    if llm_result is not None:
        for b in llm_result.ambiguities:
            rows.append({
                "Katman": llm_etiket,
                "Sorun Türü": "Belirsizlik",
                "Gereksinim ID": b.req_id,
                "Kategori / Tip": b.category,
                "Detay / Yakalanan": b.ambiguous_phrase,
                "Gereksinim Metni": req_map.get(b.req_id, ""),
                "Neden": b.reason,
                "Düzeltme / Yeniden Yazım Önerisi": b.rewritten_requirement,
            })

        for c in llm_result.conflicts:
            metin_a = req_map.get(c.req_a_id, "")
            metin_b = req_map.get(c.req_b_id, "")
            birlesik_metin = (
                f"{c.req_a_id}: {metin_a} | {c.req_b_id}: {metin_b}"
                if (metin_a or metin_b)
                else ""
            )
            rows.append({
                "Katman": llm_etiket,
                "Sorun Türü": "Mantıksal Çelişki",
                "Gereksinim ID": f"{c.req_a_id} <-> {c.req_b_id}",
                "Kategori / Tip": c.conflict_type,
                "Detay / Yakalanan": "Anlamsal Analiz",
                "Gereksinim Metni": birlesik_metin,
                "Neden": c.reason,
                "Düzeltme / Yeniden Yazım Önerisi": c.resolution_suggestion,
            })

    for b in ambiguities:
        rows.append({
            "Katman": "NLP (1. Katman)",
            "Sorun Türü": "Belirsizlik",
            "Gereksinim ID": b.req_id,
            "Kategori / Tip": b.category,
            "Detay / Yakalanan": b.matched_term,
            "Gereksinim Metni": b.requirement_text,
            "Neden": b.reason,
            "Düzeltme / Yeniden Yazım Önerisi": b.suggestion,
        })

    for c in conflicts:
        rows.append({
            "Katman": "NLP (1. Katman)",
            "Sorun Türü": "Çelişki Adayı",
            "Gereksinim ID": f"{c.req_a_id} <-> {c.req_b_id}",
            "Kategori / Tip": c.conflict_type,
            "Detay / Yakalanan": f"Benzerlik: {c.similarity}",
            "Gereksinim Metni": f"{c.req_a_id}: {c.req_a_text} | {c.req_b_id}: {c.req_b_text}",
            "Neden": c.reason,
            "Düzeltme / Yeniden Yazım Önerisi": c.suggestion,
        })

    columns = [
        "Katman",
        "Sorun Türü",
        "Gereksinim ID",
        "Kategori / Tip",
        "Detay / Yakalanan",
        "Gereksinim Metni",
        "Neden",
        "Düzeltme / Yeniden Yazım Önerisi",
    ]
    df = pd.DataFrame(rows, columns=columns)
    return df.to_csv(index=False).encode("utf-8-sig")