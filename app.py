import html
import inspect
import os
import threading
import time
import streamlit as st
import streamlit.components.v1 as components

from src.file_reader import extract_text
from src.text_splitter import split_into_requirements
from src.ambiguity_detector import detect_ambiguities
from src.conflict_detector import detect_conflicts
from src.report_exporter import build_docx_report, build_csv_report
from src.llm_analyzer import analyze_with_gemini

st.set_page_config(
    page_title="Gereksinim Analiz Stüdyosu",
    layout="wide",
    initial_sidebar_state="collapsed",
)

GEMINI_MODEL_LISTESI = [
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]
GEMINI_ZAMAN_ASIMI_SN = 45

ORNEK_METIN = """1. Sistem kullanıcı girişini hızlı bir şekilde gerçekleştirmelidir.
2. Uygulama kullanıcı verilerini güvenli biçimde saklamalıdır.
3. Arayüz yeni kullanıcılar için kolay ve kullanıcı dostu olmalıdır.
4. Arama sonuçları en fazla 2 saniye içinde listelenmelidir.
5. Arama sorguları en geç 5 saniye içerisinde yanıtlanmalıdır.
6. Kullanıcılar şifre girmeden sisteme erişememelidir.
7. Misafir kullanıcılar şifre girmeden sisteme erişebilmelidir.
8. Uygulama yalnızca mobil cihazlarda çalışacaktır.
9. Masaüstü klavye kısayolları tüm ekranlarda zorunlu olarak desteklenmelidir."""

