# Gereksinim Belirsizlik ve Çelişki Analizi (Bulut Sürümü)

IEEE 830 ve ISO/IEC/IEEE 29148 standartlarına dayalı, **Streamlit Community Cloud** üzerinde doğrudan tarayıcıdan çalışmak üzere yapılandırılmış hibrit NLP ve Google Gemini LLM gereksinim denetim aracı.

## Bulut Mimarisi ve Çalışma Mantığı

Bu depo, yerel kurulum veya GPU gereksinimi olmadan web üzerinden erişilebilecek şekilde tasarlanmıştır:

* **1. Katman — Anında NLP + TF-IDF Denetimi:** Herhangi bir API anahtarı girilmeden dahi sunucu üzerinde çalışır; ölçülemez ifadeleri ve sayısal eşik ya da izin/yasak çelişki adaylarını listeler.
* **2. Katman — Google Gemini API Anlamsal Denetimi:** Sağ üstteki **Yapay Zeka Yapılandırması** menüsünden girilen Gemini API anahtarı (veya Streamlit Cloud *Secrets* tanımı) ile ortak kelime içermeyen **örtük mantıksal çelişkileri** tespit eder ve her belirsiz madde için ölçülebilir yeniden yazım önerisi üretir.
* **Otomatik Model Yedekleme:** Seçili Gemini modelinin yoğunluk nedeniyle zaman aşımına uğraması durumunda analiz otomatik olarak yedek Gemini modeline devredilir.

## Web Arayüzü Üzerinden Kullanım

1. Uygulamayı tarayıcıda açın.
2. Yapay zeka destekli derin analiz için sağ üstteki **Yapay Zeka Yapılandırması** butonuna tıklayın ve [Google AI Studio](https://aistudio.google.com) üzerinden aldığınız **Gemini API Anahtarını** girin *(anahtar sunucuya kaydedilmez, yalnızca mevcut tarayıcı oturumunda tutulur)*.
3. **Belge Yükle** sekmesinden `.pdf`, `.docx` veya `.txt` formatında bir gereksinim belgesi yükleyin ya da **Doğrudan Metin Girişi** sekmesine maddeleri yapıştırın.
4. **Analizi Başlat** butonuna tıklayın; inceleme tamamlandığında sonuçları **Word (`.docx`)** veya **CSV (`.csv`)** formatında indirin.

## Streamlit Community Cloud Yayın ve Secrets Ayarı

Depoyu kendi Streamlit Community Cloud hesabınızda yayınlamak için:

1. **Main file path** olarak `app.py` dosyasını seçin.
2. Paket kurulumları `requirements.txt` üzerinden otomatik tamamlanır.
3. Kullanıcıların her oturumda anahtar girmesine gerek kalmadan Gemini analizini varsayılan olarak aktif tutmak isterseniz uygulama panelindeki **Settings → Secrets** bölümüne aşağıdaki tanımı ekleyin:

```toml
GEMINI_API_KEY = "AIza..."
```

## Bulut Deposu Dizin Yapısı

```text
gereksinim_analiz_cloud/
├── app.py                      # Bulut uyumlu Streamlit arayüzü ve Gemini yönlendiricisi
├── requirements.txt            # Bulut ortamı Python bağımlılıkları
├── README.md                   # Bulut kullanım ve dağıtım dokümantasyonu
├── src/
│   ├── file_reader.py          # PDF, DOCX ve TXT metin çıkarma modülü
│   ├── text_splitter.py        # Türkçe kısaltma korumalı gereksinim ayrıştırıcı
│   ├── ambiguity_detector.py   # IEEE 830 / ISO 29148 kural tabanlı belirsizlik tarayıcı
│   ├── conflict_detector.py    # TF-IDF ve kural tabanlı çelişki adayı motoru
│   ├── llm_analyzer.py         # Google Gemini API anlamsal analiz motoru
│   └── report_exporter.py      # DOCX ve CSV rapor oluşturucu
└── ornek_belgeler/
    ├── 01_temiz_srs.txt
    ├── 02_eticaret_karmasik_srs.txt
    ├── 03_farkli_format_ortuk_celiski.txt
    ├── test_srs.docx
    └── test_srs.pdf
```

## Depoyu Yerelde Çalıştırmak İsterseniz

```bash
pip install -r requirements.txt
streamlit run app.py
```