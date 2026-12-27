import io
from datetime import datetime
import pandas as pd
from docx import Document

from src.text_splitter import Requirement
from src.ambiguity_detector import AmbiguityIssue
from src.conflict_detector import ConflictCandidate


def build_docx_report(
    source_name: str,
    requirements: list[Requirement],
    ambiguities: list[AmbiguityIssue],
    conflicts: list[ConflictCandidate],
) -> bytes:
    """Analiz sonuçlarından indirilebilir Word (.docx) raporu üretir."""
    doc = Document()

    # Başlık ve üst bilgiler
    doc.add_heading("Yazılım Gereksinimleri Analiz Raporu", level=0)
    doc.add_paragraph(f"Analiz Edilen Kaynak: {source_name}")
    doc.add_paragraph(f"Rapor Tarihi: {datetime.now().strftime('%d.%m.%Y %H:%M')}")

    # Sorunlu ID'leri hesapla
    issue_ids = {b.req_id for b in ambiguities}
    for c in conflicts:
        issue_ids.add(c.req_a_id)
        issue_ids.add(c.req_b_id)

    clean_count = len(requirements) - len(issue_ids)
    clean_ratio = round((clean_count / len(requirements)) * 100) if requirements else 0

    # 1. Özet Tablosu
    doc.add_heading("1. Yönetici Özeti", level=1)
    summary_table = doc.add_table(rows=5, cols=2)
    summary_table.style = "Table Grid"
    summary_rows = [
        ("Metrik", "Değer"),
        ("Toplam Gereksinim Sayısı", str(len(requirements))),
        ("Tespit Edilen Belirsiz İfade", str(len(ambiguities))),
        ("Tespit Edilen Çelişki Adayı", str(len(conflicts))),
        ("Temiz Gereksinim Oranı", f"%{clean_ratio} ({clean_count}/{len(requirements)})"),
    ]
    for idx, (label, val) in enumerate(summary_rows):
        summary_table.rows[idx].cells[0].text = label
        summary_table.rows[idx].cells[1].text = val

    # 2. Belirsizlik Bulguları
    doc.add_heading("2. Belirsizlik Bulguları", level=1)
    if not ambiguities:
        doc.add_paragraph("Belgede belirsiz ifade tespit edilmemiştir.")
    else:
        for b in ambiguities:
            p = doc.add_paragraph()
            p.add_run(f"[{b.req_id}] Yakalanan İfade: '{b.matched_term}' ({b.category})").bold = True
            doc.add_paragraph(f"Gereksinim: {b.requirement_text}", style="List Bullet")
            doc.add_paragraph(f"Sorun Nedeni: {b.reason}", style="List Bullet")
            doc.add_paragraph(f"Düzeltme Önerisi: {b.suggestion}", style="List Bullet")

    # 3. Çelişki Adayları
    doc.add_heading("3. Çelişki Adayları", level=1)
    if not conflicts:
        doc.add_paragraph("Belgede olası çelişki adayı tespit edilmemiştir.")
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

    # 4. Tüm Gereksinimler Listesi
    doc.add_heading("4. İncelenen Tüm Gereksinimler", level=1)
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

    # Dosyayı diske yazmadan bellekte byte'a çevir (Streamlit indirme butonu için)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def build_csv_report(
    ambiguities: list[AmbiguityIssue],
    conflicts: list[ConflictCandidate],
) -> bytes:
    """Tüm belirsizlik ve çelişki bulgularını Excel uyumlu CSV olarak üretir."""
    rows = []

    for b in ambiguities:
        rows.append({
            "Sorun Türü": "Belirsizlik",
            "Gereksinim ID": b.req_id,
            "Kategori / Tip": b.category,
            "Detay / Yakalanan": b.matched_term,
            "Gereksinim Metni": b.requirement_text,
            "Neden": b.reason,
            "Düzeltme Önerisi": b.suggestion,
        })

    for c in conflicts:
        rows.append({
            "Sorun Türü": "Çelişki Adayı",
            "Gereksinim ID": f"{c.req_a_id} <-> {c.req_b_id}",
            "Kategori / Tip": c.conflict_type,
            "Detay / Yakalanan": f"Benzerlik: {c.similarity}",
            "Gereksinim Metni": f"{c.req_a_id}: {c.req_a_text} | {c.req_b_id}: {c.req_b_text}",
            "Neden": c.reason,
            "Düzeltme Önerisi": c.suggestion,
        })

    df = pd.DataFrame(rows)
    # utf-8-sig: Windows Excel'in Türkçe karakterleri (ğ, ş, ı, İ) bozmadan açması için
    return df.to_csv(index=False).encode("utf-8-sig")