# Apple Titanium Grey + Liquid Glass (Buzlu Cam) Teması
st.markdown(
    """
    <style>
    @import url('[https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap](https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap)');

    /* Sidebar kontrolünü gizle */
    [data-testid="collapsedControl"] { display: none; }

    /* Global tipografi (Material ikon fontunu bozmadan) */
    html, body, .stApp, .stMarkdown, p, li, label, input, textarea, button, table, th, td {
        font-family: -apple-system, BlinkMacSystemFont, 'Plus Jakarta Sans', 'Segoe UI', system-ui, sans-serif !important;
    }

    /* Stüdyo Grisi / Titanium Grey ana zemin */
    .stApp {
        font-weight: 500;
        color: #F3F4F6;
        -webkit-font-smoothing: antialiased;
        background: linear-gradient(145deg, #2B2E33 0%, #22252A 48%, #1C1E22 100%) !important;
        isolation: isolate;
        overflow-x: hidden;
    }

    /* Cam yüzeylerin arkasında derinlik oluşturan nötr gümüş ışık katmanı */
    .stApp::before {
        content: "";
        position: fixed;
        inset: -18%;
        z-index: 0;
        pointer-events: none;
        background:
            radial-gradient(circle at 18% 20%, rgba(255, 255, 255, 0.11) 0%, transparent 40%),
            radial-gradient(circle at 82% 24%, rgba(212, 217, 226, 0.09) 0%, transparent 38%),
            radial-gradient(circle at 52% 84%, rgba(255, 255, 255, 0.07) 0%, transparent 44%);
        filter: blur(52px);
        animation: silverDrift 20s ease-in-out infinite alternate;
    }

    /* İçeriği arka plan ışık katmanının üstünde tut */
    [data-testid="stAppViewContainer"] {
        position: relative;
        z-index: 1;
        background: transparent !important;
    }
    [data-testid="stHeader"], [data-testid="stMain"] {
        background: transparent !important;
    }

    /* Animasyon tanımları */
    @keyframes silverDrift {
        0%   { transform: translate3d(0%, 0%, 0) scale(1); }
        50%  { transform: translate3d(2%, -1.5%, 0) scale(1.04); }
        100% { transform: translate3d(-2%, 2%, 0) scale(1.02); }
    }
    @keyframes glassEnter {
        from {
            opacity: 0;
            transform: translateY(10px) scale(0.992);
        }
        to {
            opacity: 1;
            transform: translateY(0) scale(1);
        }
    }
    @keyframes popoverFade {
        from { opacity: 0; }
        to   { opacity: 1; }
    }
    /* Belge Yükle -> Doğrudan Metin Girişi büyüme animasyonu */
    @keyframes expandToTextBox {
        0% {
            height: 104px;
            opacity: 0.72;
        }
        100% {
            height: 210px;
            opacity: 1;
        }
    }
    /* Doğrudan Metin Girişi -> Belge Yükle küçülme animasyonu */
    @keyframes shrinkToDropzone {
        0% {
            height: 210px;
            opacity: 0.72;
        }
        100% {
            height: 104px;
            opacity: 1;
        }
    }
    @keyframes pulseGreen {
        0%, 100% { box-shadow: 0 0 0 0 rgba(52, 211, 153, 0.5); }
        50%      { box-shadow: 0 0 0 5px rgba(52, 211, 153, 0); }
    }

    /* Sayfa yerleşimi — dengeli üst boşluk */
    .block-container {
        padding-top: 2.35rem;
        padding-bottom: 3rem;
        max-width: 1220px;
        animation: glassEnter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    /* Genel metin ve başlık kontrastı */
    .stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4,
    .stMarkdown p, .stMarkdown li, label {
        color: #F3F4F6 !important;
    }
    .stMarkdown code {
        background: rgba(255, 255, 255, 0.10) !important;
        color: #F3F4F6 !important;
        border: 1px solid rgba(255, 255, 255, 0.20) !important;
        border-radius: 10px !important;
        padding: 0.16rem 0.58rem !important;
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace !important;
    }
    [data-testid="stCaptionContainer"] p {
        color: #B4BAC4 !important;
    }
    [data-testid="stMarkdownContainer"] hr,
    hr {
        border-color: rgba(255, 255, 255, 0.12) !important;
        margin-top: 0.9rem !important;
        margin-bottom: 1.05rem !important;
    }

    /* Üst başlık bloğu */
    .topbar-title {
        font-size: 1.85rem;
        font-weight: 800;
        color: #FFFFFF;
        letter-spacing: -0.03em;
        margin: 0;
        line-height: 1.2;
    }
    .topbar-sub {
        font-size: 0.93rem;
        font-weight: 500;
        color: #B8BEC8;
        margin-top: 0.36rem;
    }

    /* Liquid Glass durum kapsülleri */
    .status-row {
        display: flex;
        gap: 0.6rem;
        flex-wrap: wrap;
        margin-top: 0.85rem;
    }
    .status-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.48rem;
        padding: 0.35rem 0.92rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        color: #F3F4F6;
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.13) 0%, rgba(255, 255, 255, 0.05) 100%);
        backdrop-filter: blur(20px) saturate(140%);
        -webkit-backdrop-filter: blur(20px) saturate(140%);
        border: 1px solid rgba(255, 255, 255, 0.22);
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.28),
            inset 0 -1px 0 rgba(255, 255, 255, 0.08),
            0 6px 18px rgba(0, 0, 0, 0.22);
        transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.24s ease, background 0.24s ease;
    }
    .status-pill:hover {
        transform: translateY(-1.5px);
        border-color: rgba(255, 255, 255, 0.36);
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.18) 0%, rgba(255, 255, 255, 0.08) 100%);
    }
    .dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        display: inline-block;
    }
    .dot-green {
        background: #34D399;
        animation: pulseGreen 2.5s ease-in-out infinite;
    }
    .dot-amber { background: #FBBF24; }
    .dot-gray  { background: #9CA3AF; }

    /* Yapay Zeka Yapılandırması butonunda sadece tek dönen ok kalsın */
    [data-testid="stPopover"] button [data-testid="stIconMaterial"],
    [data-testid="stPopover"] button svg,
    [data-testid="stPopover"] button [data-testid="stMarkdownContainer"] ~ * {
        display: none !important;
    }
    [data-testid="stPopover"] button [data-testid="stMarkdownContainer"] [data-testid="stIconMaterial"],
    [data-testid="stPopover"] button [data-testid="stMarkdownContainer"] svg {
        display: inline-block !important;
    }
    [data-testid="stPopover"] button::after {
        content: "";
        display: inline-block;
        width: 7px;
        height: 7px;
        margin-left: 9px;
        border-right: 1.8px solid rgba(249, 250, 251, 0.92);
        border-bottom: 1.8px solid rgba(249, 250, 251, 0.92);
        transform: translateY(-2px) rotate(45deg);
        transition: transform 0.34s cubic-bezier(0.22, 1, 0.36, 1);
        flex-shrink: 0;
    }
    body:has([data-testid="stPopoverBody"]) [data-testid="stPopover"] button::after {
        transform: translateY(2px) rotate(225deg);
    }

    /* Ana çalışma panelleri (Apple Liquid Glass) */
    [data-testid="stVerticalBlockBorderWrapper"] {
        background: linear-gradient(145deg, rgba(255, 255, 255, 0.11) 0%, rgba(255, 255, 255, 0.04) 100%) !important;
        backdrop-filter: blur(28px) saturate(150%) !important;
        -webkit-backdrop-filter: blur(28px) saturate(150%) !important;
        border: 1px solid rgba(255, 255, 255, 0.19) !important;
        border-radius: 22px !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.28),
            inset 0 -1px 0 rgba(255, 255, 255, 0.07),
            0 18px 42px rgba(0, 0, 0, 0.28) !important;
        transition: border-color 0.28s ease, box-shadow 0.28s ease;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:hover {
        border-color: rgba(255, 255, 255, 0.28) !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.34),
            inset 0 -1px 0 rgba(255, 255, 255, 0.10),
            0 22px 48px rgba(0, 0, 0, 0.34) !important;
    }

    /* Çalışma satırı tam sağ kart yüksekliğinde kalsın; spinner sağ kartın alt kenarıyla hizalansın */
    [data-testid="stElementContainer"]:has(.workspace-left-marker),
    [data-testid="stElementContainer"]:has(.workspace-right-marker) {
        display: none !important;
    }
    [data-testid="stHorizontalBlock"]:has(.workspace-left-marker) {
        align-items: stretch !important;
    }
    [data-testid="stColumn"]:has(.workspace-left-marker),
    [data-testid="stColumn"]:has(.workspace-left-marker) > div:has(.workspace-left-marker),
    [data-testid="stColumn"]:has(.workspace-left-marker) [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-left-marker) {
        display: flex !important;
        flex-direction: column !important;
        flex: 1 1 auto !important;
        height: 100% !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-left-marker) > div:has([data-testid="stSpinner"]),
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-left-marker) > div:has(.stSpinner),
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-left-marker) > [data-testid="stElementContainer"]:last-child {
        margin-top: auto !important;
        margin-bottom: 0 !important;
    }
    [data-testid="stColumn"]:has(.workspace-right-marker) [data-testid="stVerticalBlockBorderWrapper"] {
        padding-bottom: 1.25rem !important;
        margin-bottom: 0 !important;
    }
    [data-testid="stColumn"]:has(.workspace-left-marker) [data-testid="stSpinner"],
    [data-testid="stColumn"]:has(.workspace-left-marker) .stSpinner {
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.10) 0%, rgba(255, 255, 255, 0.04) 100%) !important;
        backdrop-filter: blur(18px) saturate(145%) !important;
        -webkit-backdrop-filter: blur(18px) saturate(145%) !important;
        border: 1px solid rgba(255, 255, 255, 0.20) !important;
        border-radius: 14px !important;
        padding: 0.72rem 1rem !important;
        margin: 0 !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.20),
            inset 0 -1px 0 rgba(255, 255, 255, 0.06),
            0 8px 22px rgba(0, 0, 0, 0.20) !important;
        animation: glassEnter 0.3s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    /* İlk ekranda sonuçların görünmemesi için yalnızca sonuç varken araya giren ayırıcı boşluk */
    .results-spacer {
        height: 6.5rem;
    }
    .results-title {
        font-size: 1.48rem;
        font-weight: 700;
        color: #FFFFFF;
        letter-spacing: -0.02em;
        margin: 0;
        line-height: 1.3;
    }
    [data-testid="stElementContainer"]:has(iframe[height="0"]) {
        height: 0 !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        overflow: hidden !important;
    }

    /* --- SEKMELER: MAVİ SEÇİLİ ÇİZGİ VE GRİ TABAN ÇİZGİSİNİ KÖKTEN TEMİZLE --- */
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]),
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) div:not([role="tab"]),
    html body .stApp [data-testid="stTabs"] [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]),
    html body .stApp [data-testid="stTabs"] [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) div:not([role="tab"]) {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        border-bottom: none !important;
        box-shadow: none !important;
        --primary-color: transparent !important;
    }
    html body .stApp [data-baseweb="tab-highlight"],
    html body .stApp [data-baseweb="tab-border"],
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]):empty,
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) :empty,
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) [aria-hidden="true"],
    html body .stApp [data-testid="stTabs"] [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]):empty,
    html body .stApp [data-testid="stTabs"] [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) :empty,
    html body .stApp [data-testid="stTabs"] [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) [aria-hidden="true"] {
        display: none !important;
        visibility: hidden !important;
        opacity: 0 !important;
        height: 0 !important;
        max-height: 0 !important;
        width: 0 !important;
        padding: 0 !important;
        margin: 0 !important;
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        pointer-events: none !important;
    }
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"])::before,
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"])::after,
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) *::before,
    html body .stApp .stTabs [data-baseweb="tabs"] > :not([role="tabpanel"]):not([data-baseweb="tab-panel"]) *::after {
        display: none !important;
        content: none !important;
        height: 0 !important;
        background: transparent !important;
        border: none !important;
    }

    /* Sekme kapsayıcılarında üstten kesilmeyi önle */
    .stTabs,
    .stTabs [data-baseweb="tabs"] {
        overflow: visible !important;
    }
    html body .stApp .stTabs [role="tablist"],
    html body .stApp .stTabs [data-baseweb="tab-list"] {
        gap: 0.65rem !important;
        border: none !important;
        border-bottom: none !important;
        box-shadow: none !important;
        padding: 6px 4px 12px 4px !important;
        margin: -4px -4px 0 -4px !important;
        overflow: visible !important;
        background: transparent !important;
        flex-wrap: wrap !important;
    }

    /* Sekme butonları (Liquid Glass kapsül) */
    html body .stApp .stTabs [role="tab"] {
        height: auto !important;
        min-height: 0 !important;
        padding: 0.48rem 1.2rem !important;
        margin: 0 !important;
        border-radius: 999px !important;
        border: 1px solid rgba(255, 255, 255, 0.24) !important;
        border-bottom: 1px solid rgba(255, 255, 255, 0.24) !important;
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.12) 0%, rgba(255, 255, 255, 0.05) 100%) !important;
        backdrop-filter: blur(20px) saturate(145%) !important;
        -webkit-backdrop-filter: blur(20px) saturate(145%) !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.24),
            inset 0 -1px 0 rgba(255, 255, 255, 0.08),
            0 6px 16px rgba(0, 0, 0, 0.20) !important;
        color: #D1D5DB !important;
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        outline: none !important;
        overflow: hidden !important;
        transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), background-color 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease, color 0.22s ease !important;
    }
    html body .stApp .stTabs [role="tab"] * {
        border: none !important;
        border-bottom: none !important;
        box-shadow: none !important;
        background: transparent !important;
        background-color: transparent !important;
        text-decoration: none !important;
    }
    html body .stApp .stTabs [role="tab"] p {
        color: inherit !important;
        font-size: inherit !important;
        font-weight: inherit !important;
        margin: 0 !important;
    }
    html body .stApp .stTabs [role="tab"]:hover {
        color: #FFFFFF !important;
        transform: translateY(-2px) !important;
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.20) 0%, rgba(255, 255, 255, 0.09) 100%) !important;
        border: 1px solid rgba(255, 255, 255, 0.42) !important;
    }
    html body .stApp .stTabs [role="tab"][aria-selected="true"] {
        color: #FFFFFF !important;
        font-weight: 700 !important;
        border-radius: 999px !important;
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.26) 0%, rgba(255, 255, 255, 0.12) 100%) !important;
        border: 1px solid rgba(255, 255, 255, 0.52) !important;
        border-bottom: 1px solid rgba(255, 255, 255, 0.52) !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.42),
            inset 0 -1px 0 rgba(255, 255, 255, 0.14),
            0 8px 22px rgba(0, 0, 0, 0.26) !important;
    }
    html body .stApp .stTabs [role="tab"]:focus,
    html body .stApp .stTabs [role="tab"]:focus-visible {
        outline: none !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.42),
            inset 0 -1px 0 rgba(255, 255, 255, 0.14),
            0 8px 22px rgba(0, 0, 0, 0.26) !important;
    }
    .stTabs [role="tabpanel"] {
        padding-top: 0.25rem !important;
    }

    /* Dosya yükleme alanı (Kesikli cam kutu + geri dönüş daralma animasyonu) */
    [data-testid="stFileUploaderDropzone"] {
        box-sizing: border-box !important;
        height: 104px;
        display: flex !important;
        align-items: center !important;
        background: rgba(255, 255, 255, 0.05) !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border: 1.5px dashed rgba(255, 255, 255, 0.28) !important;
        border-radius: 16px !important;
        padding: 1.4rem 1.25rem !important;
        overflow: hidden !important;
        animation: shrinkToDropzone 0.36s cubic-bezier(0.22, 1, 0.36, 1);
        transition: border-color 0.25s ease, background-color 0.25s ease, transform 0.25s cubic-bezier(0.22, 1, 0.36, 1);
    }
    [data-testid="stFileUploaderDropzone"]:hover {
        border-color: rgba(255, 255, 255, 0.55) !important;
        background: rgba(255, 255, 255, 0.09) !important;
        transform: translateY(-1px);
    }

    /* Dosya yükleme butonunu ve bilgi metnini Türkçeleştir */
    [data-testid="stFileUploaderDropzone"] button {
        font-size: 0 !important;
        border-radius: 999px !important;
    }
    [data-testid="stFileUploaderDropzone"] button > * {
        display: none !important;
    }
    [data-testid="stFileUploaderDropzone"] button::after {
        content: "Belge Seç";
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        color: #F9FAFB !important;
    }
    [data-testid="stFileUploaderDropzoneInstructions"] > * {
        display: none !important;
    }
    [data-testid="stFileUploaderDropzoneInstructions"]::after {
        content: "Belgeyi sürükleyin • Maks. 200 MB (PDF, DOCX, TXT)";
        font-size: 0.84rem;
        font-weight: 500;
        color: #C7CCD4;
    }

    /* Doğrudan metin giriş kutusu — Dropzone ile birebir aynı kesikli cam + büyüme animasyonu */
    [data-testid="stTextArea"] > div:has(textarea) {
        box-sizing: border-box !important;
        background: rgba(255, 255, 255, 0.05) !important;
        background-color: rgba(255, 255, 255, 0.05) !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border: 1.5px dashed rgba(255, 255, 255, 0.28) !important;
        border-radius: 16px !important;
        box-shadow: none !important;
        overflow: hidden !important;
        padding: 0 !important;
        animation: expandToTextBox 0.36s cubic-bezier(0.22, 1, 0.36, 1);
        transition: border-color 0.25s ease, background-color 0.25s ease !important;
    }
    [data-testid="stTextArea"] > div:has(textarea):hover,
    [data-testid="stTextArea"] > div:has(textarea):focus-within {
        border-color: rgba(255, 255, 255, 0.55) !important;
        background: rgba(255, 255, 255, 0.09) !important;
        background-color: rgba(255, 255, 255, 0.09) !important;
    }
    [data-testid="stTextArea"] > div:has(textarea) *,
    [data-testid="stTextArea"] textarea {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        border-width: 0 !important;
        box-shadow: none !important;
        outline: none !important;
    }
    [data-testid="stTextArea"] textarea {
        color: #F3F4F6 !important;
        padding: 1rem 1.15rem !important;
        line-height: 1.55 !important;
        caret-color: #FFFFFF !important;
    }
    [data-testid="stTextArea"] textarea::placeholder {
        color: #B8BEC8 !important;
    }
    [data-testid="stTextArea"] [data-testid="InputInstructions"] {
        color: #9CA3AF !important;
        padding-right: 0.75rem !important;
    }

    /* Sağ panel önizleme — ekrandan taşmadan aşağı inen ve alt kenarla orantılı liste */
    .panel-title {
        font-size: 0.73rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        color: #B0B6C0;
        margin-bottom: 0.7rem;
    }
    .preview-list {
        display: flex;
        flex-direction: column;
        gap: 0.48rem;
        padding: 3px 4px 12px 2px;
        margin-bottom: 2px;
        max-height: clamp(280px, calc(100vh - 335px), 640px);
        overflow-y: auto;
    }
    .preview-list::-webkit-scrollbar {
        width: 5px;
    }
    .preview-list::-webkit-scrollbar-track {
        background: transparent;
    }
    .preview-list::-webkit-scrollbar-thumb {
        background: rgba(255, 255, 255, 0.22);
        border-radius: 999px;
    }
    .preview-item {
        display: flex;
        gap: 0.64rem;
        align-items: flex-start;
        padding: 0.52rem 0.84rem;
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.10) 0%, rgba(255, 255, 255, 0.03) 100%);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid rgba(255, 255, 255, 0.19);
        border-radius: 12px;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.22),
            inset 0 -1px 0 rgba(255, 255, 255, 0.07),
            0 4px 12px rgba(0, 0, 0, 0.15);
        font-size: 0.83rem;
        font-weight: 500;
        color: #F3F4F6;
        line-height: 1.42;
        transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.22s ease, background 0.22s ease;
    }
    .preview-item:hover {
        transform: translateY(-1.5px);
        border-color: rgba(255, 255, 255, 0.36);
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.15) 0%, rgba(255, 255, 255, 0.06) 100%);
    }
    .preview-id {
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace !important;
        font-size: 0.72rem;
        font-weight: 700;
        color: #FFFFFF;
        background: rgba(255, 255, 255, 0.13);
        border: 1px solid rgba(255, 255, 255, 0.26);
        padding: 0.12rem 0.48rem;
        border-radius: 7px;
        flex-shrink: 0;
        margin-top: 1px;
    }
    .scope-row {
        padding: 0.86rem 1.02rem;
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.09) 0%, rgba(255, 255, 255, 0.03) 100%);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-left: 3px solid rgba(255, 255, 255, 0.65);
        border-radius: 14px;
        margin-bottom: 0.7rem;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.18),
            0 6px 16px rgba(0, 0, 0, 0.16);
        transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.25s ease, background 0.25s ease;
    }
    .scope-row:hover {
        transform: translateY(-2px);
        border-color: rgba(255, 255, 255, 0.32);
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.14) 0%, rgba(255, 255, 255, 0.06) 100%);
    }
    .scope-head {
        font-size: 0.86rem;
        font-weight: 700;
        color: #FFFFFF;
        margin-bottom: 0.26rem;
    }
    .scope-desc {
        font-size: 0.81rem;
        font-weight: 500;
        color: #C2C7D0;
        line-height: 1.5;
    }

    /* Liquid Glass özet metrik kartları */
    .metric-card {
        background: linear-gradient(145deg, rgba(255, 255, 255, 0.12) 0%, rgba(255, 255, 255, 0.04) 100%);
        backdrop-filter: blur(24px) saturate(145%);
        -webkit-backdrop-filter: blur(24px) saturate(145%);
        border: 1px solid rgba(255, 255, 255, 0.20);
        border-radius: 18px;
        padding: 1.15rem 1.28rem;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.26),
            inset 0 -1px 0 rgba(255, 255, 255, 0.07),
            0 12px 28px rgba(0, 0, 0, 0.22);
        animation: glassEnter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
        transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.26s ease, box-shadow 0.26s ease;
    }
    .metric-card:hover {
        transform: translateY(-3px);
        border-color: rgba(255, 255, 255, 0.34);
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.34),
            0 18px 36px rgba(0, 0, 0, 0.30);
    }
    .metric-label {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        color: #B4BAC4;
        margin-bottom: 0.35rem;
    }
    .metric-value {
        font-size: 1.72rem;
        font-weight: 800;
        color: #FFFFFF;
        letter-spacing: -0.025em;
        line-height: 1.15;
    }
    .metric-sub {
        font-size: 0.78rem;
        font-weight: 500;
        color: #B4BAC4;
        margin-top: 0.32rem;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    /* Liquid Glass tablolar (NLP Belirsizlikler & Tüm Gereksinimler) */
    .glass-table-wrap {
        background: linear-gradient(145deg, rgba(255, 255, 255, 0.11) 0%, rgba(255, 255, 255, 0.04) 100%);
        backdrop-filter: blur(26px) saturate(150%);
        -webkit-backdrop-filter: blur(26px) saturate(150%);
        border: 1px solid rgba(255, 255, 255, 0.20);
        border-radius: 18px;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.25),
            inset 0 -1px 0 rgba(255, 255, 255, 0.07),
            0 14px 34px rgba(0, 0, 0, 0.22);
        overflow-x: auto;
        animation: glassEnter 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
        margin-top: 0.2rem;
    }
    .glass-table-wrap::-webkit-scrollbar {
        height: 6px;
    }
    .glass-table-wrap::-webkit-scrollbar-track {
        background: transparent;
    }
    .glass-table-wrap::-webkit-scrollbar-thumb {
        background: rgba(255, 255, 255, 0.22);
        border-radius: 999px;
    }
    table.glass-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.86rem;
        color: #F3F4F6;
    }
    table.glass-table thead th {
        text-align: left;
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.075em;
        color: #B8BEC8;
        padding: 0.92rem 1rem;
        background: rgba(255, 255, 255, 0.06);
        border-bottom: 1px solid rgba(255, 255, 255, 0.15);
        white-space: nowrap;
    }
    table.glass-table tbody td {
        padding: 0.84rem 1rem;
        vertical-align: top;
        line-height: 1.52;
        color: #F3F4F6;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }
    table.glass-table tbody tr {
        transition: background 0.18s ease;
    }
    table.glass-table tbody tr:hover {
        background: rgba(255, 255, 255, 0.06);
    }
    table.glass-table tbody tr:last-child td {
        border-bottom: none;
    }
    table.glass-table td.col-nowrap {
        white-space: nowrap;
    }
    table.glass-table td.col-category {
        font-weight: 600;
        color: #E5E7EB;
    }
    table.glass-table td.col-muted {
        color: #D1D5DB;
    }

    /* Liquid Glass bulgu kartları */
    .finding-card {
        background: linear-gradient(145deg, rgba(255, 255, 255, 0.11) 0%, rgba(255, 255, 255, 0.04) 100%);
        backdrop-filter: blur(24px) saturate(145%);
        -webkit-backdrop-filter: blur(24px) saturate(145%);
        border: 1px solid rgba(255, 255, 255, 0.19);
        border-left: 4px solid rgba(255, 255, 255, 0.6);
        border-radius: 16px;
        padding: 1.1rem 1.3rem;
        margin-bottom: 0.9rem;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.22),
            inset 0 -1px 0 rgba(255, 255, 255, 0.06),
            0 10px 26px rgba(0, 0, 0, 0.20);
        animation: glassEnter 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
        transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.24s ease;
    }
    .finding-card:hover {
        transform: translateY(-2px);
        border-color: rgba(255, 255, 255, 0.32);
    }
    .finding-card.ambiguity { border-left-color: #F59E0B; }
    .finding-card.conflict  { border-left-color: #EF4444; }
    .finding-header {
        display: flex;
        align-items: center;
        gap: 0.45rem;
        flex-wrap: wrap;
        margin-bottom: 0.65rem;
    }
    .badge {
        display: inline-block;
        padding: 0.18rem 0.64rem;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 700;
        backdrop-filter: blur(10px);
    }
    .badge-id {
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace !important;
        background: rgba(255, 255, 255, 0.12);
        color: #FFFFFF;
        border: 1px solid rgba(255, 255, 255, 0.26);
    }
    .badge-amb  { background: rgba(245, 158, 11, 0.18); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.38); }
    .badge-conf { background: rgba(239, 68, 68, 0.18);  color: #FCA5A5; border: 1px solid rgba(239, 68, 68, 0.38); }
    .badge-ok   { background: rgba(52, 211, 153, 0.16); color: #6EE7B7; border: 1px solid rgba(52, 211, 153, 0.36); }
    .badge-meta {
        background: rgba(255, 255, 255, 0.09);
        color: #E5E7EB;
        border: 1px solid rgba(255, 255, 255, 0.20);
    }
    .finding-text {
        font-size: 0.91rem;
        font-weight: 500;
        color: #F3F4F6;
        margin: 0.38rem 0;
        line-height: 1.55;
    }
    .finding-suggestion {
        background: rgba(0, 0, 0, 0.20);
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-radius: 12px;
        padding: 0.75rem 0.95rem;
        margin-top: 0.68rem;
        font-size: 0.88rem;
        font-weight: 500;
        color: #F9FAFB;
        line-height: 1.55;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10);
    }
    .summary-box {
        background: linear-gradient(145deg, rgba(255, 255, 255, 0.13) 0%, rgba(255, 255, 255, 0.05) 100%);
        backdrop-filter: blur(24px) saturate(145%);
        -webkit-backdrop-filter: blur(24px) saturate(145%);
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-left: 4px solid #E5E7EB;
        border-radius: 16px;
        padding: 1.05rem 1.3rem;
        margin-bottom: 1.25rem;
        font-size: 0.92rem;
        font-weight: 500;
        color: #F3F4F6;
        line-height: 1.62;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.24),
            0 10px 28px rgba(0, 0, 0, 0.20);
        animation: glassEnter 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    /* Liquid Glass butonlar ve popover tetikleyici */
    .stButton button, .stPopover button, .stDownloadButton button {
        font-weight: 600 !important;
        color: #F9FAFB !important;
        border-radius: 999px !important;
        background-color: rgba(255, 255, 255, 0.09) !important;
        background-image: linear-gradient(135deg, rgba(255, 255, 255, 0.12) 0%, rgba(255, 255, 255, 0.03) 100%) !important;
        backdrop-filter: blur(20px) saturate(145%) !important;
        -webkit-backdrop-filter: blur(20px) saturate(145%) !important;
        border: 1px solid rgba(255, 255, 255, 0.26) !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.28),
            inset 0 -1px 0 rgba(255, 255, 255, 0.10),
            0 6px 18px rgba(0, 0, 0, 0.22) !important;
        transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease, border-color 0.22s ease, background-color 0.22s ease, opacity 0.22s ease !important;
    }
    .stButton button:hover:not(:disabled),
    .stPopover button:hover:not(:disabled),
    .stDownloadButton button:hover:not(:disabled) {
        transform: translateY(-2px) !important;
        background-color: rgba(255, 255, 255, 0.16) !important;
        border-color: rgba(255, 255, 255, 0.44) !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.36),
            inset 0 -1px 0 rgba(255, 255, 255, 0.14),
            0 12px 26px rgba(0, 0, 0, 0.28) !important;
    }
    .stButton button:active:not(:disabled),
    .stPopover button:active:not(:disabled),
    .stDownloadButton button:active:not(:disabled) {
        transform: translateY(0px) scale(0.98) !important;
    }

    /* İndirme butonlarındaki Material ikonu hizası */
    .stDownloadButton button [data-testid="stIconMaterial"] {
        font-size: 1.08rem !important;
        vertical-align: middle !important;
        margin-left: 4px !important;
    }

    /* Birincil buton (Analizi Başlat) — Siyah parlamasız mat gümüş-beyaz geçiş */
    .stButton button[kind="primary"] {
        background: #E8ECF1 !important;
        background-color: #E8ECF1 !important;
        background-image: none !important;
        backdrop-filter: none !important;
        -webkit-backdrop-filter: none !important;
        border: 1px solid rgba(255, 255, 255, 0.95) !important;
        color: #181A1E !important;
        box-shadow:
            inset 0 1px 0 #FFFFFF,
            0 8px 22px rgba(0, 0, 0, 0.26) !important;
    }
    .stButton button[kind="primary"] p {
        color: #181A1E !important;
        font-weight: 700 !important;
    }
    .stButton button[kind="primary"]:hover:not(:disabled),
    .stButton button[kind="primary"]:focus:not(:disabled) {
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        background-image: none !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 12px 28px rgba(0, 0, 0, 0.34) !important;
    }
    .stButton button[kind="primary"]:active:not(:disabled) {
        background: #DCE2E9 !important;
        background-color: #DCE2E9 !important;
        background-image: none !important;
        transform: translateY(0px) scale(0.98) !important;
    }
    /* Deaktif / soluk buton durumu */
    .stButton button:disabled,
    .stButton button:disabled:hover,
    .stButton button[kind="primary"]:disabled,
    .stButton button[kind="primary"]:disabled:hover {
        opacity: 0.34 !important;
        cursor: not-allowed !important;
        transform: none !important;
        box-shadow: none !important;
        filter: grayscale(25%) !important;
    }

    /* Popover açılır penceresi (Buzlu füme cam) */
    [data-testid="stPopoverBody"] {
        background: linear-gradient(145deg, rgba(48, 52, 58, 0.90) 0%, rgba(32, 35, 40, 0.92) 100%) !important;
        backdrop-filter: blur(30px) saturate(160%) !important;
        -webkit-backdrop-filter: blur(30px) saturate(160%) !important;
        border: 1px solid rgba(255, 255, 255, 0.22) !important;
        border-radius: 18px !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.24),
            0 24px 54px rgba(0, 0, 0, 0.42) !important;
        animation: popoverFade 0.2s ease-out;
    }

    /* Popover içi Toggle anahtarı (React Aria + BaseWeb uyumlu, mavi yerine cam/yeşil) */
    [data-testid="stPopoverBody"] label:has(input[type="checkbox"]) > div:not([data-testid="stWidgetLabel"]):not(:has(p)):not(:has([data-testid="stMarkdownContainer"])),
    [data-testid="stPopoverBody"] label:has(input[type="checkbox"]) > span:not(:has(p)) {
        background: rgba(255, 255, 255, 0.16) !important;
        background-color: rgba(255, 255, 255, 0.16) !important;
        border: 1px solid rgba(255, 255, 255, 0.28) !important;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16) !important;
        transition: background-color 0.22s ease, border-color 0.22s ease !important;
    }
    [data-testid="stPopoverBody"] label:has(input[type="checkbox"]:checked) > div:not([data-testid="stWidgetLabel"]):not(:has(p)):not(:has([data-testid="stMarkdownContainer"])),
    [data-testid="stPopoverBody"] label[data-selected="true"] > div:not([data-testid="stWidgetLabel"]):not(:has(p)):not(:has([data-testid="stMarkdownContainer"])),
    [data-testid="stPopoverBody"] label:has(input[type="checkbox"]:checked) > span:not(:has(p)),
    [data-testid="stPopoverBody"] label[data-selected="true"] > span:not(:has(p)) {
        background: rgba(52, 211, 153, 0.52) !important;
        background-color: rgba(52, 211, 153, 0.52) !important;
        border: 1px solid rgba(110, 231, 183, 0.78) !important;
    }

    /* Popover içi metin giriş kutuları (API Anahtarı -> Liquid Glass) */
    [data-testid="stPopoverBody"] .react-aria-TextField {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stTextInputRootElement"] {
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.10) 0%, rgba(255, 255, 255, 0.04) 100%) !important;
        background-color: rgba(255, 255, 255, 0.07) !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border: 1px solid rgba(255, 255, 255, 0.24) !important;
        border-radius: 12px !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.18),
            inset 0 -1px 0 rgba(255, 255, 255, 0.06) !important;
        outline: none !important;
        transition: border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stTextInputRootElement"]:hover,
    [data-testid="stPopoverBody"] [data-testid="stTextInputRootElement"]:focus-within {
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.15) 0%, rgba(255, 255, 255, 0.07) 100%) !important;
        border: 1px solid rgba(255, 255, 255, 0.48) !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.24),
            0 6px 16px rgba(0, 0, 0, 0.22) !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stTextInputRootElement"] *,
    [data-testid="stPopoverBody"] [data-testid="stTextInputField"] {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        outline: none !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stTextInputField"] {
        color: #F3F4F6 !important;
        caret-color: #FFFFFF !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stTextInputField"]::placeholder {
        color: #9CA3AF !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stTextInputRootElement"] button {
        color: #D1D5DB !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stTextInputRootElement"] button:hover {
        color: #FFFFFF !important;
    }

    /* Popover içi Selectbox alanları (Model seçici -> Salt seçim + Liquid Glass) */
    [data-testid="stPopoverBody"] [data-testid="stSelectbox"] > div:not([data-testid="stWidgetLabel"]):has(svg, input, button) {
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.10) 0%, rgba(255, 255, 255, 0.04) 100%) !important;
        background-color: rgba(255, 255, 255, 0.07) !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border: 1px solid rgba(255, 255, 255, 0.24) !important;
        border-radius: 12px !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.18),
            inset 0 -1px 0 rgba(255, 255, 255, 0.06) !important;
        outline: none !important;
        overflow: hidden !important;
        cursor: pointer !important;
        transition: border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stSelectbox"] > div:not([data-testid="stWidgetLabel"]):has(svg, input, button):hover,
    [data-testid="stPopoverBody"] [data-testid="stSelectbox"] > div:not([data-testid="stWidgetLabel"]):has(svg, input, button):focus-within {
        background: linear-gradient(135deg, rgba(255, 255, 255, 0.15) 0%, rgba(255, 255, 255, 0.07) 100%) !important;
        border: 1px solid rgba(255, 255, 255, 0.48) !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.24),
            0 6px 16px rgba(0, 0, 0, 0.22) !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stSelectbox"] > div:not([data-testid="stWidgetLabel"]):has(svg, input, button) * {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        outline: none !important;
        color: #F3F4F6 !important;
        cursor: pointer !important;
        caret-color: transparent !important;
        user-select: none !important;
    }
    [data-testid="stPopoverBody"] [data-testid="stSelectbox"] svg {
        color: #D1D5DB !important;
        fill: currentColor !important;
    }

    /* Model seçici açılır listesi — dış sarmalayıcıdaki çift kutuyu sıfırla */
    .react-aria-Popover:not([data-testid="stPopoverBody"]):not(:has([data-testid="stPopoverBody"])):has([role="listbox"]),
    .react-aria-Popover:not([data-testid="stPopoverBody"]):not(:has([data-testid="stPopoverBody"])):has([role="listbox"]) div:has([role="listbox"]),
    [data-baseweb="popover"]:not(:has([data-testid="stPopoverBody"])):has([role="listbox"]),
    [data-baseweb="popover"]:not(:has([data-testid="stPopoverBody"])):has([role="listbox"]) div:has([role="listbox"]),
    [data-baseweb="menu"]:has([role="listbox"]),
    [data-testid="stSelectboxVirtualDropdown"]:not([role="listbox"]),
    div:has(> [role="listbox"]):not([data-testid="stPopoverBody"]) {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0 !important;
        backdrop-filter: none !important;
        -webkit-backdrop-filter: none !important;
        overflow: visible !important;
    }

    /* Tek katmanlı Liquid Glass açılır liste — çift vurgusuz ve aralıklı */
    [role="listbox"] {
        background: linear-gradient(145deg, rgba(48, 52, 58, 0.96) 0%, rgba(32, 35, 40, 0.97) 100%) !important;
        backdrop-filter: blur(26px) saturate(150%) !important;
        -webkit-backdrop-filter: blur(26px) saturate(150%) !important;
        border: 1px solid rgba(255, 255, 255, 0.22) !important;
        border-radius: 14px !important;
        box-shadow:
            inset 0 1px 0 rgba(255, 255, 255, 0.20),
            0 16px 40px rgba(0, 0, 0, 0.44) !important;
        padding: 4px !important;
        outline: none !important;
    }
    [role="listbox"] > *:not([role="option"]),
    [role="listbox"] div:not([role="option"]) {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }
    [role="listbox"] [role="option"] {
        box-sizing: border-box !important;
        background: transparent !important;
        background-color: transparent !important;
        background-clip: padding-box !important;
        color: #E5E7EB !important;
        border: 2.5px solid transparent !important;
        border-radius: 11px !important;
        box-shadow: none !important;
        outline: none !important;
        cursor: pointer !important;
        transition: background-color 0.16s ease, color 0.16s ease !important;
    }
    /* Seçenek içindeki alt katmanların ekstra ikinci vurgu çizmesini tamamen engelle */
    [role="listbox"] [role="option"] *,
    [role="listbox"] [role="option"] > div {
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        outline: none !important;
    }
    [role="listbox"] [role="option"][aria-selected="true"] {
        background-color: rgba(255, 255, 255, 0.11) !important;
        color: #FFFFFF !important;
    }
    [role="listbox"] [role="option"]:hover,
    [role="listbox"] [role="option"][data-focused="true"] {
        background-color: rgba(255, 255, 255, 0.19) !important;
        color: #FFFFFF !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


_SELECTBOX_FILTER_DESTEKLI = "filter_mode" in inspect.signature(st.selectbox).parameters


def salt_secim_kutusu(label: str, options: list[str], index: int = 0, disabled: bool = False):
    """Klavyeden yazı yazmayı kapatan salt seçim kutusu."""
    kwargs = {"index": index, "disabled": disabled}
    if _SELECTBOX_FILTER_DESTEKLI:
        kwargs["filter_mode"] = None
    return st.selectbox(label, options, **kwargs)


def esc(text: str) -> str:
    return html.escape(str(text))


def tr_bas_harf_buyut(text: str) -> str:
    s = str(text).strip()
    if not s:
        return s
    tr_map = {"i": "İ", "ı": "I", "ğ": "Ğ", "ü": "Ü", "ş": "Ş", "ö": "Ö", "ç": "Ç"}
    ilk = tr_map.get(s[0], s[0].upper())
    return ilk + s[1:]


def zaman_asimiyla_calistir(func, timeout_sn: int, *args):
    sonuc_kutu = {}
    hata_kutu = {}

    def _calistir():
        try:
            sonuc_kutu["deger"] = func(*args)
        except Exception as exc:
            hata_kutu["hata"] = exc

    is_parcacigi = threading.Thread(target=_calistir, daemon=True)
    is_parcacigi.start()
    is_parcacigi.join(timeout=timeout_sn)

    if is_parcacigi.is_alive():
        raise TimeoutError(f"{timeout_sn} saniye içinde yanıt vermedi.")
    if "hata" in hata_kutu:
        raise hata_kutu["hata"]
    return sonuc_kutu["deger"]


def ornek_yukle():
    st.session_state["manuel_metin"] = ORNEK_METIN


def analizi_tetikle():
    st.session_state["analiz_calisiyor"] = True


# Oturum varsayılanları
if "llm_aktif" not in st.session_state:
    st.session_state["llm_aktif"] = True
if "api_key" not in st.session_state:
    try:
        varsayilan_anahtar = st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", ""))
    except Exception:
        varsayilan_anahtar = os.getenv("GEMINI_API_KEY", "")
    st.session_state["api_key"] = varsayilan_anahtar
if "model_secimi" not in st.session_state:
    st.session_state["model_secimi"] = GEMINI_MODEL_LISTESI[0]
if "manuel_metin" not in st.session_state:
    st.session_state["manuel_metin"] = ""
if "analiz_calisiyor" not in st.session_state:
    st.session_state["analiz_calisiyor"] = False
if "sonuca_kaydir" not in st.session_state:
    st.session_state["sonuca_kaydir"] = False

# --- ÜST BAR (Başlık + Sağ Üstte AI Simgeli Yapay Zeka Yapılandırması) ---
head_left, head_right = st.columns([3.8, 1.7], vertical_alignment="center")

with head_right:
    with st.popover(":material/auto_awesome: Yapay Zeka Yapılandırması", use_container_width=True):
        st.markdown("**Gemini API Yapılandırması**")
        st.caption("API anahtarınız yalnızca mevcut tarayıcı oturumunda tutulur.")
        st.session_state["llm_aktif"] = st.toggle(
            "Yapay Zeka Derin Analizi",
            value=st.session_state["llm_aktif"],
        )
        st.session_state["api_key"] = st.text_input(
            "Gemini API Anahtarı",
            value=st.session_state["api_key"],
            type="password",
            placeholder="AIza...",
            disabled=not st.session_state["llm_aktif"],
        )
        secili_index = (
            GEMINI_MODEL_LISTESI.index(st.session_state["model_secimi"])
            if st.session_state["model_secimi"] in GEMINI_MODEL_LISTESI
            else 0
        )
        st.session_state["model_secimi"] = salt_secim_kutusu(
            "Gemini Modeli",
            GEMINI_MODEL_LISTESI,
            index=secili_index,
            disabled=not st.session_state["llm_aktif"],
        )
        if st.session_state["llm_aktif"] and not st.session_state["api_key"].strip():
            st.caption("Derin analiz için Gemini API anahtarınızı yukarıya yapıştırın.")

llm_aktif = st.session_state["llm_aktif"]
api_key = st.session_state["api_key"]
model_secimi = st.session_state["model_secimi"]

if not llm_aktif:
    llm_badge = '<span class="status-pill"><span class="dot dot-gray"></span>LLM: Kapalı</span>'
elif api_key.strip():
    llm_badge = f'<span class="status-pill"><span class="dot dot-green"></span>Gemini: {esc(model_secimi)}</span>'
else:
    llm_badge = '<span class="status-pill"><span class="dot dot-amber"></span>Gemini: API Anahtarı Bekleniyor</span>'

with head_left:
    st.markdown(
        f"""
        <h1 class="topbar-title">Gereksinim Belirsizlik ve Çelişki Analizi</h1>
        <div class="topbar-sub">
            IEEE 830 / ISO 29148 ölçülebilirlik ilkelerine dayalı hibrit NLP ve LLM denetim aracı
        </div>
        <div class="status-row">
            <span class="status-pill"><span class="dot dot-green"></span>NLP + TF-IDF Motoru Hazır</span>
            {llm_badge}
        </div>
        """,
        unsafe_allow_html=True,
    )

st.divider()

# --- ANA ÇALIŞMA ALANI ---
col_input, col_preview = st.columns([1.45, 1], gap="large")

ham_metin = ""
kaynak_adi = ""

with col_input:
    st.markdown('<span class="workspace-left-marker"></span>', unsafe_allow_html=True)
    with st.container(border=True):
        # Tarayıcı içi 0ms gecikmesiz cam sekme butonları
        in_tab_file, in_tab_text = st.tabs(["Belge Yükle", "Doğrudan Metin Girişi"])

        dosya_metni = ""
        dosya_adi = ""

        with in_tab_file:
            yuklenen_dosya = st.file_uploader(
                "Gereksinim belgesini buraya sürükleyin veya seçin",
                type=["pdf", "docx", "txt"],
                label_visibility="collapsed",
            )
            if yuklenen_dosya is not None:
                try:
                    dosya_metni = extract_text(yuklenen_dosya.getvalue(), yuklenen_dosya.name)
                    dosya_adi = yuklenen_dosya.name
                    boyut_kb = len(yuklenen_dosya.getvalue()) / 1024
                    st.caption(f"Seçili dosya: **{dosya_adi}** ({boyut_kb:.1f} KB)")
                except Exception as hata:
                    st.error(f"Dosya okunamadı: {hata}")
            else:
                st.caption("PDF metin katmanı, Word paragraf/tabloları ve UTF-8/Windows-1254 TXT desteklenir.")

        with in_tab_text:
            st.text_area(
                "Gereksinim maddeleri",
                key="manuel_metin",
                height=210,
                placeholder="Her satıra bir gereksinim maddesi gelecek şekilde yazın veya yapıştırın...\nÖrn: 1. Sistem kullanıcı girişini hızlı gerçekleştirmelidir.",
                label_visibility="collapsed",
            )
            e1, e2 = st.columns([1.3, 2.7], vertical_alignment="center")
            e1.button("Örnek SRS Yükle", on_click=ornek_yukle, use_container_width=True)
            e2.caption("Tek tıkla 9 maddelik belirsiz + çelişkili örnek seti doldurur.")

        if dosya_metni.strip():
            ham_metin = dosya_metni
            kaynak_adi = dosya_adi
        elif st.session_state["manuel_metin"].strip():
            ham_metin = st.session_state["manuel_metin"]
            kaynak_adi = "Doğrudan Metin Girişi"

        onizleme_maddeleri = split_into_requirements(ham_metin) if ham_metin.strip() else []

        # Sadece girdi yokken veya analiz sürerken deaktif olsun; bitince tekrar aktifleşsin
        analiz_calisiyor = st.session_state["analiz_calisiyor"]
        buton_deaktif = (not onizleme_maddeleri) or analiz_calisiyor

        st.write("")
        act_btn, act_info = st.columns([1.3, 2.2], vertical_alignment="center")
        act_btn.button(
            "Analiz Ediliyor..." if analiz_calisiyor else "Analizi Başlat",
            type="primary",
            use_container_width=True,
            disabled=buton_deaktif,
            on_click=analizi_tetikle,
        )
        if analiz_calisiyor:
            act_info.caption("Analiz yürütülüyor, lütfen bekleyin...")
        elif onizleme_maddeleri:
            act_info.caption(f"**{len(onizleme_maddeleri)}** gereksinim maddesi analize hazır ({kaynak_adi}).")
        else:
            act_info.caption("Analiz için belge yükleyin veya gereksinim metni girin.")

    # Analiz sürerken sağdaki önizleme kutusunun alt kenarıyla hizalanan durum alanı
    spinner_slot = st.empty()

with col_preview:
    st.markdown('<span class="workspace-right-marker"></span>', unsafe_allow_html=True)
    with st.container(border=True):
        if onizleme_maddeleri:
            st.markdown(
                f'<div class="panel-title">Canlı Ayrıştırma Önizlemesi ({len(onizleme_maddeleri)} Madde)</div>',
                unsafe_allow_html=True,
            )
            items_html = '<div class="preview-list">'
            for req in onizleme_maddeleri:
                items_html += (
                    f'<div class="preview-item">'
                    f'  <span class="preview-id">{esc(req.req_id)}</span>'
                    f'  <span>{esc(req.text)}</span>'
                    f'</div>'
                )
            items_html += '</div>'
            st.markdown(items_html, unsafe_allow_html=True)
        else:
            st.markdown('<div class="panel-title">Denetim Profili</div>', unsafe_allow_html=True)
            st.markdown(
                """
                <div class="scope-row">
                    <div class="scope-head">1. Belirsizlik Tarayıcı (IEEE 830 / ISO 29148)</div>
                    <div class="scope-desc">Performans, öznel kalite, güvenlik, kapsam ve zayıf yüklem kategorilerinde ölçülemez ifadeleri yakalar.</div>
                </div>
                <div class="scope-row">
                    <div class="scope-head">2. TF-IDF Çelişki Adayı Motoru</div>
                    <div class="scope-desc">Karakter n-gram kosinüs benzerliğiyle sayısal eşik, izin/yasak kutbu ve zıt kavram çakışmalarını bulur.</div>
                </div>
                <div class="scope-row">
                    <div class="scope-head">3. Hibrit LLM Anlamsal Denetim (Gemini API)</div>
                    <div class="scope-desc">Örtük mantıksal çelişkileri tespit eder ve her belirsiz madde için ölçülebilir yeniden yazım önerir.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

# --- ANALİZ YÜRÜTME (Zaman Aşımlı Gemini API + Yedek Model Geçişi) ---
if st.session_state["analiz_calisiyor"]:
    if onizleme_maddeleri:
        try:
            belirsizlikler = detect_ambiguities(onizleme_maddeleri)
            celiskiler = detect_conflicts(onizleme_maddeleri)

            llm_sonuc = None
            llm_hata = None
            yedek_bilgi = None
            kullanilan_model = f"Gemini / {model_secimi}"

            if llm_aktif:
                if not api_key.strip():
                    llm_hata = (
                        "Gemini API anahtarı girilmedi (sağ üstteki Yapay Zeka Yapılandırması menüsünden "
                        "ekleyebilirsiniz). Şu an yalnızca 1. katman NLP sonuçları gösteriliyor."
                    )
                else:
                    denenecek_modeller = [model_secimi] + [
                        m for m in GEMINI_MODEL_LISTESI if m != model_secimi
                    ]
                    hata_kayitlari = []

                    for idx, aday_model in enumerate(denenecek_modeller):
                        spinner_mesaj = (
                            f"Gemini ({aday_model}) inceliyor (en fazla {GEMINI_ZAMAN_ASIMI_SN} sn)..."
                            if idx == 0
                            else f"Önceki model yanıt vermedi, yedek modele geçildi ({aday_model})..."
                        )
                        with spinner_slot:
                            with st.spinner(spinner_mesaj):
                                try:
                                    llm_sonuc = zaman_asimiyla_calistir(
                                        analyze_with_gemini,
                                        GEMINI_ZAMAN_ASIMI_SN,
                                        onizleme_maddeleri,
                                        api_key,
                                        aday_model,
                                        belirsizlikler,
                                        celiskiler,
                                    )
                                    kullanilan_model = f"Gemini / {aday_model}"
                                    if idx > 0:
                                        yedek_bilgi = (
                                            f"Seçili model (**{model_secimi}**) {GEMINI_ZAMAN_ASIMI_SN} sn içinde yanıt vermediği "
                                            f"veya yoğunluk nedeniyle hata döndürdüğü için analiz otomatik olarak "
                                            f"yedek model (**{aday_model}**) ile tamamlandı."
                                        )
                                    break
                                except Exception as e:
                                    hata_str = str(e)
                                    hata_kayitlari.append(f"{aday_model}: {hata_str}")
                                    hata_ust = hata_str.upper()
                                    if any(k in hata_ust for k in ("API_KEY_INVALID", "PERMISSION_DENIED", "401", "403")):
                                        llm_hata = f"Gemini API anahtarı hatası ({aday_model}): {hata_str}"
                                        break

                    if llm_sonuc is None and llm_hata is None and hata_kayitlari:
                        llm_hata = "Tüm Gemini modelleri şu an yanıt vermedi — " + " | ".join(hata_kayitlari)

            st.session_state["analiz_sonucu"] = {
                "kaynak_adi": kaynak_adi,
                "gereksinimler": onizleme_maddeleri,
                "belirsizlikler": belirsizlikler,
                "celiskiler": celiskiler,
                "llm_sonuc": llm_sonuc,
                "llm_hata": llm_hata,
                "yedek_bilgi": yedek_bilgi,
                "model_adi": kullanilan_model,
                "docx_bytes": build_docx_report(kaynak_adi, onizleme_maddeleri, belirsizlikler, celiskiler),
                "csv_bytes": build_csv_report(belirsizlikler, celiskiler),
            }
            st.session_state["sonuca_kaydir"] = True
        finally:
            spinner_slot.empty()
            st.session_state["analiz_calisiyor"] = False
        st.rerun()
    else:
        st.session_state["analiz_calisiyor"] = False

# --- SONUÇ ALANI ---
if "analiz_sonucu" in st.session_state:
    st.markdown('<div class="results-spacer"></div>', unsafe_allow_html=True)
    st.divider()

    sonuc = st.session_state["analiz_sonucu"]
    gereksinimler = sonuc["gereksinimler"]
    belirsizlikler = sonuc["belirsizlikler"]
    celiskiler = sonuc["celiskiler"]
    llm_sonuc = sonuc["llm_sonuc"]
    llm_hata = sonuc["llm_hata"]
    yedek_bilgi = sonuc.get("yedek_bilgi")

    sorunlu_idler = {b.req_id for b in belirsizlikler}
    for c in celiskiler:
        sorunlu_idler.add(c.req_a_id)
        sorunlu_idler.add(c.req_b_id)
    if llm_sonuc:
        for b in llm_sonuc.ambiguities:
            sorunlu_idler.add(b.req_id)
        for c in llm_sonuc.conflicts:
            sorunlu_idler.add(c.req_a_id)
            sorunlu_idler.add(c.req_b_id)

    temiz_sayi = max(0, len(gereksinimler) - len(sorunlu_idler))
    temiz_oran = round((temiz_sayi / len(gereksinimler)) * 100) if gereksinimler else 0

    res_head, res_dl1, res_dl2 = st.columns([3.2, 1.1, 1.1], vertical_alignment="center")
    res_head.markdown(
        f'<div class="results-title" data-scroll-target="analiz-sonuclari" style="scroll-margin-top: 28px;">Analiz Sonuçları — <code>{esc(sonuc["kaynak_adi"])}</code></div>',
        unsafe_allow_html=True,
    )
    res_dl1.download_button(
        label="Word Raporu :material/download:",
        data=sonuc["docx_bytes"],
        file_name="gereksinim_analiz_raporu.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        use_container_width=True,
    )
    res_dl2.download_button(
        label="CSV Tablo :material/download:",
        data=sonuc["csv_bytes"],
        file_name="gereksinim_analiz_sonuclari.csv",
        mime="text/csv",
        use_container_width=True,
    )

    if yedek_bilgi:
        st.info(yedek_bilgi)
    if llm_hata:
        st.warning(llm_hata)

    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(
        f'<div class="metric-card">'
        f'<div class="metric-label">Toplam Gereksinim</div>'
        f'<div class="metric-value">{len(gereksinimler)}</div>'
        f'<div class="metric-sub">Ayrıştırılan madde sayısı</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    c2.markdown(
        f'<div class="metric-card">'
        f'<div class="metric-label">Belirsizlik Bulgusu</div>'
        f'<div class="metric-value">{len(belirsizlikler)} / {len(llm_sonuc.ambiguities) if llm_sonuc else "—"}</div>'
        f'<div class="metric-sub">NLP Kural / Yapay Zeka LLM</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    c3.markdown(
        f'<div class="metric-card">'
        f'<div class="metric-label">Çelişki Adayı</div>'
        f'<div class="metric-value">{len(celiskiler)} / {len(llm_sonuc.conflicts) if llm_sonuc else "—"}</div>'
        f'<div class="metric-sub">TF-IDF / Yapay Zeka LLM</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    c4.markdown(
        f'<div class="metric-card">'
        f'<div class="metric-label">Temiz Gereksinim Oranı</div>'
        f'<div class="metric-value">%{temiz_oran}</div>'
        f'<div class="metric-sub">{temiz_sayi} / {len(gereksinimler)} madde sorunsuz</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.write("")

    tab_llm, tab_nlp_belirsizlik, tab_nlp_celiski, tab_tum = st.tabs([
        "Yapay Zeka Değerlendirmesi",
        f"NLP Belirsizlikler ({len(belirsizlikler)})",
        f"NLP Çelişki Adayları ({len(celiskiler)})",
        f"Tüm Gereksinimler ({len(gereksinimler)})",
    ])

    with tab_llm:
        if llm_sonuc is None:
            st.info(
                "Yapay zeka analizi çalıştırılmadı. Sağ üstteki Yapay Zeka Yapılandırması menüsünden "
                "Gemini API anahtarınızı girip tekrar analiz edebilirsiniz."
            )
        else:
            st.markdown(
                f'<div class="summary-box">'
                f'<strong>Genel Değerlendirme ({esc(sonuc["model_adi"])}):</strong><br>{esc(llm_sonuc.general_summary)}'
                f'</div>',
                unsafe_allow_html=True,
            )

            st.markdown(f"#### Belirsiz İfadeler ve Yeniden Yazım Önerileri ({len(llm_sonuc.ambiguities)})")
            if not llm_sonuc.ambiguities:
                st.caption("Belirsiz ifade tespit edilmedi.")
            else:
                for b in llm_sonuc.ambiguities:
                    st.markdown(
                        f'<div class="finding-card ambiguity">'
                        f'  <div class="finding-header">'
                        f'    <span class="badge badge-id">{esc(b.req_id)}</span>'
                        f'    <span class="badge badge-amb">{esc(b.category)}</span>'
                        f'    <span class="badge badge-meta">İfade: "{esc(b.ambiguous_phrase)}"</span>'
                        f'  </div>'
                        f'  <div class="finding-text"><strong>Gerekçe:</strong> {esc(b.reason)}</div>'
                        f'  <div class="finding-suggestion"><strong>Önerilen Gereksinim:</strong> {esc(b.rewritten_requirement)}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

            st.markdown(f"#### Mantıksal ve Anlamsal Çelişkiler ({len(llm_sonuc.conflicts)})")
            if not llm_sonuc.conflicts:
                st.caption("Mantıksal çelişki tespit edilmedi.")
            else:
                for c in llm_sonuc.conflicts:
                    st.markdown(
                        f'<div class="finding-card conflict">'
                        f'  <div class="finding-header">'
                        f'    <span class="badge badge-id">{esc(c.req_a_id)} ↔ {esc(c.req_b_id)}</span>'
                        f'    <span class="badge badge-conf">{esc(c.conflict_type)}</span>'
                        f'  </div>'
                        f'  <div class="finding-text"><strong>Çelişki Nedeni:</strong> {esc(c.reason)}</div>'
                        f'  <div class="finding-suggestion"><strong>Çözüm Önerisi:</strong> {esc(c.resolution_suggestion)}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

    with tab_nlp_belirsizlik:
        if not belirsizlikler:
            st.caption("Kural tabanlı motorda belirsiz ifade tespit edilmedi.")
        else:
            rows_html = ""
            for b in belirsizlikler:
                rows_html += (
                    f"<tr>"
                    f'  <td class="col-nowrap"><span class="badge badge-id">{esc(b.req_id)}</span></td>'
                    f'  <td class="col-nowrap"><span class="badge badge-amb">{esc(tr_bas_harf_buyut(b.matched_term))}</span></td>'
                    f'  <td class="col-category">{esc(b.category)}</td>'
                    f"  <td>{esc(b.requirement_text)}</td>"
                    f'  <td class="col-muted">{esc(b.reason)}</td>'
                    f'  <td class="col-muted">{esc(b.suggestion)}</td>'
                    f"</tr>"
                )
            st.markdown(
                f'<div class="glass-table-wrap">'
                f'  <table class="glass-table">'
                f"    <thead>"
                f"      <tr>"
                f"        <th>ID</th>"
                f"        <th>Yakalanan İfade</th>"
                f"        <th>Kategori</th>"
                f"        <th>Gereksinim</th>"
                f"        <th>Gerekçe</th>"
                f"        <th>Düzeltme Önerisi</th>"
                f"      </tr>"
                f"    </thead>"
                f"    <tbody>{rows_html}</tbody>"
                f"  </table>"
                f"</div>",
                unsafe_allow_html=True,
            )

    with tab_nlp_celiski:
        if not celiskiler:
            st.caption("TF-IDF ve kural tabanlı motorda çelişki adayı tespit edilmedi.")
        else:
            for c in celiskiler:
                st.markdown(
                    f'<div class="finding-card conflict">'
                    f'  <div class="finding-header">'
                    f'    <span class="badge badge-id">{esc(c.req_a_id)} ↔ {esc(c.req_b_id)}</span>'
                    f'    <span class="badge badge-conf">{esc(c.conflict_type)}</span>'
                    f'    <span class="badge badge-meta">Benzerlik: {c.similarity}</span>'
                    f'  </div>'
                    f'  <div class="finding-text"><strong>{esc(c.req_a_id)}:</strong> {esc(c.req_a_text)}</div>'
                    f'  <div class="finding-text"><strong>{esc(c.req_b_id)}:</strong> {esc(c.req_b_text)}</div>'
                    f'  <div class="finding-text"><strong>Gerekçe:</strong> {esc(c.reason)}</div>'
                    f'  <div class="finding-suggestion"><strong>Düzeltme Önerisi:</strong> {esc(c.suggestion)}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    with tab_tum:
        rows_tum_html = ""
        for g in gereksinimler:
            if g.req_id in sorunlu_idler:
                durum_badge = '<span class="badge badge-amb">İncelenmeli</span>'
            else:
                durum_badge = '<span class="badge badge-ok">Temiz</span>'
            rows_tum_html += (
                f"<tr>"
                f'  <td class="col-nowrap"><span class="badge badge-id">{esc(g.req_id)}</span></td>'
                f'  <td class="col-nowrap">{durum_badge}</td>'
                f"  <td>{esc(g.text)}</td>"
                f"</tr>"
            )
        st.markdown(
            f'<div class="glass-table-wrap">'
            f'  <table class="glass-table">'
            f"    <thead>"
            f"      <tr>"
            f"        <th>ID</th>"
            f"        <th>Durum</th>"
            f"        <th>Gereksinim Metni</th>"
            f"      </tr>"
            f"    </thead>"
            f"    <tbody>{rows_tum_html}</tbody>"
            f"  </table>"
            f"</div>",
            unsafe_allow_html=True,
        )

    # Analiz yeni bittiyse Analiz Sonuçları başlığına akıcı kaydır
    if st.session_state.pop("sonuca_kaydir", False):
        nonce = time.time_ns()
        components.html(
            f"""
            <!-- scroll-nonce-{nonce} -->
            <script>
            (function() {{
                const win = window.parent;
                const doc = win.document;

                function hedefBul() {{
                    return doc.querySelector('[data-scroll-target="analiz-sonuclari"]')
                        || doc.querySelector('.results-title');
                }}

                function gercekKaydiriciBul(el) {{
                    const adaylar = [];
                    let cur = el.parentElement;
                    while (cur && cur !== doc.body && cur !== doc.documentElement) {{
                        adaylar.push(cur);
                        cur = cur.parentElement;
                    }}
                    ['section[data-testid="stMain"]', '[data-testid="stAppViewContainer"]', '.stApp'].forEach(function(sel) {{
                        const n = doc.querySelector(sel);
                        if (n && adaylar.indexOf(n) === -1) adaylar.push(n);
                    }});

                    for (let i = 0; i < adaylar.length; i++) {{
                        const node = adaylar[i];
                        const st = win.getComputedStyle(node);
                        const oy = st.overflowY;
                        if ((oy === "auto" || oy === "scroll" || oy === "overlay") && node.scrollHeight > node.clientHeight + 20) {{
                            const eski = node.style.scrollBehavior;
                            node.style.scrollBehavior = "auto";
                            const onceki = node.scrollTop;
                            node.scrollTop = onceki > 0 ? onceki - 1 : 1;
                            const hareketEtti = node.scrollTop !== onceki;
                            node.scrollTop = onceki;
                            node.style.scrollBehavior = eski;
                            if (hareketEtti) return node;
                        }}
                    }}
                    return null;
                }}

                function animasyonlaKaydir(scroller, hedefY, sureMs) {{
                    const baslangicY = scroller ? scroller.scrollTop : win.scrollY;
                    const fark = hedefY - baslangicY;
                    if (Math.abs(fark) < 2) return;

                    let baslangicZamani = null;
                    if (scroller) scroller.style.scrollBehavior = "auto";

                    function adim(simdi) {{
                        if (!baslangicZamani) baslangicZamani = simdi;
                        const ilerleme = Math.min((simdi - baslangicZamani) / sureMs, 1);
                        const oran = 1 - Math.pow(1 - ilerleme, 3);
                        const yeniY = baslangicY + fark * oran;

                        if (scroller) {{
                            scroller.scrollTop = yeniY;
                        }} else {{
                            win.scrollTo(0, yeniY);
                        }}

                        if (ilerleme < 1) {{
                            win.requestAnimationFrame(adim);
                        }}
                    }}

                    win.requestAnimationFrame(adim);
                }}

                let deneme = 0;
                function kaydir() {{
                    const el = hedefBul();
                    if (!el) {{
                        if (deneme++ < 15) setTimeout(kaydir, 100);
                        return;
                    }}

                    const scroller = gercekKaydiriciBul(el);
                    const elRect = el.getBoundingClientRect();
                    if (scroller) {{
                        const scRect = scroller.getBoundingClientRect();
                        const hedefY = Math.max(0, scroller.scrollTop + (elRect.top - scRect.top) - 28);
                        animasyonlaKaydir(scroller, hedefY, 700);
                    }} else {{
                        const hedefY = Math.max(0, win.scrollY + elRect.top - 28);
                        animasyonlaKaydir(null, hedefY, 700);
                    }}
                }}

                setTimeout(kaydir, 180);
            }})();
            </script>
            """,
            height=0,
        )