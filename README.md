# Gereksinim Analiz Stüdyosu

Yazılım gereksinim belgelerindeki (SRS) **belirsiz/ölçülemez ifadeleri** ve **mantıksal/sayısal çelişkileri** IEEE 830 ile ISO/IEC/IEEE 29148 standartlarına dayalı olarak tespit eden hibrit NLP + LLM denetim uygulamasıdır.

## Temel Özellikler

- **Çoklu Belge Desteği:** `.pdf` (metin katmanı), `.docx` (paragraf ve tablolar) ve `.txt` (UTF-8 / Windows-1254) belgelerini okur veya doğrudan metin girişi alır.
- **1. Katman — Kural Tabanlı NLP & TF-IDF Motoru (Çevrimdışı):**
  - Performans, öznel kalite, güvenlik, kapsam ve zayıf yüklem kategorilerinde ölçülemez ifadeleri yakalar.
  - Karakter n-gram TF-IDF kosinüs benzerliğiyle sayısal eşik, olumluluk/olumsuzluk ve zıt kavram çakışmalarını tespit eder.
- **2. Katman — Hibrit LLM Anlamsal Denetim (Ollama Yerel + Gemini API):**
  - 1. katman NLP bulgularını ön tarama girdisi olarak alır, örtük mantıksal çelişkileri yakalar ve her belirsiz madde için ölçülebilir yeniden yazım önerir.
  - Veri gizliliği için yerel **Ollama** (`qwen2.5:7b`) veya isteğe bağlı bulut **Gemini API** üzerinden çalışabilir.
- **Raporlama:** Analiz sonuçlarını tek tıkla **Word (`.docx`)** ve **CSV (`.csv`)** formatında dışa aktarır.

## Kurulum ve Çalıştırma

### 1. Kütüphaneleri Kurun
Proje klasöründe terminal açıp şu komutu çalıştırın:

```bash
pip install -r requirements.txt
```

### 2. Uygulamayı Başlatın
- **Windows (Tek Tık):** Klasördeki `baslat.bat` dosyasına çift tıklayın.
- **Terminalden (Tüm Platformlar):**
  ```bash
  streamlit run app.py
  ```

> **Not:** Hiçbir LLM veya API anahtarı yapılandırılmasa dahi 1. katman (NLP + TF-IDF) belirsizlik ve çelişki motoru tamamen yerel ve çevrimdışı olarak çalışır.

## Yapay Zeka (LLM) Yapılandırması

Sağ üstteki **Yapay Zeka Yapılandırması** menüsünden iki sağlayıcıdan biri seçilebilir:

1. **Ollama (Yerel — Varsayılan):**
   - [ollama.com](https://ollama.com) üzerinden Ollama'yı kurun.
   - Terminalde modeli indirin:
     ```bash
     ollama pull qwen2.5:7b
     ```
   - Ollama çalışırken uygulama yerel sunucuyu (`http://localhost:11434`) otomatik algılar.
2. **Gemini API (Bulut — İsteğe Bağlı):**
   - Sağlayıcıyı **Gemini API (Bulut)** seçip API anahtarınızı girebilirsiniz (anahtar yalnızca aktif tarayıcı oturumunda tutulur).

## Proje Yapısı

```text
gereksinim_analiz/
├── app.py                     # Streamlit arayüzü ve analiz akışı
├── baslat.bat                 # Windows tek tıkla başlatıcı
├── requirements.txt           # Python bağımlılıkları
├── README.md                  # Kurulum ve kullanım kılavuzu
└── src/
    ├── file_reader.py         # PDF / DOCX / TXT metin çıkarıcı
    ├── text_splitter.py       # Gereksinim maddesi ayrıştırıcı
    ├── ambiguity_detector.py  # Kural tabanlı belirsizlik tarayıcı
    ├── conflict_detector.py   # TF-IDF tabanlı çelişki adayı motoru
    ├── llm_analyzer.py        # Hibrit Ollama & Gemini analiz modülü
    └── report_exporter.py     # DOCX ve CSV rapor oluşturucu
```