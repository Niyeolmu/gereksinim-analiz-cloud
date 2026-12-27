import io
from pathlib import Path
import pymupdf  # PyMuPDF
from docx import Document


def read_txt(file_bytes: bytes) -> str:
    """TXT dosyasını Türkçe karakter desteğiyle okur."""
    for encoding in ("utf-8", "cp1254", "latin-1"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("TXT dosyasının karakter kodlaması okunamadı.")


def read_pdf(file_bytes: bytes) -> str:
    """PDF dosyasındaki tüm sayfaların metnini çıkarır."""
    text_parts = []
    with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            page_text = page.get_text("text")
            if page_text.strip():
                text_parts.append(page_text)
    return "\n".join(text_parts)


def read_docx(file_bytes: bytes) -> str:
    """DOCX dosyasındaki paragrafları ve tabloları okur."""
    doc = Document(io.BytesIO(file_bytes))
    text_parts = []

    for para in doc.paragraphs:
        if para.text.strip():
            text_parts.append(para.text.strip())

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                text_parts.append(" | ".join(row_cells))

    return "\n".join(text_parts)


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Dosya uzantısına göre doğru okuyucuyu seçen ana fonksiyon."""
    extension = Path(filename).suffix.lower()

    if extension == ".txt":
        return read_txt(file_bytes)
    elif extension == ".pdf":
        return read_pdf(file_bytes)
    elif extension == ".docx":
        return read_docx(file_bytes)
    else:
        raise ValueError(f"Desteklenmeyen dosya formatı: {extension} (Sadece PDF, DOCX, TXT)")


def extract_text_from_path(file_path: str) -> str:
    """Yerel testler için bilgisayardaki bir dosyayı yolundan okur."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Dosya bulunamadı: {file_path}")
    return extract_text(path.read_bytes(), path.name)


if __name__ == "__main__":
    test_dosyasi = "ornek_belgeler/ornek_gereksinimler.txt"
    print(f"Okunan dosya: {test_dosyasi}\n" + "-" * 40)
    icerik = extract_text_from_path(test_dosyasi)
    print(icerik)