# ==================== PARÇA 1 / 26 (GÜNCEL v27.0 - PARMAĞA YAPIŞIK AKICI GRAFİK KILAVUZU) ====================
import streamlit as st
import streamlit.components.v1 as components
import borsapy as bp
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from datetime import datetime
import pytz
import time
import io
import re
import gc
import warnings

try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    PLOTLY_AKTIF = True
except Exception:
    PLOTLY_AKTIF = False

warnings.filterwarnings("ignore")

st.set_page_config(
    page_title="Ünalın BIST Robotu Pro v26.0",
    layout="wide"
)
st.title("📈 Ünalın BIST Robotu Pro v26.0")
st.markdown("""
<style>
html, body, [class*="css"], [data-testid="stAppViewContainer"], [data-testid="stMetricValue"] {
    font-family: "Segoe UI", "Segoe UI Emoji", "Segoe UI Symbol", "Apple Color Emoji", "Noto Color Emoji", sans-serif !important;
}
.block-container {
    max-width: 100% !important;
    padding-left: 1.2rem !important;
    padding-right: 1.2rem !important;
}
[data-testid="stAlert"], [data-testid="stAlert"] * {
    max-width: 100% !important;
    white-space: normal !important;
    word-break: break-word !important;
    overflow-wrap: break-word !important;
    overflow: visible !important;
    text-overflow: clip !important;
}
[data-testid="stMetricValue"], [data-testid="stMetricLabel"] p, [data-testid="stMetricDelta"] div {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
}
[data-testid="stMetricValue"] {
    font-size: 1.35rem !important;
}
/* Sağ alttaki Streamlit Cloud taç ve profil simgelerini gizler */
div[data-testid="stStatusWidget"],
div[class*="viewerBadge"],
div[class*="StatusWidget"],
a[href*="streamlit.io/cloud"] {
    display: none !important;
    visibility: hidden !important;
}
/* Telefonda grafik üzerinde parmak gezdirirken sayfa kaymasını engeller */
[data-testid="stPlotlyChart"], .js-plotly-plot, .plot-container, .svg-container {
    touch-action: none !important;
}
</style>
""", unsafe_allow_html=True)

components.html("""
<script>
(function() {
    const doc = window.parent.document;
    if (doc._plotlyTouchBridgeAdded) return;
    doc._plotlyTouchBridgeAdded = true;

    function ilet(e) {
        if (!e.touches || e.touches.length !== 1) return;
        const grafikAlani = e.target.closest('.js-plotly-plot');
        if (!grafikAlani) return;
        const t = e.touches[0];
        const hedef = grafikAlani.querySelector('.nsewdrag') || e.target;
        const fareOlayi = new MouseEvent('mousemove', {
            bubbles: true,
            cancelable: true,
            view: window.parent,
            clientX: t.clientX,
            clientY: t.clientY
        });
        hedef.dispatchEvent(fareOlayi);
        if (e.cancelable) e.preventDefault();
    }

    doc.addEventListener('touchstart', ilet, { passive: false, capture: true });
    doc.addEventListener('touchmove', ilet, { passive: false, capture: true });
})();
</script>
""", height=0)

def pc_simge_duzelt(metin):
    """Eski Windows bilgisayarlarda kutu ([X]) görünen yeni emojileri klasik simgelere çevirir."""
    s = str(metin or "")
    degisimler = {
        "🟢": "●",
        "🟡": "●",
        "🟠": "●",
        "🔴": "●",
        "✅": "✔",
        "🛡️": "🛡",
        "🛑": "■",
        "🚀": "▲",
        "🔥": "▲",
        "📥": "▼",
        "📤": "▲",
        "⏳": "⌛",
        "💡": "*",
        "✨": "*"
    }
    for eski, yeni in degisimler.items():
        s = s.replace(eski, yeni)
    return s

def fiyat_karti_goster(baslik, fiyat, yuzde, onceki=None):
    if yuzde > 0:
        renk = "#00c853"
        arka = "rgba(0, 200, 83, 0.16)"
        isaret = f"▲ +%{yuzde:.2f}"
    elif yuzde < 0:
        renk = "#ff5252"
        arka = "rgba(255, 82, 82, 0.16)"
        isaret = f"▼ %{yuzde:.2f}"
    else:
        renk = "#718096"
        arka = "rgba(113, 128, 150, 0.16)"
        isaret = f"• %{yuzde:.2f}"

    onceki_html = ""
    if onceki is not None:
        onceki_html = (
            "<div style='color:var(--text-color);opacity:0.82;font-size:0.85rem;"
            "margin-top:6px;'>Önceki Kapanış: "
            f"<b>{onceki:.2f} ₺</b></div>"
        )

    st.markdown(f"""
    <div style="padding: 6px 0;">
        <div style="font-size:0.88rem;color:var(--text-color);opacity:0.75;
            margin-bottom:4px;">{baslik}</div>
        <div style="font-size:2.0rem;font-weight:700;
            color:var(--text-color);line-height:1.15;">
            {fiyat:.2f} ₺</div>
        <div style="display:inline-block;
            background-color:{arka};color:{renk};
            padding:3px 10px;border-radius:14px;
            font-size:0.9rem;font-weight:600;
            margin-top:6px;">{isaret}</div>
        {onceki_html}
    </div>
    """, unsafe_allow_html=True)

def sinyal_karti_goster(baslik, sinyal_metin):
    metin = pc_simge_duzelt(sinyal_metin or "-")
    if ("ALINABİLİR" in metin or "DİREKT AL" in metin or "GÜÇLÜ AL" in metin) and "SATILABİLİR" not in metin and "TEMKİNLİ" not in metin:
        renk = "#00c853"
        arka = "rgba(0, 200, 83, 0.15)"
    elif "AŞAĞI KIRILIM" in metin or "STOP" in metin or "UYGUN DEĞİL" in metin or "SATILABİLİR" in metin or "KAR AL" in metin:
        renk = "#ff5252"
        arka = "rgba(255, 82, 82, 0.15)"
    else:
        renk = "#ef6c00"
        arka = "rgba(255, 183, 77, 0.18)"

    st.markdown(f"""
    <div style="padding: 6px 0;">
        <div style="font-size:0.88rem;color:var(--text-color);opacity:0.75;
            margin-bottom:6px;">{baslik}</div>
        <div style="background-color:{arka};border-left:4px solid {renk};
            color:{renk};padding:8px 10px;border-radius:8px;
            font-size:1.0rem;font-weight:700;line-height:1.3;
            white-space:normal;word-break:break-word;">
            {metin}
        </div>
    </div>
    """, unsafe_allow_html=True)

def portfoye_hizli_ekle(kod, fiyat, onerilen_lot, hedef1, stop_loss):
    """Seçilen hisseyi mevcut fiyat, önerilen lot ve stop-loss ile portfoy_kayit.csv dosyasına ekler."""
    kayit_dosyasi = "portfoy_kayit.csv"
    temiz_kod = str(kod).strip().upper().replace(".IS", "")
    lot_sayi = max(1, int(onerilen_lot or 1))
    maliyet_val = round(float(fiyat or 0.0), 2)
    hedef_val = round(float(hedef1 or 0.0), 2)
    stop_val = round(float(stop_loss or 0.0), 2)

    try:
        mevcut_df = pd.read_csv(kayit_dosyasi, dtype=str)
    except Exception:
        mevcut_df = pd.DataFrame(
            columns=["Hisse", "Lot", "Maliyet", "Hedef_Satis", "Ozel_Stop"]
        )

    mevcut_df["Hisse"] = (
        mevcut_df["Hisse"].fillna("").astype(str).str.strip().str.upper().str.replace(".IS", "", regex=False)
    )
    mevcut_df = mevcut_df[~mevcut_df["Hisse"].isin(["", "NONE", "NAN"])].reset_index(drop=True)

    if temiz_kod in mevcut_df["Hisse"].values:
        idx = mevcut_df[mevcut_df["Hisse"] == temiz_kod].index[0]
        eski_lot = int(float(mevcut_df.loc[idx, "Lot"] or 0))
        eski_mal = float(mevcut_df.loc[idx, "Maliyet"] or 0.0)
        yeni_top_lot = eski_lot + lot_sayi
        yeni_ort_mal = (
            ((eski_lot * eski_mal) + (lot_sayi * maliyet_val)) / yeni_top_lot
            if yeni_top_lot > 0 else maliyet_val
        )
        mevcut_df.loc[idx, "Lot"] = str(yeni_top_lot)
        mevcut_df.loc[idx, "Maliyet"] = f"{yeni_ort_mal:.2f}"
        if hedef_val > 0:
            mevcut_df.loc[idx, "Hedef_Satis"] = str(hedef_val)
        if stop_val > 0:
            mevcut_df.loc[idx, "Ozel_Stop"] = str(stop_val)
        mesaj = f"✔ **{temiz_kod}** portföyde güncellendi! (Yeni Toplam: {yeni_top_lot} Lot | Ort. Maliyet: {yeni_ort_mal:.2f} ₺)"
    else:
        yeni_satir = pd.DataFrame([{
            "Hisse": temiz_kod,
            "Lot": str(lot_sayi),
            "Maliyet": str(maliyet_val),
            "Hedef_Satis": str(hedef_val),
            "Ozel_Stop": str(stop_val)
        }])
        mevcut_df = pd.concat([mevcut_df, yeni_satir], ignore_index=True)
        mesaj = f"✔ **{temiz_kod}** ({lot_sayi} Lot @ {maliyet_val:.2f} ₺ | Stop: {stop_val:.2f} ₺) portföye eklendi!"

    mevcut_df.to_csv(kayit_dosyasi, index=False)
    st.session_state.portfoy_df = mevcut_df
    st.session_state.editor_sayac = st.session_state.get("editor_sayac", 0) + 1
    return mesaj
# ==================== PARÇA 2 / 26 (KISIM A - GÜNCEL v26.2 - DOĞRU YAHOO URL & HIZLI VERİ) ====================
_GLOBAL_ZAMAN_ASIMI_HAVUZU = ThreadPoolExecutor(max_workers=4)
_GLOBAL_ZAMAN_ASIMI_KONTENJAN = BoundedSemaphore(4)

def _zaman_asimli_calistir(fn, sure=4.0, varsayilan=None):
    if not _GLOBAL_ZAMAN_ASIMI_KONTENJAN.acquire(blocking=False):
        return varsayilan
    try:
        islem = _GLOBAL_ZAMAN_ASIMI_HAVUZU.submit(fn)
    except Exception:
        _GLOBAL_ZAMAN_ASIMI_KONTENJAN.release()
        return varsayilan

    islem.add_done_callback(lambda _f: _GLOBAL_ZAMAN_ASIMI_KONTENJAN.release())
    try:
        return islem.result(timeout=max(float(sure), 0.1))
    except Exception:
        islem.cancel()
        return varsayilan

def _df_ram_kucult(df):
    if df is None or df.empty:
        return df
    for col in ("Open", "High", "Low", "Close", "Volume"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    return df

@st.cache_data(ttl=180, max_entries=20, show_spinner=False)
def sembol_verisi_indir(temiz_kod, period="2y"):
    kod = str(temiz_kod or "").strip().upper().replace(".IS", "")
    if not kod:
        return None

    yf_sembol = f"{kod}.IS"

    try:
        yf_api_ana = "https://query1.finance." + "yahoo.com"
        r_j = requests.get(
            f"{yf_api_ana}/v8/finance/chart/{yf_sembol}?range={period}&interval=1d",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=4
        )
        if r_j.status_code == 200:
            res_j = r_j.json().get("chart", {}).get("result")
            if res_j:
                ts_j = res_j[0].get("timestamp") or []
                q_j = (res_j[0].get("indicators", {}).get("quote") or [{}])[0]
                if len(ts_j) >= 35 and q_j.get("close"):
                    df_j = pd.DataFrame({
                        "Open": q_j.get("open"),
                        "High": q_j.get("high"),
                        "Low": q_j.get("low"),
                        "Close": q_j.get("close"),
                        "Volume": q_j.get("volume")
                    }, index=pd.to_datetime(ts_j, unit="s")).dropna()
                    if len(df_j) >= 35:
                        return _df_ram_kucult(df_j)
    except Exception:
        pass

    for deneme_periyot in (period, "2y", "1y"):
        try:
            df = yf.download(
                yf_sembol,
                period=deneme_periyot,
                auto_adjust=True,
                progress=False,
                timeout=6
            )
            if df is not None and not df.empty:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                df = df.dropna(subset=["Close", "High", "Low", "Open", "Volume"]).sort_index()
                if len(df) >= 35:
                    return _df_ram_kucult(df)
        except Exception:
            pass
        if deneme_periyot == period and period in ("1y", "2y"):
            break

    def _bp_gecmis():
        t = bp.Ticker(kod)
        d = t.history(period=period)
        if d is not None and not d.empty:
            d.columns = [str(c).title() for c in d.columns]
            gerekli = ["Close", "High", "Low", "Open", "Volume"]
            if all(col in d.columns for col in gerekli):
                d = d.dropna(subset=gerekli).sort_index()
                if not d.empty:
                    return _df_ram_kucult(d)
        return None

    df_bp = _zaman_asimli_calistir(_bp_gecmis, sure=4.5, varsayilan=None)
    if df_bp is not None and len(df_bp) >= 20:
        return df_bp

    return None

def _tr_sayi_coz(metin):
    try:
        if metin is None:
            return None
        s = str(metin).strip().replace("%", "").replace("₺", "").strip()
        if not s:
            return None
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            s = s.replace(",", ".")
        val = float(s)
        return val if np.isfinite(val) and val > 0 else None
    except Exception:
        return None

def _bigpara_anlik_fiyat_cek(temiz_kod, headers):
    try:
        bp_ana = "https://bigpara." + "hurriyet.com.tr"
        bp_url = f"{bp_ana}/api/v1/borsa/hisseyuzeysel/{temiz_kod}"
        r = requests.get(
            bp_url,
            headers={**headers, "Referer": bp_ana + "/"},
            timeout=2.0
        )
        if r.status_code == 200:
            veri = r.json().get("data", {}).get("hisseYuzeysel", {})
            if isinstance(veri, dict):
                s_val, o_val, v_val = None, None, None
                for k in ("son", "sonfiyat", "kapanis"):
                    aday = _tr_sayi_coz(veri.get(k))
                    if aday:
                        s_val = aday
                        break
                for ok in ("oncekiKapanis", "dunkukapanis"):
                    aday_o = _tr_sayi_coz(veri.get(ok))
                    if aday_o:
                        o_val = aday_o
                        break
                for hk in ("hacimlot", "hacim", "toplamhacim"):
                    aday_v = _tr_sayi_coz(veri.get(hk))
                    if aday_v:
                        v_val = aday_v
                        break
                return s_val, o_val, v_val
    except Exception:
        pass
    return None, None, None

def _google_finance_canli_cek(temiz_kod, headers):
    try:
        gf_ana = "https://www." + "google.com"
        gf_url = f"{gf_ana}/finance/quote/{temiz_kod}:IST"
        r = requests.get(gf_url, headers=headers, timeout=2.5)
        if r.status_code == 200:
            html = r.text
            m_fiyat = re.search(r'data-last-price="([0-9.]+)"', html)
            m_onc = re.search(r'Previous close</div><div[^>]*>[^0-9]*([0-9.,]+)', html)
            s_val = _tr_sayi_coz(m_fiyat.group(1)) if m_fiyat else None
            o_val = _tr_sayi_coz(m_onc.group(1)) if m_onc else None
            if s_val:
                return s_val, o_val
    except Exception:
        pass
    return None, None

def _mynet_anlik_fiyat_cek(temiz_kod, headers):
    try:
        mn_ana = "https://finans." + "mynet.com"
        mn_url = f"{mn_ana}/borsa/hisseler/{temiz_kod.lower()}/"
        r = requests.get(mn_url, headers=headers, timeout=2.5)
        if r.status_code == 200:
            html = r.text
            m_son = re.search(r'class="dynamic-price-[^"]*"[^>]*>([0-9.,]+)<', html)
            m_onc = re.search(r'Önceki Kapanış.*?<span[^>]*>([0-9.,]+)<', html, re.DOTALL)
            s_val = _tr_sayi_coz(m_son.group(1)) if m_son else None
            o_val = _tr_sayi_coz(m_onc.group(1)) if m_onc else None
            if s_val:
                return s_val, o_val
    except Exception:
        pass
    return None, None
# ==================== PARÇA 2 / 26 (KISIM B - GÜNCEL v26.2 - GERÇEK ANLIK FİYAT ÖNCELİKLİ) ====================
def _tradingview_tekil_fiyat_cek(temiz_kod):
    try:
        tv_map = _tradingview_bist_temel_cek()
        kayit = tv_map.get(temiz_kod, {})
        son = kayit.get("son_fiyat")
        onceki = kayit.get("onceki_fiyat")
        hacim = kayit.get("hacim") or 0.0
        if son and son > 0:
            return float(son), (float(onceki) if onceki and onceki > 0 else None), float(hacim)
    except Exception:
        pass
    return None, None, 0.0

def _borsapy_fast_info_cek(temiz_kod):
    def _sorgu():
        t = bp.Ticker(temiz_kod)
        fi = getattr(t, "fast_info", None)
        if fi is not None:
            son = _tr_sayi_coz(
                getattr(fi, "last_price", None)
                or (fi.get("lastPrice") if isinstance(fi, dict) else None)
            )
            onc = _tr_sayi_coz(
                getattr(fi, "previous_close", None)
                or (fi.get("previousClose") if isinstance(fi, dict) else None)
            )
            vol = _tr_sayi_coz(
                getattr(fi, "last_volume", None)
                or (fi.get("lastVolume") if isinstance(fi, dict) else None)
            )
            if son:
                return son, onc, vol
        return None, None, None
    return _zaman_asimli_calistir(_sorgu, sure=2.0, varsayilan=(None, None, None))

def _bp_seans_en_taze_fiyat_cek(temiz_kod):
    tz_tr = pytz.timezone("Europe/Istanbul")
    simdi_tr = datetime.now(tz_tr)
    if simdi_tr.weekday() >= 5 or not (10 <= simdi_tr.hour <= 18):
        return None

    def _sorgu_15m():
        d15 = bp.Ticker(temiz_kod).history(period="2d", interval="15m")
        if d15 is not None and not d15.empty:
            d15.columns = [str(c).title() for c in d15.columns]
            if "Close" in d15.columns:
                son_b = _tr_sayi_coz(d15["Close"].dropna().iat[-1])
                if son_b:
                    return son_b
        return None

    return _zaman_asimli_calistir(_sorgu_15m, sure=2.0, varsayilan=None)

@st.cache_data(ttl=15, max_entries=40, show_spinner=False)
def turk_kaynak_fiyat_getir(temiz_kod, api_url=""):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/json,text/plain,*/*",
        "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8",
        "Cache-Control": "no-cache"
    }

    son_fiyat = None
    onceki_fiyat = None
    hacim_deger = None

    if api_url and api_url.strip():
        try:
            url = api_url.strip().replace("{SEMBOL}", temiz_kod)
            r = requests.get(url, headers=headers, timeout=2.0)
            if r.status_code == 200:
                veri = r.json()
                if isinstance(veri, dict):
                    for anahtar in ("son", "fiyat", "price", "last", "close", "c"):
                        val = _tr_sayi_coz(veri.get(anahtar))
                        if val:
                            son_fiyat = val
                            break
                    for onc_k in ("onceki", "oncekiKapanis", "prev_close", "previousClose"):
                        oval = _tr_sayi_coz(veri.get(onc_k))
                        if oval:
                            onceki_fiyat = oval
                            break
        except Exception:
            pass

    # 1. Öncelik: Bigpara Canlı API (Gecikmesiz anlık BIST verisi)
    if son_fiyat is None or onceki_fiyat is None or hacim_deger is None:
        bp_s, bp_o, bp_v = _bigpara_anlik_fiyat_cek(temiz_kod, headers)
        if son_fiyat is None and bp_s:
            son_fiyat = bp_s
        if onceki_fiyat is None and bp_o:
            onceki_fiyat = bp_o
        if hacim_deger is None and bp_v:
            hacim_deger = bp_v

    # 2. Öncelik: Google Finance Canlı Verisi
    if son_fiyat is None or onceki_fiyat is None:
        gf_s, gf_o = _google_finance_canli_cek(temiz_kod, headers)
        if son_fiyat is None and gf_s:
            son_fiyat = gf_s
        if onceki_fiyat is None and gf_o:
            onceki_fiyat = gf_o

    # 3. Öncelik: Mynet Finans Canlı Verisi
    if son_fiyat is None or onceki_fiyat is None:
        mn_s, mn_o = _mynet_anlik_fiyat_cek(temiz_kod, headers)
        if son_fiyat is None and mn_s:
            son_fiyat = mn_s
        if onceki_fiyat is None and mn_o:
            onceki_fiyat = mn_o

    # 4. Yedek: borsapy fast_info
    if son_fiyat is None or onceki_fiyat is None or hacim_deger is None:
        fi_s, fi_o, fi_v = _borsapy_fast_info_cek(temiz_kod)
        if son_fiyat is None and fi_s:
            son_fiyat = fi_s
        if onceki_fiyat is None and fi_o:
            onceki_fiyat = fi_o
        if hacim_deger is None and fi_v:
            hacim_deger = fi_v

    # 5. Yedek: TradingView & 15m Barlar (Yalnızca üstteki canlı kaynaklar boş dönerse)
    if son_fiyat is None or onceki_fiyat is None or hacim_deger is None:
        tv_son, tv_onc, tv_vol = _tradingview_tekil_fiyat_cek(temiz_kod)
        if son_fiyat is None and tv_son:
            son_fiyat = tv_son
        if onceki_fiyat is None and tv_onc:
            onceki_fiyat = tv_onc
        if hacim_deger is None and tv_vol:
            hacim_deger = tv_vol

    if son_fiyat is None:
        taze_son = _bp_seans_en_taze_fiyat_cek(temiz_kod)
        if taze_son:
            son_fiyat = taze_son

    return son_fiyat, onceki_fiyat, hacim_deger
# ==================== PARÇA 3 / 26 (KISIM A - GÜNCEL v11.0 - TEMİZ & DİNAMİK SEKTÖR) ====================
BANKA_HISSELERI = {
    "AKBNK", "GARAN", "ISCTR", "YKBNK", "HALKB",
    "VAKBN", "TSKB", "SKBNK", "ALBRK", "ICBCT", "QNBFB", "KLNMA"
}

TEKNOLOJI_HISSELERI = {
    "ASELS", "MIATK", "REEDR", "ARDYZ", "LOGO", "FONET", "VBTYZ",
    "INDES", "NETAS", "KAREL", "KRONT", "LINK", "OBASE", "PENTA",
    "EDATA", "HTTBT", "INGRM", "MTRKS", "PAPIL", "PKART", "SMART",
    "ATATP", "DGATE", "DESPC", "ARENA", "ESCOM", "KFEIN", "AZTEK"
}

GYO_SIGORTA_HISSELERI = {
    "EKGYO", "ISGYO", "TRGYO", "RGYAS", "AVPGY", "OZKGY", "ALGYO",
    "AKFGY", "AKSGY", "HLGYO", "KLGYO", "KZBGY", "NUGYO", "PEKGY",
    "RYGYO", "SNGYO", "SRVGY", "VKGYO", "YGGYO", "ZRGYO", "TURSG",
    "ANSGR", "ANHYT", "AKGRT", "AGESA", "RAYSG", "ISMEN", "INFO",
    "GEDIK", "UNLU", "OSMEN", "TERA", "INVEO", "GLBMD", "ISYAT"
}

HIZMET_HOLDING_HISSELERI = {
    "THYAO", "PGSUS", "TAVHL", "CLEBI", "BIMAS", "MGROS", "SOKM",
    "TCELL", "TTKOM", "KCHOL", "SAHOL", "DOHOL", "AGHOL", "TKFEN",
    "ALARK", "ENKAI", "MPARK", "LKMNH", "TABGD", "MAVI", "VAKKO",
    "DESA", "DOAS", "GSDHO", "GLYHO", "NTHOL", "TUKAS", "TRMET",
    "TRENJ"
}

BIST100_YEDEK_LISTE = {
    "AEFES", "AGHOL", "AHGAZ", "AKBNK", "AKCNS", "AKFGY", "AKFYE", "AKSA",
    "AKSEN", "ALARK", "ALBRK", "ALFAS", "ANSGR", "ARCLK", "ARDYZ", "ASELS",
    "ASTOR", "AYDEM", "BAGFS", "BERA", "BIMAS", "BIOEN", "BRSAN", "BRYAT",
    "BUCIM", "CANTE", "CCOLA", "CEMTS", "CIMSA", "CWENE", "DOAS", "DOHOL",
    "ECILC", "ECZYT", "EGEEN", "EKGYO", "ENERY", "ENJSA", "ENKAI", "EREGL",
    "EUPWR", "EUREN", "FROTO", "GARAN", "GESAN", "GLYHO", "GUBRF", "GWIND",
    "HALKB", "HEKTS", "ISCTR", "ISDMR", "ISGYO", "ISMEN", "IZENR", "KAYSE",
    "KCAER", "KCHOL", "KLSER", "KONTR", "KONYA", "KORDS", "KRDMD", "MAVI",
    "MGROS", "MIATK", "MPARK", "ODAS", "OTKAR", "OYAKC", "PETKM", "PGSUS",
    "QUAGR", "REEDR", "SAHOL", "SASA", "SDTTR", "SISE", "SKBNK", "SMRTG",
    "SOKM", "TABGD", "TAVHL", "TCELL", "THYAO", "TKFEN", "TOASO", "TRALT",
    "TRENJ", "TRMET", "TSKB", "TTKOM", "TTRAK", "TUKAS", "TUPRS", "TURSG",
    "ULKER", "VAKBN", "VESBE", "VESTL", "YEOTK", "YKBNK", "YYLGD", "ZOREN"
}

@st.cache_data(ttl=86400, show_spinner=False)
def guncel_bist100_getir():
    dinamik_set = set()
    try:
        idx = bp.Index("XU100")
        bilesenler = getattr(idx, "components", None) or getattr(idx, "stocks", None)
        if bilesenler is not None:
            if isinstance(bilesenler, pd.DataFrame) and not bilesenler.empty:
                for col in ("symbol", "code", "Hisse", "Kod"):
                    if col in bilesenler.columns:
                        for v in bilesenler[col].dropna():
                            kod = str(v).strip().upper().replace(".IS", "")
                            if 2 <= len(kod) <= 6:
                                dinamik_set.add(kod)
                        break
            elif isinstance(bilesenler, (list, tuple, set)):
                for v in bilesenler:
                    kod = str(v).strip().upper().replace(".IS", "")
                    if 2 <= len(kod) <= 6:
                        dinamik_set.add(kod)
    except Exception:
        pass
    return dinamik_set if len(dinamik_set) >= 80 else BIST100_YEDEK_LISTE

BIST100_DERINLIKLI = guncel_bist100_getir()

def _sektor_metinden_coz(info):
    if not isinstance(info, dict):
        return "XUSIN"
    sektor_metin = f"{info.get('sector', '')} {info.get('industry', '')}".lower()
    if any(k in sektor_metin for k in ("bank", "banka")):
        return "XBANK"
    if any(k in sektor_metin for k in ("tech", "software", "yazılım", "bilişim", "elektronik", "telekom", "communications", "iletisim")):
        return "XUTEK"
    if any(k in sektor_metin for k in ("real estate", "gyo", "insurance", "sigorta", "financial", "yatırım", "finans", "finance")):
        return "XUMAL"
    if any(k in sektor_metin for k in ("retail", "airline", "hava", "perakende", "holding", "turizm", "hizmet", "sağlık", "health", "consumer", "ticaret", "ulaştırma")):
        return "XUHIZ"
    return "XUSIN"

@st.cache_data(ttl=86400, show_spinner=False)
def _dinamik_sektor_bul_cached(kod):
    info = _zaman_asimli_calistir(lambda: bp.Ticker(kod).info or {}, sure=3.0, varsayilan={})
    return _sektor_metinden_coz(info)

def sektor_endeks_kodu_bul(temiz_kod, dinamik_sorgu=False, tv_sektor_metin=""):
    kod = str(temiz_kod or "").strip().upper().replace(".IS", "")
    if kod in BANKA_HISSELERI:
        return "XBANK"
    if kod in TEKNOLOJI_HISSELERI:
        return "XUTEK"
    if kod in GYO_SIGORTA_HISSELERI:
        return "XUMAL"
    if kod in HIZMET_HOLDING_HISSELERI:
        return "XUHIZ"
    if tv_sektor_metin and str(tv_sektor_metin).strip():
        return _sektor_metinden_coz({"sector": str(tv_sektor_metin), "industry": ""})
    if not dinamik_sorgu:
        return "XUSIN"
    return _dinamik_sektor_bul_cached(kod)
# ==================== PARÇA 3 / 26 (KISIM B - GÜNCEL v22.0 - GERÇEKÇİ SABAH HACİM FRENİ) ====================
SEKTOR_TEMSILCI_HISSELER = {
    "XBANK": ("AKBNK", "GARAN", "ISCTR", "YKBNK"),
    "XUTEK": ("ASELS", "MIATK", "LOGO", "ARDYZ"),
    "XUMAL": ("EKGYO", "ISGYO", "TURSG", "ISMEN"),
    "XUHIZ": ("THYAO", "BIMAS", "KCHOL", "TCELL"),
    "XUSIN": ("TUPRS", "EREGL", "FROTO", "SISE")
}

def _tv_uzerinden_sentetik_sektor_hesapla(endeks_kodu):
    """Hiç ekstra internet isteği atmadan açılıştaki TradingView tablosundan sektör değişimini hesaplar."""
    temsilciler = SEKTOR_TEMSILCI_HISSELER.get(endeks_kodu, ())
    if not temsilciler:
        return None
    try:
        tv_map = _tradingview_bist_temel_cek()
        if not tv_map:
            return None
        degisimler = []
        for kod in temsilciler:
            kayit = tv_map.get(kod, {})
            sf = kayit.get("son_fiyat")
            of = kayit.get("onceki_fiyat")
            if sf and of and sf > 0 and of > 0:
                deg = ((sf - of) / of) * 100.0
                if np.isfinite(deg):
                    degisimler.append(deg)
        if degisimler:
            return round(float(np.mean(degisimler)), 2)
    except Exception:
        pass
    return None

def _bp_endeks_gecmis_cek(endeks_kodu):
    """borsapy Index modülünden endeks kapanış serisini ve 5 günlük değişimini döner."""
    try:
        df_idx = bp.Index(endeks_kodu).history(period="10d")
        if df_idx is not None and not df_idx.empty:
            df_idx.columns = [str(c).title() for c in df_idx.columns]
            if "Close" in df_idx.columns:
                df_idx = df_idx.dropna(subset=["Close"])
                if len(df_idx) >= 2:
                    son = float(df_idx["Close"].iat[-1])
                    onceki = float(df_idx["Close"].iat[-2])
                    bes_onceki = float(df_idx["Close"].iat[-6]) if len(df_idx) >= 6 else float(df_idx["Close"].iat[0])
                    if son > 0 and onceki > 0 and abs(son - onceki) > 0.001:
                        degisim = ((son - onceki) / onceki) * 100.0
                        degisim_5g = ((son - bes_onceki) / bes_onceki) * 100.0 if bes_onceki > 0 else degisim
                        return round(son, 2), round(degisim, 2), degisim >= -0.5, round(degisim_5g, 2)
    except Exception:
        pass
    return 0.0, None, True, 0.0

@st.cache_data(ttl=300, show_spinner=False)
def tek_endeks_degisim_getir(endeks_kodu, api_url=""):
    """Sektör endekslerini anında TradingView tablosundan, XU100'ü ise hızlı kaynaktan çeker."""
    if endeks_kodu in SEKTOR_TEMSILCI_HISSELER:
        tv_sek = _tv_uzerinden_sentetik_sektor_hesapla(endeks_kodu)
        if tv_sek is not None:
            return 100.0, tv_sek, tv_sek >= -0.5

    try:
        tr_son, tr_onc, _ = turk_kaynak_fiyat_getir(endeks_kodu, api_url)
        if tr_son and tr_son > 0 and tr_onc and tr_onc > 0 and abs(tr_son - tr_onc) > 0.001:
            degisim = ((tr_son - tr_onc) / tr_onc) * 100.0
            return round(tr_son, 2), round(degisim, 2), degisim >= -0.5

        bp_son, bp_deg, bp_trend, _ = _zaman_asimli_calistir(
            lambda: _bp_endeks_gecmis_cek(endeks_kodu),
            sure=2.0,
            varsayilan=(0.0, None, True, 0.0)
        )
        if bp_son > 0 and bp_deg is not None:
            return bp_son, bp_deg, bp_trend
    except Exception:
        pass

    return 0.0, None, True

@st.cache_data(ttl=300, show_spinner=False)
def endeks_durumu_getir(api_url=""):
    son, degisim, trend_pozitif = tek_endeks_degisim_getir("XU100", api_url)
    if son <= 0 or degisim is None:
        return 0.0, 0.0, True, "Normal"

    if degisim <= -1.5:
        durum = "SERT SATICILI"
    elif degisim < -0.4 and not trend_pozitif:
        durum = "ZAYIF / BASKILI"
    elif degisim >= 0.8 and trend_pozitif:
        durum = "GÜÇLÜ YÜKSELİŞ"
    else:
        durum = "YATAY / DENGELİ"

    return son, degisim, trend_pozitif, durum

@st.cache_data(ttl=300, show_spinner=False)
def sektor_endeksleri_ozet_getir(api_url=""):
    """5 sektör endeksini ekstra ağ beklemesi olmadan TradingView önbelleğinden hesaplar."""
    kodlar = ("XBANK", "XUHIZ", "XUSIN", "XUTEK", "XUMAL")
    sonuclar = {}
    for kod in kodlar:
        _, deg, _ = tek_endeks_degisim_getir(kod, api_url)
        sonuclar[kod] = float(deg) if deg is not None and np.isfinite(deg) else None
    return sonuclar

def seans_hacim_carpani_hesapla(bugun_h, ort_h20):
    """Sabah seansındaki robotik sahte hacim patlamalarını sert frenleyen gerçekçi hacim çarpanı."""
    if ort_h20 <= 0:
        return 1.0
    tz = pytz.timezone("Europe/Istanbul")
    simdi = datetime.now(tz)
    if simdi.weekday() < 5 and 10 <= simdi.hour < 18:
        gecen_dk = max((simdi.hour - 10) * 60 + simdi.minute, 15)
        ilerleme = min(gecen_dk / 480.0, 1.0)
        # BIST açılışında (ilk 60 dk) günlük hacmin ~%25-30'u zaten döner; erken saatte şişirmeyi önle
        if gecen_dk <= 45:
            beklenen_pay = max(ilerleme * 2.40, 0.25)
        elif gecen_dk <= 90:
            beklenen_pay = max(ilerleme * 1.95, 0.35)
        elif gecen_dk <= 165:
            beklenen_pay = ilerleme * 1.45
        elif 180 <= gecen_dk <= 255:
            beklenen_pay = ilerleme * 0.92
        else:
            beklenen_pay = ilerleme * 1.00

        tahmini_gun_sonu_h = bugun_h / max(beklenen_pay, 0.15)
        return min(tahmini_gun_sonu_h / ort_h20, 6.0)
    return bugun_h / ort_h20

@st.cache_data(ttl=120, show_spinner=False)
def intraday_veri_getir(sembol, periyot="1h"):
    """Günlük Al-Sat için öncelikle borsapy, yedek olarak Yahoo Finance 1h/15m verisi çeker."""
    temiz = sembol.replace(".IS", "").strip().upper()
    min_bar = 35 if periyot == "15m" else 40

    def _bp_intra():
        t = bp.Ticker(temiz)
        p_str = "30d" if periyot == "1h" else "7d"
        d_bp = t.history(period=p_str, interval=periyot)
        if d_bp is not None and not d_bp.empty:
            d_bp.columns = [str(c).title() for c in d_bp.columns]
            if all(c in d_bp.columns for c in ("Close", "High", "Low", "Open", "Volume")):
                d_bp = d_bp.dropna(subset=["Close", "High", "Low", "Open", "Volume"])
                if len(d_bp) >= min_bar:
                    return d_bp
        return None

    res_bp = _zaman_asimli_calistir(_bp_intra, sure=3.0, varsayilan=None)
    if res_bp is not None:
        return res_bp

    yf_sembol = f"{temiz}.IS"
    try:
        df_intra = yf.download(
            yf_sembol,
            period="60d" if periyot == "1h" else "10d",
            interval=periyot,
            auto_adjust=True,
            progress=False,
            timeout=4
        )
        if df_intra is not None and not df_intra.empty:
            if isinstance(df_intra.columns, pd.MultiIndex):
                df_intra.columns = df_intra.columns.get_level_values(0)
            df_intra = df_intra.dropna(subset=["Close", "High", "Low", "Open", "Volume"])
            if len(df_intra) >= min_bar:
                return df_intra
    except Exception:
        pass
    return None
# ==================== PARÇA 4 / 26 (GÜNCEL v13.6 - GERÇEK SEANS VWAP) ====================
def hesapla_rsi(seri, periyot=14):
    fark = seri.diff()
    kazanc = fark.clip(lower=0)
    kayip = -1 * fark.clip(upper=0)
    ort_kazanc = kazanc.ewm(
        com=periyot - 1, min_periods=periyot
    ).mean()
    ort_kayip = kayip.ewm(
        com=periyot - 1, min_periods=periyot
    ).mean()
    rs = ort_kazanc / ort_kayip.replace(0, 1e-9)
    return 100 - (100 / (1 + rs))


def hesapla_macd(seri):
    ema12 = seri.ewm(span=12, adjust=False).mean()
    ema26 = seri.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    sinyal = macd.ewm(span=9, adjust=False).mean()
    return macd, sinyal, macd - sinyal


def hesapla_bollinger(seri, periyot=20, std_carpan=2):
    sma = seri.rolling(window=periyot).mean()
    std = seri.rolling(window=periyot).std()
    return sma - (std * std_carpan), sma + (std * std_carpan)


def hesapla_stokastik(yuksek, dusuk, kapanis, k_p=14, d_p=3):
    en_dusuk = dusuk.rolling(window=k_p).min()
    en_yuksek = yuksek.rolling(window=k_p).max()
    payda = (en_yuksek - en_dusuk).replace(0, 1e-9)
    k = 100 * ((kapanis - en_dusuk) / payda)
    return k, k.rolling(window=d_p).mean()


def hesapla_atr(yuksek, dusuk, kapanis, periyot=14):
    tr1 = yuksek - dusuk
    tr2 = (yuksek - kapanis.shift()).abs()
    tr3 = (dusuk - kapanis.shift()).abs()
    tr = pd.concat((tr1, tr2, tr3), axis=1).max(axis=1)
    return tr.ewm(
        alpha=1 / periyot, min_periods=periyot, adjust=False
    ).mean()


def hesapla_adx(yuksek, dusuk, kapanis, periyot=14):
    plus_dm = yuksek.diff()
    minus_dm = -dusuk.diff()
    plus_dm = plus_dm.where(
        (plus_dm > minus_dm) & (plus_dm > 0), 0.0
    )
    minus_dm = minus_dm.where(
        (minus_dm > plus_dm) & (minus_dm > 0), 0.0
    )
    atr = hesapla_atr(
        yuksek, dusuk, kapanis, periyot
    ).replace(0, 1e-9)
    plus_di = 100 * (
        plus_dm.ewm(alpha=1 / periyot, adjust=False).mean() / atr
    )
    minus_di = 100 * (
        minus_dm.ewm(alpha=1 / periyot, adjust=False).mean() / atr
    )
    dx_payda = (plus_di + minus_di).replace(0, 1e-9)
    dx = (abs(plus_di - minus_di) / dx_payda) * 100
    return dx.ewm(alpha=1 / periyot, adjust=False).mean()


def hesapla_mfi(yuksek, dusuk, kapanis, hacim, periyot=14):
    tipik = (yuksek + dusuk + kapanis) / 3
    para_akisi = tipik * hacim
    pozitif = para_akisi.where(tipik > tipik.shift(1), 0.0)
    negatif = para_akisi.where(tipik < tipik.shift(1), 0.0)
    poz_top = pozitif.rolling(window=periyot).sum()
    neg_top = negatif.rolling(window=periyot).sum()
    oran = poz_top / neg_top.replace(0, 1e-9)
    return 100 - (100 / (1 + oran))


def hesapla_vwap(yuksek, dusuk, kapanis, hacim, periyot=20):
    tipik = (yuksek + dusuk + kapanis) / 3
    tp_hacim = tipik * hacim
    hacim_top = hacim.rolling(window=periyot).sum().replace(0, 1e-9)
    return tp_hacim.rolling(window=periyot).sum() / hacim_top


def hesapla_seans_vwap(df_intra, periyot="15m"):
    """Hem 15 dakikalık hem 1 saatlik grafikte gerçek seans içi kümülatif VWAP hesaplar."""
    tipik = (df_intra["High"] + df_intra["Low"] + df_intra["Close"]) / 3
    tp_hacim = tipik * df_intra["Volume"]
    if isinstance(df_intra.index, pd.DatetimeIndex):
        gun_grup = df_intra.index.date
        kum_tp = tp_hacim.groupby(gun_grup).cumsum()
        kum_vol = df_intra["Volume"].groupby(gun_grup).cumsum().replace(0, 1e-9)
        return kum_tp / kum_vol
    fallback_p = 7 if periyot == "1h" else 20
    return hesapla_vwap(
        df_intra["High"], df_intra["Low"],
        df_intra["Close"], df_intra["Volume"], fallback_p
    )


def hesapla_choppiness(yuksek, dusuk, kapanis, periyot=14):
    tr1 = yuksek - dusuk
    tr2 = (yuksek - kapanis.shift(1)).abs()
    tr3 = (dusuk - kapanis.shift(1)).abs()
    tr = pd.concat((tr1, tr2, tr3), axis=1).max(axis=1)
    tr_toplam = tr.rolling(window=periyot).sum()
    en_yuksek = yuksek.rolling(window=periyot).max()
    en_dusuk = dusuk.rolling(window=periyot).min()
    aralik = (en_yuksek - en_dusuk).replace(0, 1e-9)
    oran = (tr_toplam / aralik).clip(lower=1e-9)
    return 100.0 * np.log10(oran) / np.log10(periyot)


def hesapla_williams_r(yuksek, dusuk, kapanis, periyot=14):
    en_yuksek = yuksek.rolling(window=periyot).max()
    en_dusuk = dusuk.rolling(window=periyot).min()
    payda = (en_yuksek - en_dusuk).replace(0, 1e-9)
    return -100.0 * ((en_yuksek - kapanis) / payda)


def hesapla_aroon(yuksek, dusuk, periyot=25):
    """Vektörel hızlı Aroon Up & Down hesaplaması."""
    y_arr = yuksek.to_numpy(dtype=float)
    d_arr = dusuk.to_numpy(dtype=float)
    n = len(y_arr)
    up_arr = np.full(n, np.nan)
    down_arr = np.full(n, np.nan)
    if n > periyot:
        from numpy.lib.stride_tricks import sliding_window_view
        y_win = sliding_window_view(y_arr, periyot + 1)
        d_win = sliding_window_view(d_arr, periyot + 1)
        up_arr[periyot:] = (np.argmax(y_win, axis=1) / periyot) * 100.0
        down_arr[periyot:] = (np.argmin(d_win, axis=1) / periyot) * 100.0
    return (
        pd.Series(up_arr, index=yuksek.index),
        pd.Series(down_arr, index=dusuk.index)
    )
# ==================== PARÇA 5 / 26 (GÜNCEL v16.7 - BIST SIKIŞMA HASSASİYETİ) ====================
def hesapla_supertrend(
    yuksek, dusuk, kapanis, periyot=10, carpan=3.0
):
    atr = hesapla_atr(yuksek, dusuk, kapanis, periyot)
    hl2 = (yuksek + dusuk) / 2
    ust_bant = (hl2 + (carpan * atr)).to_numpy(copy=True)
    alt_bant = (hl2 - (carpan * atr)).to_numpy(copy=True)
    kap_arr = kapanis.to_numpy()
    atr_arr = atr.to_numpy()

    n = len(kap_arr)
    st_arr = np.full(n, np.nan)
    yon_arr = np.ones(n, dtype=int)

    for i in range(1, n):
        if np.isnan(atr_arr[i]):
            continue
        if kap_arr[i] > ust_bant[i - 1]:
            yon_arr[i] = 1
        elif kap_arr[i] < alt_bant[i - 1]:
            yon_arr[i] = -1
        else:
            yon_arr[i] = yon_arr[i - 1]
            if yon_arr[i] == 1 and alt_bant[i] < alt_bant[i - 1]:
                alt_bant[i] = alt_bant[i - 1]
            if yon_arr[i] == -1 and ust_bant[i] > ust_bant[i - 1]:
                ust_bant[i] = ust_bant[i - 1]
        st_arr[i] = (
            alt_bant[i] if yon_arr[i] == 1 else ust_bant[i]
        )

    return (
        pd.Series(st_arr, index=kapanis.index),
        pd.Series(yon_arr, index=kapanis.index)
    )


def hesapla_ichimoku(yuksek, dusuk):
    tenkan = (
        yuksek.rolling(window=9).max()
        + dusuk.rolling(window=9).min()
    ) / 2
    kijun = (
        yuksek.rolling(window=26).max()
        + dusuk.rolling(window=26).min()
    ) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(26)
    senkou_b = (
        (
            yuksek.rolling(window=52).max()
            + dusuk.rolling(window=52).min()
        )
        / 2
    ).shift(26)
    return senkou_a, senkou_b


def hesapla_obv(kapanis, hacim):
    degisim = kapanis.diff()
    yon = np.where(degisim > 0, 1, np.where(degisim < 0, -1, 0))
    obv = (hacim * yon).cumsum()
    obv_ema = obv.ewm(span=20, adjust=False).mean()
    return obv, obv_ema


def hesapla_cmf(yuksek, dusuk, kapanis, hacim, periyot=20):
    aralik = (yuksek - dusuk).replace(0, 1e-9)
    mf_carpan = ((kapanis - dusuk) - (yuksek - kapanis)) / aralik
    mf_hacim = mf_carpan * hacim
    hacim_top = hacim.rolling(window=periyot).sum().replace(0, 1e-9)
    return mf_hacim.rolling(window=periyot).sum() / hacim_top


def hesapla_squeeze_pro(yuksek, dusuk, kapanis, periyot=20):
    sma = kapanis.rolling(window=periyot).mean()
    std = kapanis.rolling(window=periyot).std()
    bb_alt = sma - (2.0 * std)
    bb_ust = sma + (2.0 * std)

    atr = hesapla_atr(yuksek, dusuk, kapanis, periyot)
    kc_alt = sma - (1.75 * atr)
    kc_ust = sma + (1.75 * atr)

    sikisma = (bb_alt > kc_alt) & (bb_ust < kc_ust)
    orta_hat = (
        (yuksek.rolling(periyot).max() + dusuk.rolling(periyot).min()) / 2
        + sma
    ) / 2
    momentum = kapanis - orta_hat
    return sikisma, momentum


def hesapla_uyumsuzluk(kapanis, dusuk, yuksek, rsi_seri, mfi_seri, pencere=20):
    """
    Son 20 barda fiyat ve RSI/MFI arasındaki Pozitif (Boğa) veya Negatif (Ayı)
    uyumsuzluğu tespit eder. Negatif uyumsuzluk yalnızca güncel fiyat zirveye
    yakınsa tetiklenir; destek bölgesindeki hissede yanlış alarm üretmez.
    """
    if len(kapanis) < pencere + 5:
        return "Yok"
    try:
        yarim = pencere // 2
        son_fiyat = float(kapanis.iloc[-1])

        eski_dip_f = float(dusuk.iloc[-pencere:-yarim].min())
        yeni_dip_f = float(dusuk.iloc[-yarim:].min())
        eski_dip_rsi = float(rsi_seri.iloc[-pencere:-yarim].min())
        yeni_dip_rsi = float(rsi_seri.iloc[-yarim:].min())
        eski_dip_mfi = float(mfi_seri.iloc[-pencere:-yarim].min())
        yeni_dip_mfi = float(mfi_seri.iloc[-yarim:].min())

        pozitif_uyum = (
            (yeni_dip_f <= eski_dip_f * 1.005)
            and (son_fiyat <= yeni_dip_f * 1.06)
            and (
                (yeni_dip_rsi > eski_dip_rsi + 3.0)
                or (yeni_dip_mfi > eski_dip_mfi + 4.0)
            )
        )

        eski_tepe_f = float(yuksek.iloc[-pencere:-yarim].max())
        yeni_tepe_f = float(yuksek.iloc[-yarim:].max())
        eski_tepe_rsi = float(rsi_seri.iloc[-pencere:-yarim].max())
        yeni_tepe_rsi = float(rsi_seri.iloc[-yarim:].max())
        eski_tepe_mfi = float(mfi_seri.iloc[-pencere:-yarim].max())
        yeni_tepe_mfi = float(mfi_seri.iloc[-yarim:].max())

        negatif_uyum = (
            (yeni_tepe_f > eski_tepe_f * 1.002)
            and (son_fiyat >= yeni_tepe_f * 0.96)
            and (
                (yeni_tepe_rsi < eski_tepe_rsi - 3.0)
                or (yeni_tepe_mfi < eski_tepe_mfi - 4.0)
            )
        )

        if pozitif_uyum and not negatif_uyum:
            return "🟢 Pozitif Uyumsuzluk"
        if negatif_uyum and not pozitif_uyum:
            return "🔴 Negatif Uyumsuzluk"
    except Exception:
        pass
    return "Yok"
# ==================== PARÇA 6 / 26 (GÜNCEL v9.7 - İZ SÜREN STOP DÜZELTİLDİ) ====================
def hesapla_psar(yuksek, dusuk, kapanis, adim=0.02, maks_adim=0.2):
    y_arr = yuksek.to_numpy()
    d_arr = dusuk.to_numpy()
    k_arr = kapanis.to_numpy()
    psar_arr = np.copy(k_arr)

    yukselis = True
    af = adim
    ep = float(y_arr[0])
    psar_arr[0] = float(d_arr[0])

    for i in range(1, len(k_arr)):
        onceki = psar_arr[i - 1]
        if yukselis:
            val = min(
                onceki + af * (ep - onceki),
                d_arr[i - 1],
                d_arr[max(0, i - 2)]
            )
            if d_arr[i] < val:
                yukselis = False
                psar_arr[i] = ep
                ep = float(d_arr[i])
                af = adim
            else:
                psar_arr[i] = val
                if y_arr[i] > ep:
                    ep = float(y_arr[i])
                    af = min(af + adim, maks_adim)
        else:
            val = max(
                onceki + af * (ep - onceki),
                y_arr[i - 1],
                y_arr[max(0, i - 2)]
            )
            if y_arr[i] > val:
                yukselis = True
                psar_arr[i] = ep
                ep = float(y_arr[i])
                af = adim
            else:
                psar_arr[i] = val
                if d_arr[i] < ep:
                    ep = float(d_arr[i])
                    af = min(af + adim, maks_adim)

    return pd.Series(psar_arr, index=kapanis.index)


def hesapla_iz_suren_stop(
    yuksek, dusuk, kapanis, st_cizgi, st_yon, vade="Orta Vade"
):
    if vade == "Günlük Al-Sat":
        atr_carpan = 1.50
    elif vade == "Orta Vade":
        atr_carpan = 2.10
    else:
        atr_carpan = 3.00

    atr = hesapla_atr(yuksek, dusuk, kapanis, 14)
    kap_arr = kapanis.to_numpy()
    yuk_arr = yuksek.to_numpy()
    atr_arr = atr.to_numpy()
    st_arr = st_cizgi.to_numpy()
    yon_arr = st_yon.to_numpy()

    n = len(kap_arr)
    iz_stop = np.full(n, np.nan)
    aktif_zirve = kap_arr[0]
    trend_aktif = True

    for i in range(n):
        if np.isnan(atr_arr[i]) or atr_arr[i] <= 0:
            if i > 0:
                iz_stop[i] = iz_stop[i - 1]
            continue

        if i == 0 or np.isnan(iz_stop[i - 1]):
            aktif_zirve = max(kap_arr[i], yuk_arr[i])
            iz_stop[i] = aktif_zirve - (atr_arr[i] * atr_carpan)
            trend_aktif = yon_arr[i] == 1
        else:
            # Stop kırıldıysa veya SuperTrend düşüşe geçtiyse trend sıfırlanır;
            # tekrar yükseliş onaylanana kadar stop güncel kapanışı aşağıdan takip eder.
            if kap_arr[i] < iz_stop[i - 1] or yon_arr[i] == -1:
                trend_aktif = False
                aktif_zirve = kap_arr[i]
                iz_stop[i] = kap_arr[i] - (atr_arr[i] * atr_carpan)
            else:
                if not trend_aktif:
                    trend_aktif = True
                    aktif_zirve = max(kap_arr[i], yuk_arr[i])
                    iz_stop[i] = aktif_zirve - (atr_arr[i] * atr_carpan)
                else:
                    aktif_zirve = max(aktif_zirve, yuk_arr[i])
                    yeni_seviye = aktif_zirve - (atr_arr[i] * atr_carpan)
                    iz_stop[i] = max(yeni_seviye, iz_stop[i - 1])

        if yon_arr[i] == 1 and not np.isnan(st_arr[i]) and st_arr[i] < kap_arr[i]:
            iz_stop[i] = max(iz_stop[i], st_arr[i])

    return pd.Series(iz_stop, index=kapanis.index)


def hesapla_piyasa_yapisi_ve_hedefler(yuksek, dusuk, kapanis, periyot=60):
    """
    Gerçek Swing Dip/Tepe noktalarını, Fibonacci Uzatma (1.272 / 1.618)
    ve Klasik Pivot seviyelerini birlikte hesaplar.
    """
    son_yuk = yuksek.tail(periyot)
    son_dus = dusuk.tail(periyot)
    tepe = float(son_yuk.max())
    dip = float(son_dus.min())
    fark = max(tepe - dip, 0.01)

    fib_618_destek = tepe - (0.618 * fark)
    fib_ext_1272 = dip + (1.272 * fark)
    fib_ext_1618 = dip + (1.618 * fark)

    swing_dip = float(dusuk.iloc[-13:-1].min()) if len(dusuk) >= 14 else dip
    swing_tepe = float(yuksek.iloc[-13:-1].max()) if len(yuksek) >= 14 else tepe

    son_y = float(yuksek.iloc[-2])
    son_d = float(dusuk.iloc[-2])
    son_k = float(kapanis.iloc[-2])
    pivot = (son_y + son_d + son_k) / 3.0
    r1 = (2.0 * pivot) - son_d
    r2 = pivot + (son_y - son_d)
    s1 = (2.0 * pivot) - son_y

    return {
        "dip": dip,
        "tepe": tepe,
        "fib_618_destek": fib_618_destek,
        "fib_ext_1272": fib_ext_1272,
        "fib_ext_1618": fib_ext_1618,
        "swing_dip": swing_dip,
        "swing_tepe": swing_tepe,
        "r1": r1,
        "r2": r2,
        "s1": s1
    }
# ==================== PARÇA 7 / 26 (GÜNCEL v19.0 - KÖTÜMSER ÇAKIŞMA & ÇİFT YÖN SLİPAJ) ====================
def gecmis_sinyal_karnesi_hesapla(df, vade="Orta Vade", komisyon_yuzde=0.45):
    """
    Aynı mumda hem hedef hem stop görülürse kötümser senaryoyu (stop) uygular,
    alış ve satış tarafında ayrı kayma (slippage) hesaplar.
    """
    if len(df) < 105:
        return 0, 0.0, 0.0, "Yetersiz Veri", 35

    if vade == "Günlük Al-Sat":
        tutma_gun = 3
        etkin_maliyet = max(komisyon_yuzde, 0.55)
    elif vade == "Orta Vade":
        tutma_gun = 15
        etkin_maliyet = komisyon_yuzde
    else:
        tutma_gun = 90 if len(df) >= 210 else 45
        etkin_maliyet = komisyon_yuzde

    acilis = df["Open"].to_numpy()
    kap = df["Close"].to_numpy()
    yuk = df["High"].to_numpy()
    dus = df["Low"].to_numpy()
    vol = df["Volume"].to_numpy()
    atr = df["ATR"].to_numpy()
    st_yon = df["ST_YON"].to_numpy()
    rsi = df["RSI"].to_numpy()
    cmf = df["CMF"].to_numpy()
    adx = df["ADX"].to_numpy()
    vwap = df["VWAP"].to_numpy()
    vwap_kisa = hesapla_vwap(
        df["High"], df["Low"], df["Close"], df["Volume"], periyot=5
    ).to_numpy()
    ort_vol_20 = pd.Series(vol).rolling(20).mean().to_numpy()
    swing_dip_seri = pd.Series(dus).rolling(12).min().shift(1).to_numpy()
    psar = df["PSAR"].to_numpy()
    ema9 = df["EMA9"].to_numpy()
    ema21 = df["EMA21"].to_numpy()
    sma50 = df["SMA50"].to_numpy()
    sma200 = df["SMA200"].to_numpy()
    obv = df["OBV"].to_numpy()
    obv_ema = df["OBV_EMA"].to_numpy()
    chop = df["CHOP"].to_numpy()
    ichi_a = df["ICHI_A"].to_numpy()
    ichi_b = df["ICHI_B"].to_numpy()

    basarili, basarisiz = 0, 0
    getiriler = []
    kazanc_toplam, kayip_toplam = 0.0, 0.0
    maks_dusus = 0.0
    son_sinyal_idx = -999
    bitis = len(df) - tutma_gun - 1

    for i in range(60, bitis):
        if i - son_sinyal_idx < max(4, tutma_gun // 2):
            continue
        if np.isnan(atr[i]) or np.isnan(rsi[i]) or atr[i] <= 0:
            continue

        obv_poz = obv[i] > obv_ema[i]
        chop_uygun = np.isnan(chop[i]) or chop[i] < 61.5
        ichi_ust_i = (
            max(ichi_a[i], ichi_b[i])
            if (np.isfinite(ichi_a[i]) and np.isfinite(ichi_b[i]))
            else sma50[i]
        )

        if vade == "Günlük Al-Sat":
            hacim_uygun = (
                np.isfinite(ort_vol_20[i])
                and ort_vol_20[i] > 0
                and vol[i] >= ort_vol_20[i] * 1.15
            )
            aktif_v_test = vwap_kisa[i] if np.isfinite(vwap_kisa[i]) else vwap[i]
            sinyal_kosulu = (
                st_yon[i] == 1
                and kap[i] > ema9[i]
                and kap[i] > aktif_v_test
                and kap[i] > psar[i]
                and kap[i] > acilis[i]
                and obv_poz
                and hacim_uygun
                and cmf[i] > 0.04
                and 46 <= rsi[i] <= 70
            )
        elif vade == "Orta Vade":
            sinyal_kosulu = (
                st_yon[i] == 1
                and kap[i] > ema21[i]
                and kap[i] > vwap[i]
                and kap[i] > psar[i]
                and obv_poz
                and chop_uygun
                and cmf[i] > 0.03
                and adx[i] >= 19
                and 40 <= rsi[i] <= 68
            )
        else:
            if np.isnan(sma200[i]):
                continue
            bulut_veya_sma50 = (
                (np.isfinite(ichi_ust_i) and kap[i] > ichi_ust_i)
                or (np.isfinite(sma50[i]) and kap[i] > sma50[i])
            )
            sinyal_kosulu = (
                st_yon[i] == 1
                and kap[i] > sma200[i]
                and kap[i] > ema21[i]
                and bulut_veya_sma50
                and obv_poz
                and cmf[i] > 0.02
                and 38 <= rsi[i] <= 68
            )

        if not sinyal_kosulu:
            continue

        ham_giris = float(acilis[i + 1])
        if ham_giris <= 0 or kap[i] <= 0:
            continue

        ertesi_gap = ((ham_giris - kap[i]) / kap[i]) * 100.0
        if ertesi_gap >= 4.0:
            continue

        # Alış tarafı slipaj (+%0.12)
        giris = ham_giris * 1.0012
        son_sinyal_idx = i
        s_dip = float(swing_dip_seri[i]) if np.isfinite(swing_dip_seri[i]) else (giris - atr[i] * 1.5)

        if vade == "Günlük Al-Sat":
            hedef_carpan = 1.35 if adx[i] < 22 else 1.65
            hedef = giris + (atr[i] * hedef_carpan)
            atr_st = giris - (atr[i] * 1.20)
            yap_st = s_dip * 0.995 if s_dip < giris else atr_st
            stop = max(atr_st, yap_st)
            if (giris - stop) < (atr[i] * 0.85):
                stop = giris - (atr[i] * 0.95)
        elif vade == "Orta Vade":
            hedef_carpan = 1.85 if adx[i] < 22 else 2.25
            hedef = giris + (atr[i] * hedef_carpan)
            atr_st = giris - (atr[i] * 1.60)
            yap_st = s_dip * 0.985 if s_dip < giris else atr_st
            stop = max(atr_st, yap_st)
            if (giris - stop) < (atr[i] * 1.15):
                stop = giris - (atr[i] * 1.35)
        else:
            hedef = giris + (atr[i] * 3.60)
            stop = giris - (atr[i] * 2.20)

        sonuc_bulundu = False
        net_g = 0.0
        for j in range(i + 1, i + tutma_gun + 2):
            islem_dd = ((float(dus[j]) - giris) / giris) * 100.0
            if islem_dd < maks_dusus:
                maks_dusus = islem_dd

            gun_acilis = float(acilis[j]) if np.isfinite(acilis[j]) else np.nan
            stop_vuruldu = float(dus[j]) <= stop
            hedef_vuruldu = float(yuk[j]) >= hedef

            # Kötümser kural: Aynı mumda hem stop hem hedef görüldüyse önce stop çalıştı sayılır
            if stop_vuruldu:
                ham_cikis = (
                    min(stop, gun_acilis)
                    if np.isfinite(gun_acilis) and gun_acilis > 0
                    else stop
                )
                cikis_fiyat = ham_cikis * 0.9988  # Satış tarafı slipaj (-%0.12)
                net_g = (((cikis_fiyat - giris) / giris) * 100.0) - etkin_maliyet
                basarisiz += 1
                sonuc_bulundu = True
                break
            elif hedef_vuruldu:
                ham_cikis = (
                    max(hedef, gun_acilis)
                    if np.isfinite(gun_acilis) and gun_acilis > 0
                    else hedef
                )
                cikis_fiyat = ham_cikis * 0.9990  # Satış tarafı slipaj (-%0.10)
                net_g = (((cikis_fiyat - giris) / giris) * 100.0) - etkin_maliyet
                if net_g > 0:
                    basarili += 1
                else:
                    basarisiz += 1
                sonuc_bulundu = True
                break

        if not sonuc_bulundu:
            cikis_fiyat = float(kap[i + tutma_gun + 1]) * 0.9990
            net_g = (((cikis_fiyat - giris) / giris) * 100.0) - etkin_maliyet
            if net_g > 0:
                basarili += 1
            else:
                basarisiz += 1

        getiriler.append(net_g)
        if net_g > 0:
            kazanc_toplam += net_g
        else:
            kayip_toplam += abs(net_g)

    toplam = basarili + basarisiz
    if toplam == 0:
        return 0, 0.0, 0.0, "Sinyal Yok", 40

    oran = round((basarili / toplam) * 100.0, 1)
    ort_getiri = round(float(np.mean(getiriler)), 2)
    kar_faktoru = kazanc_toplam / max(kayip_toplam, 0.1)

    guven_puan = 30
    if toplam >= 6:
        guven_puan += 12
    elif toplam >= 3:
        guven_puan += 6

    if oran >= 65:
        guven_puan += 26
    elif oran >= 55:
        guven_puan += 16
    elif oran < 45:
        guven_puan -= 15

    if ort_getiri >= 2.0:
        guven_puan += 16
    elif ort_getiri > 0:
        guven_puan += 8
    else:
        guven_puan -= 12

    if kar_faktoru >= 1.8:
        guven_puan += 16
    elif kar_faktoru >= 1.25:
        guven_puan += 8
    elif kar_faktoru < 1.0:
        guven_puan -= 10

    if maks_dusus < -12.0:
        guven_puan -= 8

    if toplam < 5:
        guven_puan = min(guven_puan, 48)
    elif toplam < 10:
        guven_puan = min(guven_puan, 58)
    elif toplam < 20:
        guven_puan = min(guven_puan, 70)
    guven_puan = int(np.clip(guven_puan, 0, 100))
    karne_ozet = f"%{oran:.0f} ({basarili}/{toplam}) | KF:{kar_faktoru:.1f} | Örnek:{toplam}"
    return toplam, oran, ort_getiri, karne_ozet, guven_puan
# ==================== PARÇA 8 / 26 (KISIM 1 - GÜNCEL v9.8 - YEREL F/K ÖNCELİKLİ) ====================
@st.cache_data(ttl=1800, show_spinner=False)
def son_kap_haberleri_getir(temiz_kod, adet=2):
    """Hissenin en önemli son 2 KAP bildirim başlığını zaman aşımı korumasıyla çeker."""
    def _kap_cek():
        haberler = []
        gorulen_basliklar = set()
        t = bp.Ticker(temiz_kod)
        kap_df = getattr(t, "news", None)
        if kap_df is None or (isinstance(kap_df, pd.DataFrame) and kap_df.empty):
            kap_df = getattr(t, "kap", None)
        if kap_df is None and hasattr(t, "get_news"):
            kap_df = t.get_news()

        kaynak_liste = []
        if isinstance(kap_df, pd.DataFrame) and not kap_df.empty:
            for _, row in kap_df.head(10).iterrows():
                baslik = str(
                    row.get("title") or row.get("Title")
                    or row.get("Baslik") or row.get("subject") or ""
                ).strip()
                tarih = str(
                    row.get("date") or row.get("Date")
                    or row.get("Tarih") or row.get("published_at") or ""
                ).strip()
                kaynak_liste.append((tarih[:16], baslik))
        elif isinstance(kap_df, list):
            for item in kap_df[:10]:
                if isinstance(item, dict):
                    baslik = str(item.get("title") or item.get("Baslik") or "").strip()
                    tarih = str(item.get("date") or item.get("Tarih") or "").strip()
                    kaynak_liste.append((tarih[:16], baslik))

        for tarih, baslik in kaynak_liste:
            if not baslik:
                continue
            anahtar = baslik.lower().strip()
            if anahtar in gorulen_basliklar:
                continue
            gorulen_basliklar.add(anahtar)
            haberler.append({"tarih": tarih, "baslik": baslik})
            if len(haberler) >= adet:
                break
        return haberler

    return _zaman_asimli_calistir(_kap_cek, sure=3.0, varsayilan=[])

def kap_haber_analiz_et(temiz_kod, gunluk_getiri=0.0):
    """En önemli 2 KAP başlığındaki kritik kelimeleri ve yönlü devre kesicileri analiz eder."""
    haberler = son_kap_haberleri_getir(temiz_kod, adet=2)
    if not haberler:
        return 0, "", []

    pozitif_kelimeler = (
        "ihale", "sözleşme", "iş ilişkisi", "sipariş", "bedelsiz",
        "temettü", "geri alım", "yatırım teşvik", "kapasite artışı",
        "anlaşma", "onaylandı", "kâr payı", "zarardan kâra", "dava lehimize"
    )
    olumlu_istisnalar = (
        "dava lehimize", "davanın reddi", "dava reddedildi", "zarardan kâra",
        "zararın azalması", "tedbir sona erdi", "tedbir kaldırıldı"
    )
    negatif_kelimeler = (
        "tedbir", "brüt takas", "kredili işlem", "sermaye azaltımı",
        "zarar", "dava", "icra", "fesih", "idari para cezası",
        "durdurma", "iflas", "konkordato", "işlem yasağı"
    )

    bulunan_poz = []
    bulunan_neg = []
    devre_kesici_var = False

    for hb in haberler:
        metin_kucuk = hb.get("baslik", "").lower()
        if "devre kesici" in metin_kucuk:
            devre_kesici_var = True

        for pk in pozitif_kelimeler:
            if pk in metin_kucuk and pk not in bulunan_poz:
                bulunan_poz.append(pk)

        istisna_var = any(ist in metin_kucuk for ist in olumlu_istisnalar)
        if not istisna_var:
            for nk in negatif_kelimeler:
                if nk in metin_kucuk and nk not in bulunan_neg:
                    bulunan_neg.append(nk)

    if devre_kesici_var and float(gunluk_getiri or 0.0) <= -1.0:
        if "düşüş devre kesici" not in bulunan_neg:
            bulunan_neg.append("düşüş devre kesici")

    skor_etki = 0
    not_parcalari = []

    if bulunan_poz:
        skor_etki += 6
        etiketler = ", ".join(bulunan_poz[:2]).upper()
        not_parcalari.append(f"📰 KAP Pozitif ({etiketler})")

    if bulunan_neg:
        skor_etki -= 8
        etiketler = ", ".join(bulunan_neg[:2]).upper()
        not_parcalari.append(f"🚨 KAP Riskli ({etiketler})")

    return skor_etki, " | ".join(not_parcalari), haberler

def _bigpara_ve_tablo_temel_cek(temiz_kod):
    """İş Yatırım ve Bigpara üzerinden hissenin güncel BIST F/K ve PD/DD oranlarını çeker."""
    ek = {}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*"
    }

    try:
        is_ana = "https://www." + "isyatirim.com.tr"
        is_url = f"{is_ana}/tr-tr/analiz/hisse/Sayfalar/sirket-karti.aspx?hisse={temiz_kod}"
        r_is = requests.get(is_url, headers=headers, timeout=2.5)
        if r_is.status_code == 200:
            metin = r_is.text
            fk_m = re.search(r"F/K\s*</t[hd]>\s*<td[^>]*>\s*([-0-9.,]+)", metin, re.IGNORECASE | re.DOTALL)
            if fk_m:
                ek["fk"] = fk_m.group(1)
            pd_m = re.search(r"PD/DD\s*</t[hd]>\s*<td[^>]*>\s*([-0-9.,]+)", metin, re.IGNORECASE | re.DOTALL)
            if pd_m:
                ek["pddd"] = pd_m.group(1)
    except Exception:
        pass

    if ek.get("fk") is None or ek.get("pddd") is None:
        try:
            bp_ana = "https://bigpara." + "hurriyet.com.tr"
            r_bp = requests.get(
                f"{bp_ana}/api/v1/borsa/hisseyuzeysel/{temiz_kod}",
                headers={**headers, "Referer": bp_ana + "/"},
                timeout=2.0
            )
            if r_bp.status_code == 200:
                v = r_bp.json().get("data", {}).get("hisseYuzeysel", {})
                if isinstance(v, dict):
                    for k, val in v.items():
                        kl = str(k).lower()
                        if ("kazanc" in kl or kl in ("fk", "pe")) and ek.get("fk") is None:
                            ek["fk"] = val
                        if ("defter" in kl or kl in ("pddd", "pb")) and ek.get("pddd") is None:
                            ek["pddd"] = val
        except Exception:
            pass

    return ek

@st.cache_data(ttl=3600, show_spinner=False)
def detayli_temel_analiz_getir(temiz_kod, hizli_mod=False):
    sonuc = {
        "fk": None,
        "pddd": None,
        "roe": None,
        "borc_ozsermaye": None,
        "gelir_buyume": None,
        "kar_marji": None,
        "nakit_akisi_pozitif": None,
        "bilanco_eksik": True,
        "sektor_kodu": None
    }

    def _temiz_oran(val, yuzde_cevir=False, min_sinir=-500.0, max_sinir=1000.0):
        try:
            if val is None or pd.isna(val):
                return None
            if isinstance(val, str):
                s = val.replace("%", "").strip()
                if s in ("", "-", "A/D", "N/A", "None", "nan", "A.D."):
                    return None
                if "," in s and "." in s:
                    s = s.replace(".", "").replace(",", ".")
                else:
                    s = s.replace(",", ".")
                val = s
            f = float(val)
            if not np.isfinite(f):
                return None
            if yuzde_cevir and abs(f) <= 5.0:
                f = f * 100.0
            if f < min_sinir or f > max_sinir:
                return None
            return round(f, 2)
        except Exception:
            return None

    if hizli_mod:
        bp_info = _zaman_asimli_calistir(
            lambda: bp.Ticker(temiz_kod).info, sure=2.0, varsayilan=None
        )
        ek_temel = {}
    else:
        with ThreadPoolExecutor(max_workers=2) as h_temel:
            f_bp = h_temel.submit(
                _zaman_asimli_calistir, lambda: bp.Ticker(temiz_kod).info, 2.5, None
            )
            f_web = h_temel.submit(_bigpara_ve_tablo_temel_cek, temiz_kod)
            bp_info = f_bp.result()
            ek_temel = f_web.result() or {}

    # 1. Öncelik: Yerel BIST kaynakları (İş Yatırım / Bigpara)
    if isinstance(ek_temel, dict):
        sonuc["fk"] = _temiz_oran(ek_temel.get("fk"), min_sinir=0.1, max_sinir=250.0)
        sonuc["pddd"] = _temiz_oran(ek_temel.get("pddd"), min_sinir=0.05, max_sinir=100.0)

    # 2. Yedek: borsapy / Yahoo Finance (Yalnızca yerel kaynaklarda eksikse F/K ve PD/DD doldurulur)
    if isinstance(bp_info, dict) and bp_info:
        sonuc["sektor_kodu"] = _sektor_metinden_coz(bp_info)
        if sonuc["fk"] is None:
            sonuc["fk"] = _temiz_oran(
                bp_info.get("trailingPE") or bp_info.get("forwardPE") or bp_info.get("pe") or bp_info.get("fk"),
                min_sinir=0.1, max_sinir=250.0
            )
        if sonuc["pddd"] is None:
            sonuc["pddd"] = _temiz_oran(
                bp_info.get("priceToBook") or bp_info.get("pb") or bp_info.get("pddd"),
                min_sinir=0.05, max_sinir=100.0
            )
        sonuc["roe"] = _temiz_oran(
            bp_info.get("returnOnEquity") or bp_info.get("roe"),
            yuzde_cevir=True, min_sinir=-200.0, max_sinir=300.0
        )
        sonuc["borc_ozsermaye"] = _temiz_oran(
            bp_info.get("debtToEquity"),
            min_sinir=0.0, max_sinir=2000.0
        )
        sonuc["gelir_buyume"] = _temiz_oran(
            bp_info.get("revenueGrowth"),
            yuzde_cevir=True, min_sinir=-100.0, max_sinir=1000.0
        )
        sonuc["kar_marji"] = _temiz_oran(
            bp_info.get("profitMargins"),
            yuzde_cevir=True, min_sinir=-200.0, max_sinir=100.0
        )
        fcf = bp_info.get("freeCashflow") or bp_info.get("operatingCashflow")
        if fcf is not None and not pd.isna(fcf):
            sonuc["nakit_akisi_pozitif"] = float(fcf) > 0

    dolu_sayisi = sum(
        1 for k in ("fk", "pddd", "roe", "borc_ozsermaye")
        if sonuc[k] is not None
    )
    sonuc["bilanco_eksik"] = dolu_sayisi < 1
    return sonuc
# ==================== PARÇA 8 / 26 (KISIM 2 - GÜNCEL v20.9 - 15 SANİYE HIZLI ÖNBELLEK) ====================
KOD_DONUSUM_HARITASI = {
    "KOZAA": "TRMET",
    "KOZAL": "TRALT",
    "IPEKE": "TRENJ"
}

BIST_FON_VE_SERTIFIKA_YASAK = {
    "BIST", "XU100", "XBANK", "XUHIZ", "XUSIN", "XUTEK", "XUMAL",
    "QTEMZ", "GMSTR", "GLDTR", "USDTR", "ZGOLD", "ZPX30", "ZPBDL",
    "ZPT10", "ZPLIB", "Z30KP", "Z30EA", "Z30KE", "ZRE20", "ZSR25",
    "ZTM25", "ZTL30", "ZGOVD", "ZBANK", "ZSLVR", "DJIST", "FBIST",
    "NFIST", "ISGLK", "IST30", "APX30", "APBDL", "OPT25", "ALTINS1"
}

@st.cache_data(ttl=15, show_spinner=False)
def _tradingview_bist_temel_cek():
    """BIST hisse senetlerinin gerçek F/K, PD/DD, ROE, kapanış ve hacim verilerini 15 sn arayla çeker."""
    sonuc_map = {}
    try:
        url = "https://scanner." + "tradingview.com" + "/turkey/scan"

        payload = {
            "filter": [
                {"left": "exchange", "operation": "equal", "right": "BIST"},
                {"left": "type", "operation": "equal", "right": "stock"}
            ],
            "options": {"lang": "tr"},
            "markets": ["turkey"],
            "symbols": {"query": {"types": []}, "tickers": []},
            "columns": [
                "name",
                "price_earnings_ttm",
                "price_book_fq",
                "return_on_equity_fq",
                "debt_to_equity_fq",
                "market_cap_basic",
                "close",
                "change",
                "volume",
                "sector",
                "SMA20"
            ],
            "range": [0, 800]
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Content-Type": "application/json"
        }
        r = requests.post(url, json=payload, headers=headers, timeout=3.5)
        if r.status_code == 200:
            veriler = r.json().get("data", [])
            for item in veriler:
                d = item.get("d", [])
                if len(d) >= 6 and d[0]:
                    kod = str(d[0]).strip().upper()
                    kod = KOD_DONUSUM_HARITASI.get(kod, kod)
                    if kod in BIST_FON_VE_SERTIFIKA_YASAK or (len(kod) == 6 and kod.endswith("F")):
                        continue
                    son_f = float(d[6]) if len(d) > 6 and d[6] is not None and float(d[6]) > 0 else None
                    deg_f = float(d[7]) if len(d) > 7 and d[7] is not None else None
                    onc_f = round(son_f / (1.0 + (deg_f / 100.0)), 4) if (son_f and deg_f is not None) else None
                    hacim_f = float(d[8]) if len(d) > 8 and d[8] is not None and float(d[8]) > 0 else 0.0
                    sektor_s = str(d[9]).strip() if len(d) > 9 and d[9] is not None else ""
                    sma20_f = float(d[10]) if len(d) > 10 and d[10] is not None and float(d[10]) > 0 else None
                    sonuc_map[kod] = {
                        "fk": round(float(d[1]), 2) if d[1] is not None and float(d[1]) > 0 else None,
                        "pddd": round(float(d[2]), 2) if d[2] is not None and float(d[2]) > 0 else None,
                        "roe": round(float(d[3]), 2) if d[3] is not None else None,
                        "borc_ozsermaye": round(float(d[4]) * 100.0, 2) if d[4] is not None and float(d[4]) >= 0 else None,
                        "piyasa_degeri": float(d[5]) if d[5] is not None else None,
                        "son_fiyat": son_f,
                        "onceki_fiyat": onc_f,
                        "hacim": hacim_f,
                        "sektor": sektor_s,
                        "sma20": sma20_f
                    }
    except Exception:
        pass
    return sonuc_map

@st.cache_data(ttl=3600, show_spinner=False)
def liste_getir():
    """Birden fazla kaynaktan güncel BIST hisse senetlerini birleştirir (Borsa Yatırım Fonları hariç)."""
    temel_sozluk = _tradingview_bist_temel_cek()
    hisseler = set()

    def _kod_temizle(deger):
        kod = str(deger or "").strip().upper()
        kod = kod.replace(".IS", "").replace("BIST:", "")
        kod = re.sub(r"[^A-Z0-9]", "", kod)
        return KOD_DONUSUM_HARITASI.get(kod, kod)

    def _kod_ekle(deger):
        kod = _kod_temizle(deger)
        if 2 <= len(kod) <= 6 and kod not in BIST_FON_VE_SERTIFIKA_YASAK:
            if not (len(kod) == 6 and kod.endswith("F")):
                hisseler.add(f"{kod}.IS")

    for k in temel_sozluk.keys():
        _kod_ekle(k)

    if len(temel_sozluk) < 400:
        try:
            df_scr = _zaman_asimli_calistir(bp.screen_stocks, sure=3.0, varsayilan=None)
            if df_scr is not None and not df_scr.empty:
                for _, s in df_scr.iterrows():
                    ham_kod = s.get("symbol", s.get("Hisse", ""))
                    _kod_ekle(ham_kod)
                    temiz = _kod_temizle(ham_kod)
                    if temiz and temiz not in BIST_FON_VE_SERTIFIKA_YASAK and temiz not in temel_sozluk:
                        if not (len(temiz) == 6 and temiz.endswith("F")):
                            temel_sozluk[temiz] = {
                                "fk": s.get("pe") or s.get("fk") or s.get("F/K"),
                                "pddd": s.get("pb") or s.get("pddd") or s.get("PD/DD"),
                                "piyasa_degeri": s.get("market_cap") or s.get("piyasa_degeri")
                            }
        except Exception:
            pass

    tamamlayici = """
    A1CAP A1YEN ACSEL ADEL ADESE ADGYO AEFES AGHOL AGROT AHGAZ
    AKBNK AKCNS AKENR AKFGY AKFYE AKGRT AKHAN AKSA AKSEN AKSGY ALARK
    ALBRK ALFAS ALGYO ALKIM ALTNY ANHYT ANSGR ARCLK ARDYZ ARFYE
    ASELS ASGYO ASTOR ATAGY ATAKP ATATP AVHOL AVPGY AYDEM AYEN
    AYGAZ AZTEK BAGFS BANVT BASGZ BAYRK BERA BFREN BIENY BIMAS
    BIOEN BJKAS BLCYT BMSTL BOBET BRSAN BRISA BRKSN BRKVY BRLSM
    BUCIM CANTE CATES CCOLA CELHA CEMAS CEMTS CIMSA CLEBI CMBTN
    CONSE COSMO CVKMD CWENE DAGI DAPGM DARDL DENGE DESA DEVA
    DGATE DGGYO DIRIT DOAS DOCO DOFER DOGUB DOHOL DURDO DYOBY
    EDATA EGEEN EGGUB EGPRO EGSER EKGYO EKOS EKSUN ELITE EMKEL
    ENERY ENJSA ENKAI ENTRA EREGL ESCAR ESEN ETILR EUHOL EUPWR
    EUREN EYGYO FADE FENER FLAP FMIZP FONET FORTE FRIGO FROTO
    GARAN GEDIK GEDZA GENIL GENTS GEREL GESAN GLBMD GLRYH GLYHO
    GOKNR GOLTS GOODY GOZDE GRSEL GSDDE GSDHO GSRAY GUBRF GWIND
    HALKB HATEK HATSN HEKTS HKTM HTTBT HUNER IHAAS IHEVA IHGZT
    IHLAS IHLGM IHYAY IMASM INDES INFO INGRM INTEM INVEO ISCTR
    ISDMR ISFIN ISGYO ISMEN ISYAT IZENR JANTS KAREL KARSN KARTN
    KATMR KAYSE KCAER KCHOL KENT KERVT KFEIN KGYO KLGYO KLKIM
    KLMSN KLRHO KLSER KLSYN KMPUR KNFRT KONKA KONTR KONYA KOPOL
    KORDS KRONT KRPLS KRSTL KRVGD KSTUR KTLEV KTSKR KUTPO KUYAS
    KZBGY LIDER LIDFA LINK LKMNH LOGO LUKSK MAALT MAGEN MAKIM
    MAKTK MANAS MAVI MEDTR MEGAP MEGMT MEPET MERCN MERIT METRO
    MGROS MIATK MIPAZ MNDRS MNDTR MOBTL MPARK MRSHL MSGYO MTRKS
    NATEN NETAS NTGAZ NTHOL NUGYO NUHCM ODAS OBASE ONCSM ORGE
    OSTIM OTKAR OYAKC OYAYO OZATD OZKGY OZRDN PAPIL PARSN PASEU
    PCILT PEKGY PENGD PENTA PETKM PETUN PGSUS PINSU PKART PLTUR
    PNSUT POLHO POLTK PRDGS PRKAB PRKME QUAGR RALYH RAYSG REEDR
    RGYAS RNPOL RODRG RTALB RYGYO RYSAS SAFKR SAHOL SAMAT SANEL
    SANFM SANKO SASA SAYAS SDTTR SEGMN SEKFK SEKUR SELEC SELVA
    SISE SKBNK SKTAS SMART SMRTG SNGYO SNICA SOKM SONME SRVGY
    SUMAS TATEN TATGD TAVHL TBORG TCELL TCKRC TDGYO TEKTU TERA
    TETMT TGSAS THYAO TKFEN TKNSA TLMAN TMSN TOASO TRALT TRCAS
    TRENJ TRGYO TRILC TRMET TSKB TSPOR TTKOM TTRAK TUCLK TUKAS
    TUPRS TURSG ULAS ULKER ULUSE ULUUN UNLU USAK VAKBN VAKFN
    VAKKO VANGD VBTYZ VERUS VESBE VESTL VKFYO VKGYO YAPRK YATAS
    YAYLA YEOTK YESIL YGGYO YIGIT YKBNK YKSLN YUNSA ZOREN
    """.split()
    for kod in tamamlayici:
        _kod_ekle(kod)

    return sorted(hisseler), temel_sozluk
# ==================== PARÇA 9 / 26 (GÜNCEL v20.8 - ÇİFTE CEZA ÖNLEYİCİ KONTROL ZEKÂSI) ====================
def haftalik_mumlara_donustur(df_gunluk):
    """
    Orta ve Uzun Vade analizinde günlük gürültüyü temizlemek için
    veriyi haftalık (W-FRI) OHLCV mumlarına dönüştürür.
    """
    if df_gunluk is None or df_gunluk.empty:
        return df_gunluk
    df_h = df_gunluk.resample("W-FRI").agg({
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
        "Volume": "sum"
    }).dropna(subset=["Close", "High", "Low", "Open"])
    return df_h


def tamamlanmis_haftalik_mum_al(df_haftalik):
    """
    BIST haftalık mumu Cuma 18:15 kapanış seansı sonrası tamamlanmış kabul edilir.
    Haftalık EMA21 ve SuperTrend(10) ısınma süresi (warm-up) için en az 35 hafta kontrolü uygular.
    """
    if df_haftalik is None or len(df_haftalik) < 35:
        return df_haftalik
    tz = pytz.timezone("Europe/Istanbul")
    simdi = datetime.now(tz)
    hafta_bitti = (simdi.weekday() > 4) or (
        simdi.weekday() == 4 and (simdi.hour > 18 or (simdi.hour == 18 and simdi.minute >= 15))
    )
    if not hafta_bitti:
        return df_haftalik.iloc[:-1]
    return df_haftalik


def gun_ici_coklu_onay_kontrol_et(temiz_kod, sadece_1h=True):
    """
    Hızlı Gün İçi Onay Kontrolü (1 Saatlik Odaklı):
    - Ana onay kararı 1 saatlik (1h) grafikteki EMA9 ve Seans VWAP uyumuna göre verilir.
    - Gereksiz 15m indirmesi kapatılarak tarama süresi hızlandırılmıştır.
    """
    df_1h = intraday_veri_getir(temiz_kod, periyot="1h")
    veri_1h_var = False
    onay_1h = False
    rsi_1h = 0.0
    seans_vwap_son = 0.0

    if df_1h is not None and len(df_1h) >= 30:
        veri_1h_var = True
        kap_1h = df_1h["Close"]
        ema9_1h = float(kap_1h.ewm(span=9, adjust=False).mean().iat[-1])
        svwap_1h = float(hesapla_seans_vwap(df_1h, periyot="1h").iat[-1])
        rsi_1h = float(hesapla_rsi(kap_1h, 14).iat[-1])
        son_1h = float(kap_1h.iat[-1])
        seans_vwap_son = round(svwap_1h, 2)
        onay_1h = (son_1h >= ema9_1h * 0.996) and (son_1h >= svwap_1h * 0.996) and (42 <= rsi_1h <= 76)

    veri_15m_var = False
    onay_15m = False
    rsi_15m = 0.0

    if not sadece_1h:
        df_15m = intraday_veri_getir(temiz_kod, periyot="15m")
        if df_15m is not None and len(df_15m) >= 30:
            veri_15m_var = True
            kap_15m = df_15m["Close"]
            ema9_15m = float(kap_15m.ewm(span=9, adjust=False).mean().iat[-1])
            svwap_15m = float(hesapla_seans_vwap(df_15m, periyot="15m").iat[-1])
            rsi_15m = float(hesapla_rsi(kap_15m, 14).iat[-1])
            son_15m = float(kap_15m.iat[-1])
            if seans_vwap_son == 0.0:
                seans_vwap_son = round(svwap_15m, 2)
            onay_15m = (son_15m >= ema9_15m) and (42 <= rsi_15m <= 78)

    veri_tam = veri_1h_var
    tam_onay = onay_1h if veri_1h_var else False

    return (
        tam_onay,
        veri_tam,
        onay_1h,
        veri_1h_var,
        onay_15m,
        veri_15m_var,
        round(rsi_1h, 1),
        round(rsi_15m, 1),
        seans_vwap_son
    )


def kontrol_zekasi_degerlendir(df, analiz_bilgisi, vade="Orta Vade"):
    """Ana skorda puanlanan verileri tekrar cezalandırmadan yalnızca mum fitil kalitesi,
    Risk/Ödül dengesi ve yapısal kırılım temizliğini denetler.
    """
    sonuc = {
        "Kontrol Zekası Puanı": 0,
        "Kontrol Kararı": "VERİ YETERSİZ",
        "Kontrol Notları": "Yeterli teknik veri yok",
        "Dirence Uzaklık (%)": None,
        "Hacim Oranı": None
    }
    if df is None or df.empty or len(df) < 30:
        return sonuc
    son = df.iloc[-1]

    try:
        close = float(son["Close"])
        open_p = float(son["Open"])
        high_p = float(son["High"])
        low_p = float(son["Low"])
    except Exception:
        return sonuc

    if not np.isfinite(close) or close <= 0:
        return sonuc

    puan, notlar = 42, []

    bar_aralik = max(high_p - low_p, 1e-9)
    ust_fitil_oran = (high_p - max(close, open_p)) / bar_aralik
    alt_fitil_oran = (min(close, open_p) - low_p) / bar_aralik

    if close >= open_p and ust_fitil_oran <= 0.28:
        puan += 18
        notlar.append("Kapanış zirveye yakın (temiz mum)")
    elif ust_fitil_oran > 0.55:
        puan -= 12
        notlar.append("Uzun üst fitil (satış baskısı)")
    elif alt_fitil_oran >= 0.50 and close >= open_p:
        puan += 12
        notlar.append("Alttan alıcı tepkili mum")

    hacim_orani = None
    try:
        vol = pd.to_numeric(df["Volume"], errors="coerce")
        ort = float(vol.iloc[-21:-1].mean())
        if ort > 0:
            hacim_orani = float(vol.iloc[-1]) / ort
            if hacim_orani >= 1.4:
                puan += 10
                notlar.append("Hacim teyitli")
            elif hacim_orani >= 0.90:
                puan += 5
                notlar.append("Hacim dengeli")
            else:
                notlar.append("Hacim ortalamanın altında")
    except Exception:
        pass

    diren_uzaklik = None
    try:
        diren = float(pd.to_numeric(df["High"].iloc[-21:-1], errors="coerce").max())
        if diren > 0:
            diren_uzaklik = (diren - close) / close * 100
            if diren_uzaklik >= 4.5:
                puan += 12
                notlar.append("Direnç önü açık")
            elif diren_uzaklik < 0:
                puan += 10
                notlar.append("20 günlük zirve aşılmış")
            elif diren_uzaklik < 1.5:
                puan -= 4
                notlar.append("Dirence yakın")
    except Exception:
        pass

    rr_str = str(analiz_bilgisi.get("Risk/Ödül", "1 : 0"))
    try:
        rr_val = float(rr_str.split(":")[-1].strip())
        if rr_val >= 1.8:
            puan += 16
            notlar.append("Risk/Ödül avantajlı")
        elif rr_val >= 1.3:
            puan += 8
            notlar.append("Risk/Ödül dengeli")
        elif rr_val < 1.15:
            puan -= 8
            notlar.append("Risk/Ödül dar")
    except Exception:
        pass

    uyum_txt = str(analiz_bilgisi.get("Uyumsuzluk", "Yok"))
    negatif_uyum_var = "Negatif Uyumsuzluk" in uyum_txt
    if "Pozitif Uyumsuzluk" in uyum_txt:
        puan += 6
        notlar.append("Pozitif Uyumsuzluk")
    elif negatif_uyum_var:
        puan -= 4
        notlar.append("Negatif Uyumsuzluk notu")

    ozet_txt = str(analiz_bilgisi.get("Robot Özeti", ""))
    tedbir_riski_var = "VBTS" in ozet_txt
    if "Bölünme / Temettü" in ozet_txt:
        notlar.append("Bölünme/Temettü gap uyarısı")
    if tedbir_riski_var:
        puan -= 10
        notlar.append("Olağandışı oynaklık/tedbir ihtimali")

    puan = int(np.clip(puan, 0, 100))
    ana_karar = str(analiz_bilgisi.get("Karar / Sinyal", ""))
    risk_uyarisi_var = negatif_uyum_var or tedbir_riski_var

    if puan >= 72 and "ALINABİLİR" in ana_karar and not risk_uyarisi_var:
        karar = "İKİNCİ ONAY: GÜÇLÜ ADAY"
    elif puan >= 55 and risk_uyarisi_var:
        karar = "ONAYLI / TEMKİNLİ İZLE"
    elif puan >= 55:
        karar = "ONAYLI / İZLE"
    elif puan >= 42:
        karar = "ZAYIF ONAY — TEMKİNLİ OL"
    else:
        karar = "RED — YAPI ZAYIF"

    sonuc.update({
        "Kontrol Zekası Puanı": puan,
        "Kontrol Kararı": karar,
        "Kontrol Notları": " | ".join(notlar) if notlar else "Standart görünüm",
        "Dirence Uzaklık (%)": round(diren_uzaklik, 2) if diren_uzaklik is not None else None,
        "Hacim Oranı": round(hacim_orani, 2) if hacim_orani is not None else None
    })
    return sonuc
# ==================== PARÇA 10 / 26 (KISIM A - v25.8 - İSTANBUL SAAT DİLİMİ & ÖNCEKİ KAPANIŞ KORUMALI) ====================
def hisse_analiz_et(
    sembol,
    df,
    temel_veriler,
    filtre_uygula=True,
    ayarlar=None,
    tekil_mod=False,
    manuel_fiyat=0.0,
    endeks_degisim=0.0,
    sektor_degisimleri=None,
    api_url=""
):
    if ayarlar is None:
        ayarlar = {
            'vade': 'Günlük Al-Sat',
            'min_rsi': 40,
            'max_rsi': 68,
            'min_hacim': 0.95,
            'min_tl_hacim': 20_000_000,
            'fk_aktif': False,
            'max_fk': 20.0,
            'trend_sarti': True,
            'sadece_sikisma': False,
            'sadece_patlama': False,
            'hizli_tarama': False
        }

    temiz = sembol.replace(".IS", "")
    vade = ayarlar.get('vade', 'Günlük Al-Sat')
    tv = temel_veriler.get(temiz, {})
    hizli_tarama = bool(ayarlar.get("hizli_tarama", False)) and (not tekil_mod)

    min_bar = (
        205 if vade == "Uzun Vade"
        else (120 if vade == "Orta Vade" else 80)
    )
    if df is None or df.empty or len(df) < min_bar:
        if tekil_mod:
            veri_periyot = (
                "5y" if vade == "Uzun Vade"
                else ("3y" if vade == "Orta Vade" else "2y")
            )
            df_yeni = sembol_verisi_indir(temiz, period=veri_periyot)
            if df_yeni is not None and not df_yeni.empty:
                df = df_yeni.copy()

    if df is None or df.empty:
        return None, None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    gerekli = ('Close', 'High', 'Low', 'Open', 'Volume')
    df = df.dropna(subset=gerekli).sort_index().copy()

    halka_arz_uyari_notu = ""
    if tekil_mod and len(df) < min_bar and len(df) >= 35:
        eski_vade = vade
        if len(df) >= 120:
            vade = "Orta Vade"
        else:
            vade = "Günlük Al-Sat"
        min_bar = 35
        halka_arz_uyari_notu = (
            f"ℹ️ Yeni halka arz / kısa geçmiş ({len(df)} işlem günü) "
            f"nedeniyle '{eski_vade}' yerine otomatik olarak "
            f"**{vade}** kriterleriyle analiz edildi."
        )

    if len(df) < min_bar:
        return None, None

    if isinstance(df.index, pd.DatetimeIndex):
        try:
            son_tarih = pd.Timestamp(df.index.max())
            if pd.isna(son_tarih):
                return None, None
            if son_tarih.tzinfo is not None:
                son_tarih = (
                    son_tarih.tz_convert("Europe/Istanbul").tz_localize(None)
                )
            simdi_istanbul_naif = datetime.now(
                pytz.timezone("Europe/Istanbul")
            ).replace(tzinfo=None)
            gun_farki = (simdi_istanbul_naif - son_tarih).total_seconds() / 86400.0
            if gun_farki > 12 and not tekil_mod:
                return None, None
            if gun_farki < -1:
                return None, None
        except (TypeError, ValueError, OverflowError):
            return None, None

    canli_fiyat = None
    resmi_onceki = None
    canli_hacim = 0.0

    if tekil_mod:
        tr_son, tr_onc, tr_vol = turk_kaynak_fiyat_getir(temiz, api_url)
        if tr_son and tr_son > 0:
            canli_fiyat = float(tr_son)
        if tr_onc and tr_onc > 0:
            resmi_onceki = float(tr_onc)
        if tr_vol and tr_vol > 0:
            canli_hacim = float(tr_vol)

    if isinstance(tv, dict) and tv:
        if canli_fiyat is None and tv.get("son_fiyat") and float(tv["son_fiyat"]) > 0:
            canli_fiyat = float(tv["son_fiyat"])
        if resmi_onceki is None and tv.get("onceki_fiyat") and float(tv["onceki_fiyat"]) > 0:
            resmi_onceki = float(tv["onceki_fiyat"])
        if canli_hacim <= 0 and tv.get("hacim") and float(tv["hacim"]) > 0:
            canli_hacim = float(tv["hacim"])

    try:
        manuel_fiyat = float(manuel_fiyat or 0.0)
        if np.isfinite(manuel_fiyat) and manuel_fiyat > 0:
            canli_fiyat = manuel_fiyat
    except (TypeError, ValueError):
        manuel_fiyat = 0.0
# ==================== PARÇA 10 / 26 (KISIM B - v26.1 GÜNCEL - ÖNCEKİ KAPANIŞ KAYMA KORUMALI) ====================
    tz_ist = pytz.timezone("Europe/Istanbul")
    simdi_ist = datetime.now(tz_ist)
    bugun_tarih_str = simdi_ist.strftime("%Y-%m-%d")
    son_bar_tarih_str = pd.Timestamp(df.index.max()).strftime("%Y-%m-%d")
    hafta_sonu_veya_seans_disi = (simdi_ist.weekday() >= 5) or (simdi_ist.hour < 10)

    tablo_son = float(df.get("Close").iat[-1])
    tablo_bir_onceki = float(df.get("Close").iat[-2]) if len(df) >= 2 else tablo_son

    # Yeni işlem günü başladıysa ancak tarihsel grafikte henüz bugünün mumu yoksa,
    # grafikteki son bar (tablo_son) doğrudan dünün resmi kapanışıdır; 2 gün öncesine kaymayı engelle.
    if son_bar_tarih_str < bugun_tarih_str and not hafta_sonu_veya_seans_disi:
        if resmi_onceki is None or abs(resmi_onceki - tablo_bir_onceki) < 0.005:
            resmi_onceki = tablo_son
    elif resmi_onceki is None and len(df) >= 2:
        resmi_onceki = tablo_bir_onceki

    kaynak_uyumsuzluk_riski = False
    if canli_fiyat is not None and tablo_son > 0:
        kaynak_fark_yuzde = abs(canli_fiyat - tablo_son) / tablo_son * 100.0
        if kaynak_fark_yuzde > 11.0:
            kaynak_uyumsuzluk_riski = True

        # Yalnızca aktif işlem gününde saat 10:00 sonrası yeni günlük mum ekle
        if son_bar_tarih_str < bugun_tarih_str and not hafta_sonu_veya_seans_disi:
            yeni_idx = pd.Timestamp(bugun_tarih_str)
            if getattr(df.index, "tz", None) is not None:
                yeni_idx = yeni_idx.tz_localize(df.index.tz)
            yeni_satir = df.iloc[[-1]].copy()
            yeni_satir.index = [yeni_idx]
            onceki_resmi_kapanis = float(resmi_onceki) if (resmi_onceki and resmi_onceki > 0) else tablo_son
            yeni_satir["Open"] = onceki_resmi_kapanis
            yeni_satir["High"] = max(onceki_resmi_kapanis, canli_fiyat)
            yeni_satir["Low"] = min(onceki_resmi_kapanis, canli_fiyat)
            yeni_satir["Close"] = canli_fiyat
            yeni_satir["Volume"] = canli_hacim if canli_hacim > 0 else 0.0
            df = pd.concat([df, yeni_satir])
            resmi_onceki = onceki_resmi_kapanis
        else:
            son_idx = df.index.max()
            df.loc[son_idx, "Close"] = canli_fiyat
            if canli_fiyat > float(df.loc[son_idx, "High"]):
                df.loc[son_idx, "High"] = canli_fiyat
            if canli_fiyat < float(df.loc[son_idx, "Low"]):
                df.loc[son_idx, "Low"] = canli_fiyat

    if resmi_onceki is not None and resmi_onceki > 0 and len(df) >= 2:
        onceki_idx = df.index[-2]
        df.loc[onceki_idx, "Close"] = resmi_onceki

    if canli_hacim > 0:
        son_idx = df.index.max()
        if pd.Timestamp(son_idx).strftime("%Y-%m-%d") == bugun_tarih_str or hafta_sonu_veya_seans_disi:
            df.loc[son_idx, "Volume"] = canli_hacim

    kapanis = float(df.get("Close").iat[-1])
    acilis = float(df.get("Open").iat[-1])
    en_yuksek_gun = float(df.get("High").iat[-1])
    en_dusuk_gun = float(df.get("Low").iat[-1])

    if resmi_onceki is not None and resmi_onceki > 0:
        onceki_kapanis = float(resmi_onceki)
    else:
        onceki_kapanis = float(df.get("Close").iat[-2])

    getiri = ((kapanis - onceki_kapanis) / onceki_kapanis) * 100.0 if onceki_kapanis > 0 else 0.0
    acilis_gap_yuzde = ((acilis - onceki_kapanis) / onceki_kapanis) * 100.0 if onceki_kapanis > 0 else 0.0
    rolatif_guc = getiri - endeks_degisim

    bes_gun_once = float(df.get("Close").iat[-6]) if len(df) >= 6 else onceki_kapanis
    getiri_5g = ((kapanis - bes_gun_once) / bes_gun_once) * 100.0 if bes_gun_once > 0 else getiri
    gun_aralik = max(en_yuksek_gun - en_dusuk_gun, 1e-9)
    kapanis_konum_clv = (
        (kapanis - en_dusuk_gun) / gun_aralik
        if (en_yuksek_gun - en_dusuk_gun) > 0 else 0.50
    )

    bolunme_temettu_suphesi = bool(
        (acilis_gap_yuzde <= -14.0 or getiri <= -14.0)
        and (en_yuksek_gun >= en_dusuk_gun)
    )

    son_5_getiri = df["Close"].pct_change().tail(5).dropna()
    vbts_tedbir_suphesi = bool(
        (son_5_getiri.abs() >= 0.095).sum() >= 3
        or (en_yuksek_gun == en_dusuk_gun and float(df["Volume"].iat[-1]) > 0)
    )

    sektor_kodu = sektor_endeks_kodu_bul(
        temiz, dinamik_sorgu=tekil_mod, tv_sektor_metin=tv.get("sektor", "")
    )
    sektor_degisim = None
    if isinstance(sektor_degisimleri, dict):
        try:
            aday_sektor = sektor_degisimleri.get(sektor_kodu)
            if aday_sektor is not None and np.isfinite(float(aday_sektor)):
                sektor_degisim = float(aday_sektor)
        except (TypeError, ValueError):
            sektor_degisim = None
    sektor_rolatif_guc = (getiri - sektor_degisim) if sektor_degisim is not None else None

    bugun_h = float(df.get("Volume").iat[-1])
    ort_h20 = float(df.get("Volume").iloc[:-1].tail(20).mean())
    if tekil_mod and bugun_h < (ort_h20 * 0.25) and len(df) >= 2:
        onceki_h = float(df.get("Volume").iat[-2])
        hacim_x = seans_hacim_carpani_hesapla(max(bugun_h, onceki_h * 0.8), ort_h20)
    else:
        hacim_x = seans_hacim_carpani_hesapla(bugun_h, ort_h20)

    dip_donus_modu = bool(ayarlar.get("dip_donus_modu", False))
    deger_karlilik_modu = bool(ayarlar.get("deger_karlilik_modu", False))
    momentum_avcisi = bool(ayarlar.get("momentum_avcisi", False))
    maks_gunluk_esik = float(ayarlar.get("max_gunluk_getiri", 3.20))
    tavan_kilitleme_siniri = 6.50
    gap_veya_tavan_riski = bool((acilis_gap_yuzde >= 5.5) or (getiri >= tavan_kilitleme_siniri))
    erken_prim_astimi = bool(
        (vade == "Günlük Al-Sat")
        and not momentum_avcisi
        and (getiri > maks_gunluk_esik or acilis_gap_yuzde > maks_gunluk_esik)
    )

    herhangi_sikisma_on = bool(
        ayarlar.get("sadece_sikisma", False) or ayarlar.get("sadece_hacimli_sikisma", False)
    )

    if filtre_uygula and not ayarlar.get("piyasa_rontgeni", False):
        if bolunme_temettu_suphesi or vbts_tedbir_suphesi:
            return None, None
        if ayarlar.get("sadece_bist100", True) and temiz not in BIST100_DERINLIKLI:
            return None, None

        if ayarlar.get("fk_aktif", False) or deger_karlilik_modu:
            tv_fk_on = tv.get("fk")
            max_fk_on = float(ayarlar.get("max_fk", 14.0))
            if tv_fk_on is None or float(tv_fk_on) <= 0 or float(tv_fk_on) > max_fk_on:
                return None, None
            if getiri > maks_gunluk_esik:
                return None, None

        if dip_donus_modu:
            if getiri < -2.0 or getiri > maks_gunluk_esik:
                return None, None
        elif vade == "Günlük Al-Sat" and not ayarlar.get("sadece_patlama", False) and not herhangi_sikisma_on:
            if gap_veya_tavan_riski or erken_prim_astimi or getiri < -0.45:
                return None, None
            if getiri_5g > 12.0:
                return None, None
        elif vade == "Orta Vade" and (getiri <= -3.5 or getiri > maks_gunluk_esik + 1.0):
            return None, None

        if not dip_donus_modu and not herhangi_sikisma_on and hacim_x < ayarlar.get("min_hacim", 0.90):
            return None, None

        etkin_h_on = max(bugun_h, ort_h20)
        min_tl_on = ayarlar.get("min_tl_hacim", 20_000_000)
        if not ayarlar.get("sadece_bist100", True) and min_tl_on > 0:
            if etkin_h_on > 0 and (kapanis * etkin_h_on) < min_tl_on:
                return None, None

        on_rsi = float(hesapla_rsi(df.get("Close").tail(60), 14).iat[-1])
        min_r_on = 25 if dip_donus_modu else min(ayarlar.get("min_rsi", 40), 30)
        max_r_on = 52 if dip_donus_modu else min(ayarlar.get("max_rsi", 68), 72)
        if vade != "Uzun Vade" and (np.isnan(on_rsi) or on_rsi < min_r_on or on_rsi > max_r_on):
            return None, None
# ==================== PARÇA 11 / 26 ====================
    st_carpan = 2.2 if vade == "Orta Vade" else 3.0
    st_cizgi, st_yon = hesapla_supertrend(
        df.get("High"), df.get("Low"), df.get("Close"),
        periyot=10, carpan=st_carpan
    )
    senkou_a, senkou_b = hesapla_ichimoku(
        df.get("High"), df.get("Low")
    )
    obv, obv_ema = hesapla_obv(
        df.get("Close"), df.get("Volume")
    )
    stok_k, stok_d = hesapla_stokastik(
        df.get("High"), df.get("Low"), df.get("Close")
    )
    cmf_seri = hesapla_cmf(
        df.get("High"),
        df.get("Low"),
        df.get("Close"),
        df.get("Volume")
    )
    sikisma_seri, sqz_mom = hesapla_squeeze_pro(
        df.get("High"), df.get("Low"), df.get("Close")
    )
    psar_seri = hesapla_psar(
        df.get("High"), df.get("Low"), df.get("Close")
    )
    chop_seri = hesapla_choppiness(
        df.get("High"), df.get("Low"), df.get("Close"), 14
    )
    willr_seri = hesapla_williams_r(
        df.get("High"), df.get("Low"), df.get("Close"), 14
    )
    aroon_up_seri, aroon_down_seri = hesapla_aroon(
        df.get("High"), df.get("Low"), 25
    )

    iz_stop_seri = hesapla_iz_suren_stop(
        df.get("High"),
        df.get("Low"),
        df.get("Close"),
        st_cizgi,
        st_yon,
        vade=vade
    )

    df = df.assign(
        RSI=hesapla_rsi(df.get("Close"), 14),
        EMA5=df.get("Close").ewm(span=5, adjust=False).mean(),
        EMA9=df.get("Close").ewm(span=9, adjust=False).mean(),
        EMA21=df.get("Close").ewm(span=21, adjust=False).mean(),
        SMA50=df.get("Close").rolling(window=50).mean(),
        SMA200=df.get("Close").rolling(window=200).mean(),
        ATR=hesapla_atr(
            df.get("High"), df.get("Low"), df.get("Close"), 14
        ),
        ADX=hesapla_adx(
            df.get("High"), df.get("Low"), df.get("Close"), 14
        ),
        MFI=hesapla_mfi(
            df.get("High"),
            df.get("Low"),
            df.get("Close"),
            df.get("Volume"),
            14
        ),
        VWAP=hesapla_vwap(
            df.get("High"),
            df.get("Low"),
            df.get("Close"),
            df.get("Volume"),
            20
        ),
        ST=st_cizgi,
        ST_YON=st_yon,
        ICHI_A=senkou_a,
        ICHI_B=senkou_b,
        OBV=obv,
        OBV_EMA=obv_ema,
        STOK_K=stok_k,
        STOK_D=stok_d,
        CMF=cmf_seri,
        SIKISMA=sikisma_seri,
        SQZ_MOM=sqz_mom,
        PSAR=psar_seri,
        CHOP=chop_seri,
        WILLR=willr_seri,
        AROON_UP=aroon_up_seri,
        AROON_DOWN=aroon_down_seri,
        IZ_STOP=iz_stop_seri
    )
# ==================== PARÇA 12 / 26 (GÜNCEL v13.6 - HAFTALIK ONAY UYUMU) ====================
    rsi = float(df.get("RSI").iat[-1])
    ema9 = float(df.get("EMA9").iat[-1])
    ema21 = float(df.get("EMA21").iat[-1])
    sma50 = float(df.get("SMA50").iat[-1])
    sma200 = float(df.get("SMA200").iat[-1])
    atr = float(df.get("ATR").iat[-1])
    oynaklik_yuzde = (atr / kapanis) * 100 if kapanis > 0 else 0.0
    adx_son = float(df.get("ADX").iat[-1])
    adx_onceki = float(df.get("ADX").iat[-2])
    mfi = float(df.get("MFI").iat[-1])
    vwap = float(df.get("VWAP").iat[-1])
    st_son_yon = int(df.get("ST_YON").iat[-1])
    iz_suren_stop = round(float(df.get("IZ_STOP").iat[-1]), 2)

    chop_son = (
        float(df.get("CHOP").iat[-1])
        if pd.notna(df.get("CHOP").iat[-1]) else 50.0
    )
    willr_son = (
        float(df.get("WILLR").iat[-1])
        if pd.notna(df.get("WILLR").iat[-1]) else -50.0
    )
    willr_onceki = (
        float(df.get("WILLR").iat[-2])
        if pd.notna(df.get("WILLR").iat[-2]) else willr_son
    )
    aroon_up = (
        float(df.get("AROON_UP").iat[-1])
        if pd.notna(df.get("AROON_UP").iat[-1]) else 50.0
    )
    aroon_down = (
        float(df.get("AROON_DOWN").iat[-1])
        if pd.notna(df.get("AROON_DOWN").iat[-1]) else 50.0
    )

    testere_piyasa_riski = bool(chop_son >= 61.8 and adx_son < 22)
    willr_erken_dip = bool(
        willr_onceki <= -80.0 and willr_son > -80.0 and kapanis > acilis
    )
    aroon_taze_trend = bool(aroon_up >= 70.0 and aroon_down <= 35.0)

    ichi_a_seri = df.get("ICHI_A").dropna()
    ichi_b_seri = df.get("ICHI_B").dropna()
    ichi_a = float(ichi_a_seri.iat[-1]) if not ichi_a_seri.empty else kapanis
    ichi_b = float(ichi_b_seri.iat[-1]) if not ichi_b_seri.empty else kapanis
    ichi_ust = max(ichi_a, ichi_b)

    obv_pozitif = (
        float(df.get("OBV").iat[-1])
        > float(df.get("OBV_EMA").iat[-1])
    )
    cmf_son = float(df.get("CMF").iat[-1])
    sqz_mom_son = float(df.get("SQZ_MOM").iat[-1])
    psar_pozitif = kapanis > float(df.get("PSAR").iat[-1])

    uyumsuzluk_durum = hesapla_uyumsuzluk(
        df.get("Close"), df.get("Low"), df.get("High"),
        df.get("RSI"), df.get("MFI"), pencere=20
    )

    st_yeni_al = (
        (st_son_yon == 1)
        and (int(df["ST_YON"].iloc[-4:-1].min()) == -1)
    )
    zirve_20_kirilim = kapanis > float(df["Close"].iloc[-21:-1].max())
    taze_kirilim = (
        st_yeni_al
        or zirve_20_kirilim
        or aroon_taze_trend
        or ("Pozitif Uyumsuzluk" in uyumsuzluk_durum)
    )

    haftalik_veri_var = False
    haftalik_onay = False
    haftalik_rsi = rsi
    haftalik_st_pozitif = (st_son_yon == 1)

    if tekil_mod:
        try:
            df_haftalik_ham = haftalik_mumlara_donustur(df)
            df_haftalik = tamamlanmis_haftalik_mum_al(df_haftalik_ham)
            if df_haftalik is not None and len(df_haftalik) >= 35:
                haftalik_veri_var = True
                h_kap = df_haftalik["Close"]
                h_ema21 = float(h_kap.ewm(span=21, adjust=False).mean().iat[-1])
                haftalik_rsi = float(hesapla_rsi(h_kap, 14).iat[-1])
                _, h_st_yon = hesapla_supertrend(
                    df_haftalik["High"], df_haftalik["Low"], h_kap
                )
                haftalik_st_pozitif = int(h_st_yon.iat[-1]) == 1
                haftalik_onay = (
                    (float(h_kap.iat[-1]) > h_ema21) and haftalik_st_pozitif
                )
        except Exception:
            haftalik_veri_var = False
            haftalik_onay = False
    else:
        # 21 haftalık EMA karşılığı (~105 iş günü) ile gerçek haftalık onaya tam uyum
        haftalik_veri_var = len(df) >= 105
        ema105_yaklasik = (
            float(df["Close"].ewm(span=105, adjust=False).mean().iat[-1])
            if haftalik_veri_var else sma50
        )
        haftalik_st_pozitif = bool(
            (kapanis > ema105_yaklasik) and (st_son_yon == 1)
        )
        haftalik_onay = bool(
            haftalik_veri_var
            and (kapanis > ema105_yaklasik)
            and (ema21 > sma50)
            and (st_son_yon == 1)
        )

    gun_ici_onay = False
    gun_ici_veri_tam = False
    onay_1h = False
    veri_1h_var = False
    onay_15m = False
    veri_15m_var = False
    rsi_1h = 0.0
    rsi_15m = 0.0
    seans_vwap_son = 0.0

    if vade == "Günlük Al-Sat" and tekil_mod:
        (
            gun_ici_onay,
            gun_ici_veri_tam,
            onay_1h,
            veri_1h_var,
            onay_15m,
            veri_15m_var,
            rsi_1h,
            rsi_15m,
            seans_vwap_son
        ) = gun_ici_coklu_onay_kontrol_et(temiz)
# ==================== PARÇA 13 / 26 (GÜNCEL v26.6 - TELEFON & BOĞA BAYRAĞI / ÇANAK-KULP) ====================
    govde = abs(kapanis - acilis)
    ust_fitil = en_yuksek_gun - max(kapanis, acilis)
    alt_fitil = min(kapanis, acilis) - float(df.get("Low").iat[-1])
    onceki_yuksek = float(df.get("High").iat[-2])
    onceki_acilis = float(df.get("Open").iat[-2])
    onceki_kapanis_mum = float(df.get("Close").iat[-2])

    boga_yutan = (
        (onceki_kapanis_mum < onceki_acilis)
        and (kapanis > acilis)
        and (kapanis >= onceki_acilis)
        and (acilis <= onceki_kapanis_mum)
    )
    cekic_mum = (
        (govde > 0)
        and (alt_fitil >= govde * 2.0)
        and (ust_fitil <= govde * 0.5)
        and (kapanis >= acilis)
    )
    if boga_yutan:
        mum_formasyon = "🕯️ Boğa Yutan"
    elif cekic_mum:
        mum_formasyon = "🔨 Çekiç Mum"
    else:
        mum_formasyon = "Standart"

    temiz_mum = (
        (kapanis > acilis)
        and (ust_fitil <= govde * 1.1)
        and (kapanis > onceki_yuksek)
    )

    yanlis_kirilim_riski = bool(
        zirve_20_kirilim and (hacim_x < 1.25 or not temiz_mum)
    )

    son_5_sikisma = bool(df.get("SIKISMA").tail(5).any())
    son_3_sikisma = bool(df.get("SIKISMA").tail(3).any())
    bugun_sikisma = bool(df.get("SIKISMA").iat[-1])

    zirve_gevseme_patlama = (
        ((en_yuksek_gun - kapanis) / en_yuksek_gun) * 100.0
        if en_yuksek_gun > 0 else 0.0
    )

    vwap_kontrol_patlama = seans_vwap_son if seans_vwap_son > 0 else vwap
    baskili_piyasa_var = bool(endeks_degisim <= -0.80)

    if baskili_piyasa_var:
        min_patlama_hacim = max(1.10, float(ayarlar.get("min_hacim", 0.85)))
        min_patlama_prim = 0.40
        min_patlama_cmf = 0.005
    else:
        min_patlama_hacim = max(1.25, float(ayarlar.get("min_hacim", 0.85)))
        min_patlama_prim = 0.55
        min_patlama_cmf = 0.015

    patlama_var = bool(
        son_5_sikisma
        and hacim_x >= min_patlama_hacim
        and (min_patlama_prim <= getiri <= 4.20)
        and (getiri_5g <= 14.0)
        and cmf_son >= min_patlama_cmf
        and kapanis_konum_clv >= 0.68
        and zirve_gevseme_patlama <= 1.45
        and (st_son_yon == 1 or psar_pozitif)
        and (kapanis > acilis)
        and (kapanis > ema9)
        and (kapanis > vwap_kontrol_patlama * 0.998)
        and not gap_veya_tavan_riski
    )

    bayrak_direk_getiri = (
        ((float(df["High"].iloc[-12:-3].max()) - float(df["Low"].iloc[-22:-10].min()))
         / max(float(df["Low"].iloc[-22:-10].min()), 0.01)) * 100.0
        if len(df) >= 25 else 0.0
    )
    bayrak_dinlenme_bant = (
        ((float(df["High"].tail(5).max()) - float(df["Low"].tail(5).min()))
         / max(kapanis, 0.01)) * 100.0
    )
    boga_bayragi_var = bool(
        bayrak_direk_getiri >= 10.0
        and bayrak_dinlenme_bant <= 5.5
        and kapanis > ema21
        and cmf_son >= 0.01
        and not gap_veya_tavan_riski
    )
    canak_sol = float(df["High"].iloc[-45:-25].max()) if len(df) >= 45 else 0.0
    canak_dip = float(df["Low"].iloc[-30:-8].min()) if len(df) >= 30 else 0.0
    canak_derinlik = ((canak_sol - canak_dip) / max(canak_sol, 0.01)) * 100.0 if canak_sol > 0 else 0.0
    canak_kulp_var = bool(
        10.0 <= canak_derinlik <= 32.0
        and canak_sol > 0
        and (canak_sol * 0.94 <= kapanis <= canak_sol * 1.03)
        and cmf_son >= 0.01
        and not gap_veya_tavan_riski
    )

    if patlama_var:
        sikisma_etiket = "🚀 ONAYLI PATLAMA"
    elif boga_bayragi_var:
        sikisma_etiket = "🚩 BOĞA BAYRAĞI"
    elif canak_kulp_var:
        sikisma_etiket = "☕ ÇANAK-KULP"
    elif (bugun_sikisma or son_3_sikisma) and sqz_mom_son >= 0:
        sikisma_etiket = "🔥 SIKIŞTI (Patlamaya Hazır)"
    elif bugun_sikisma:
        sikisma_etiket = "⚠️ NEGATİF SIKIŞMA"
    else:
        sikisma_etiket = "Normal"

    def _temel_sayi(val):
        try:
            if val is None or pd.isna(val):
                return None
            f_val = float(val)
            return round(f_val, 2) if f_val > 0 else None
        except Exception:
            return None

    fk = _temel_sayi(tv.get('fk'))
    pddd = _temel_sayi(tv.get('pddd'))
    roe = _temel_sayi(tv.get('roe'))
    borc_ozsermaye = _temel_sayi(tv.get('borc_ozsermaye'))
    gelir_buyume = None
    nakit_akisi_pozitif = None

    if tekil_mod:
        detay_temel = detayli_temel_analiz_getir(temiz)
        if fk is None:
            fk = detay_temel.get("fk")
        if pddd is None:
            pddd = detay_temel.get("pddd")
        if roe is None:
            roe = detay_temel.get("roe")
        if borc_ozsermaye is None:
            borc_ozsermaye = detay_temel.get("borc_ozsermaye")
        gelir_buyume = detay_temel.get("gelir_buyume")
        nakit_akisi_pozitif = detay_temel.get("nakit_akisi_pozitif")

    if fk is not None and (abs(fk - kapanis) < 0.05 or abs(fk - onceki_kapanis) < 0.05 or fk > 250):
        fk = None

    dolu_oran_sayisi = sum(
        1 for deger in (fk, pddd, roe, borc_ozsermaye)
        if deger is not None
    )
    bilanco_eksik = dolu_oran_sayisi < 1

    if bilanco_eksik:
        bilanco_durum = "⚠️ Eksik"
    elif (
        (roe is not None and roe >= 25.0)
        and (borc_ozsermaye is None or borc_ozsermaye <= 120.0)
        and (nakit_akisi_pozitif is not False)
    ):
        bilanco_durum = "✅ Güçlü"
    else:
        bilanco_durum = "🟡 Normal"

    yapi_pencere = (
        min(len(df), 250) if vade == "Uzun Vade"
        else (min(len(df), 65) if vade == "Orta Vade" else min(len(df), 25))
    )
    yapi = hesapla_piyasa_yapisi_ve_hedefler(
        df.get("High"), df.get("Low"), df.get("Close"), yapi_pencere
    )
    fib_618 = yapi["fib_618_destek"]
    fib_tepe = yapi["tepe"]
    piv_r1 = yapi["r1"]
    piv_r2 = yapi["r2"]
    piv_s1 = yapi["s1"]
    swing_dip = yapi["swing_dip"]
    swing_tepe = yapi["swing_tepe"]
    fib_ext_1272 = yapi["fib_ext_1272"]
    fib_ext_1618 = yapi["fib_ext_1618"]

    direnc_mesafe_yuzde = (
        ((fib_tepe - kapanis) / kapanis) * 100
        if (fib_tepe > kapanis and kapanis > 0)
        else 99.0
    )
    ema21_uzaklik_yuzde = (
        ((kapanis - ema21) / ema21) * 100
        if ema21 > 0
        else 0.0
    )
    direnc_yakin_riski = bool(0 < direnc_mesafe_yuzde < 1.8)
    ortalamadan_uzak_riski = bool(ema21_uzaklik_yuzde > 13.0)
# ==================== PARÇA 14 / 26 (1. YARI - v26.6 - TELEFON FORMASYON FİLTRELİ & DENGELİ KALKANLAR) ====================
    ema5 = float(df.get("EMA5").iat[-1])
    dip_donus_formasyonu = bool(
        ("Pozitif Uyumsuzluk" in uyumsuzluk_durum)
        or (mum_formasyon in ("🕯️ Boğa Yutan", "🔨 Çekiç Mum"))
        or willr_erken_dip
    )
    erken_dip_donusu = bool(
        dip_donus_formasyonu
        and (cmf_son > -0.02)
        and (kapanis > ema5 * 0.995 or kapanis > acilis)
        and (24.0 <= rsi <= 52.0)
    )
    erken_uzun_vade_aday = bool(
        (kapanis > sma50)
        and (ema21 > sma50 * 0.99)
        and (cmf_son > 0.0)
        and (st_son_yon == 1)
        and (roe is None or roe >= 10.0)
        and (borc_ozsermaye is None or borc_ozsermaye <= 240.0)
    )

    rontgen_aktif = bool(ayarlar.get("piyasa_rontgeni", False))
    dip_donus_modu = bool(ayarlar.get("dip_donus_modu", False))
    deger_karlilik_modu = bool(ayarlar.get("deger_karlilik_modu", False))
    momentum_avcisi = bool(ayarlar.get("momentum_avcisi", False))
    patlama_filtre_aktif = bool(ayarlar.get("sadece_patlama", False))
    formasyon_filtre_aktif = bool(ayarlar.get("sadece_formasyon", False))
    sikisma_filtre_aktif = bool(ayarlar.get("sadece_sikisma", False))
    hacimli_sikisma_aktif = bool(ayarlar.get("sadece_hacimli_sikisma", False))

    if filtre_uygula and not rontgen_aktif:
        if bolunme_temettu_suphesi or vbts_tedbir_suphesi:
            return None, None

        if ayarlar.get("sadece_bist100", True):
            if temiz not in BIST100_DERINLIKLI:
                return None, None

        if formasyon_filtre_aktif and not (boga_bayragi_var or canak_kulp_var):
            return None, None

        if patlama_filtre_aktif and not patlama_var:
            return None, None

        min_hacim_esik = float(ayarlar.get("min_hacim", 0.90))
        etkin_hacimli_sikisma_esik = max(0.95, min_hacim_esik * 0.90)

        sikisma_hazirlik = bool((bugun_sikisma or son_3_sikisma) and sqz_mom_son >= -0.05 and not patlama_var)
        if hacimli_sikisma_aktif and not ((sikisma_hazirlik or patlama_var) and hacim_x >= etkin_hacimli_sikisma_esik and cmf_son > -0.02):
            return None, None
        if sikisma_filtre_aktif and not (sikisma_hazirlik or patlama_var):
            return None, None

        if dip_donus_modu:
            if not erken_dip_donusu:
                return None, None
            if getiri < -2.0 or getiri > float(ayarlar.get("max_gunluk_getiri", 3.5)):
                return None, None

        if deger_karlilik_modu:
            max_fk_d = float(ayarlar.get("max_fk", 14.0))
            if fk is None or fk <= 0 or fk > max_fk_d:
                return None, None
            if pddd is not None and pddd > 4.0:
                return None, None
            if roe is not None and roe < 10.0:
                return None, None
            if kapanis < sma50 * 0.96:
                return None, None

        herhangi_sikisma_modu = sikisma_filtre_aktif or hacimli_sikisma_aktif
        min_tl_esik = ayarlar.get("min_tl_hacim", 20_000_000)
        if not dip_donus_modu and not patlama_filtre_aktif and not herhangi_sikisma_modu and not formasyon_filtre_aktif:
            if vade == "Günlük Al-Sat":
                if gap_veya_tavan_riski or erken_prim_astimi:
                    return None, None
                if getiri < -0.50:
                    return None, None
            elif vade == "Orta Vade":
                if getiri <= -3.5 or getiri > float(ayarlar.get("max_gunluk_getiri", 3.2)) + 1.5:
                    return None, None

        if not ayarlar.get("sadece_bist100", True) and min_tl_esik > 0:
            ort_tl_hacim = kapanis * ort_h20
            tahmini_gun_tl = kapanis * (ort_h20 * hacim_x) if ort_h20 > 0 else (kapanis * bugun_h)
            if ort_tl_hacim < (min_tl_esik * 0.65) or tahmini_gun_tl < (min_tl_esik * 0.85):
                return None, None

        if not dip_donus_modu and not herhangi_sikisma_modu and hacim_x < min_hacim_esik:
            return None, None

        min_r = ayarlar.get("min_rsi", 40)
        max_r = ayarlar.get("max_rsi", 68)
        aktif_rsi = (
            haftalik_rsi
            if (vade == "Uzun Vade" and haftalik_veri_var)
            else rsi
        )
        if not dip_donus_modu:
            if pd.isna(aktif_rsi) or aktif_rsi < min_r or aktif_rsi > max_r:
                return None, None

        if ayarlar.get("trend_sarti", True) and not herhangi_sikisma_modu and not dip_donus_modu:
            if vade == "Günlük Al-Sat":
                ort_ust = (kapanis > ema9 * 0.997) and (kapanis > ema21 * 0.994)
                yon_ust = (kapanis > vwap * 0.994) and (cmf_son > 0.0) and (obv_pozitif or st_son_yon == 1)
                if not (ort_ust and yon_ust):
                    return None, None
            elif vade == "Orta Vade":
                hafta_ok = st_son_yon == 1 or haftalik_onay or haftalik_st_pozitif
                if not ((kapanis > ema21 and kapanis > sma50 * 0.98 and hafta_ok and cmf_son > -0.01) or erken_dip_donusu):
                    return None, None
            elif vade == "Uzun Vade":
                bulut_ok = (kapanis > ichi_ust) or (kapanis > sma50)
                if not (
                    (kapanis > sma200 and bulut_ok and st_son_yon == 1 and cmf_son > -0.01)
                    or erken_uzun_vade_aday
                ):
                    return None, None

        if ayarlar.get("fk_aktif", False):
            max_fk = ayarlar.get("max_fk", 14.0)
            if fk is None or fk <= 0 or fk > max_fk:
                return None, None

        if ayarlar.get("sadece_yuksek_karne", False):
            _, g_oran_on, _, _, g_puan_on = (
                gecmis_sinyal_karnesi_hesapla(df, vade=vade)
            )
            if g_oran_on < 50.0 or g_puan_on < 50:
                return None, None

        if ayarlar.get("elit_secici_mod", True) and not dip_donus_modu and not patlama_filtre_aktif and not herhangi_sikisma_modu:
            if ortalamadan_uzak_riski or testere_piyasa_riski:
                return None, None
            zirve_geri_cekilme = ((en_yuksek_gun - kapanis) / en_yuksek_gun) * 100.0 if en_yuksek_gun > 0 else 0.0
            if zirve_geri_cekilme > 2.85:
                return None, None
            if endeks_degisim <= -1.25 and (hacim_x < 1.15 or cmf_son < 0.02):
                return None, None
            if vade in ("Orta Vade", "Uzun Vade"):
                if (roe is not None and roe < 8.0) or (borc_ozsermaye is not None and borc_ozsermaye > 250.0):
                    return None, None
# ==================== PARÇA 14 / 26 (2. YARI - GÜNCEL v18.3 - DESTEK BANDI KORUMALI) ====================
    macd, sig, _ = hesapla_macd(df.get("Close"))
    bbl, bbu_seri = hesapla_bollinger(df.get("Close"))
    df = df.assign(BBL=bbl, BBU=bbu_seri)
    bbu = float(df.get("BBU").iat[-1])
    macd_son = float(macd.iat[-1])
    sig_son = float(sig.iat[-1])

    aktif_vwap = seans_vwap_son if seans_vwap_son > 0 else vwap

    if vade == "Günlük Al-Sat":
        atr_stop_g = kapanis - (atr * 1.20)
        yapisal_stop_g = (
            swing_dip * 0.995 if swing_dip < kapanis else atr_stop_g
        )
        piv_stop_g = piv_s1 * 0.995 if piv_s1 < kapanis else atr_stop_g
        stop_loss = round(max(atr_stop_g, yapisal_stop_g, piv_stop_g), 2)
        if (kapanis - stop_loss) < (atr * 0.85):
            stop_loss = round(kapanis - (atr * 0.95), 2)

        destek_taban = min(ema5, ema9, aktif_vwap)
        al_alt = round(
            max(destek_taban * 0.996, stop_loss + (atr * 0.40)), 2
        )
        al_ust = round(
            min(
                kapanis,
                max(al_alt + (atr * 0.35), destek_taban + (atr * 0.35))
            ),
            2
        )
        if al_ust <= al_alt:
            al_ust = round(max(al_alt, kapanis) * 1.005, 2)

        if adx_son < 22:
            h1_ham = (
                min(piv_r1, kapanis + (atr * 1.45))
                if piv_r1 > kapanis
                else (kapanis + atr * 1.35)
            )
            h2_ham = max(bbu, kapanis + (atr * 2.00))
        else:
            h1_ham = (
                max(piv_r1, kapanis + (atr * 1.65))
                if piv_r1 > kapanis
                else (kapanis + atr * 1.65)
            )
            h2_ham = (
                max(piv_r2, bbu, kapanis + (atr * 2.45))
                if piv_r2 > h1_ham
                else max(bbu, kapanis + (atr * 2.45))
            )

        hedef_1 = round(h1_ham, 2)
        hedef_2 = round(max(h2_ham, hedef_1 + (atr * 0.60)), 2)

    elif vade == "Orta Vade":
        atr_stop_o = kapanis - (atr * 1.65)
        yapisal_stop_o = (
            swing_dip * 0.985 if swing_dip < kapanis else atr_stop_o
        )
        fibo_stop_o = fib_618 * 0.985 if fib_618 < kapanis else atr_stop_o
        stop_loss = round(
            max(atr_stop_o, min(yapisal_stop_o, fibo_stop_o)), 2
        )
        if (kapanis - stop_loss) < (atr * 1.15):
            stop_loss = round(kapanis - (atr * 1.35), 2)

        ort_destek = (
            max(ema21, sma50)
            if kapanis > max(ema21, sma50)
            else min(ema21, sma50)
        )
        al_alt = round(
            max(ort_destek * 0.985, stop_loss + (atr * 0.50)), 2
        )
        al_ust = round(
            min(
                kapanis * 1.005,
                max(al_alt + (atr * 0.45), ort_destek + (atr * 0.55))
            ),
            2
        )
        if al_ust <= al_alt:
            al_ust = round(max(al_alt, kapanis) * 1.008, 2)

        zirve_kirildi = kapanis >= (fib_tepe * 0.98)
        if zirve_kirildi:
            h1_orta = (
                min(fib_ext_1272, kapanis + atr * 2.75)
                if fib_ext_1272 > kapanis
                else (kapanis + atr * 2.40)
            )
            h2_orta = (
                min(fib_ext_1618, h1_orta + atr * 2.25)
                if fib_ext_1618 > h1_orta
                else (h1_orta + atr * 1.85)
            )
        else:
            h1_orta = (
                fib_tepe
                if (kapanis + atr * 1.2 < fib_tepe <= kapanis + atr * 3.0)
                else (kapanis + atr * 2.35)
            )
            h2_orta = min(
                max(fib_ext_1272, bbu, kapanis + (atr * 3.60)),
                h1_orta + (atr * 2.50),
                kapanis * 1.28
            )

        if adx_son < 22:
            h1_orta = min(h1_orta, max(bbu, kapanis + atr * 1.95))

        hedef_1 = round(h1_orta, 2)
        hedef_2 = round(max(h2_orta, hedef_1 + (atr * 1.05)), 2)

    else:
        atr_stop_u = kapanis - (atr * 2.60)
        sma200_stop = (
            sma200 * 0.965
            if (not np.isnan(sma200) and sma200 < kapanis)
            else atr_stop_u
        )
        dip250_stop = (
            yapi["dip"] * 0.97 if yapi["dip"] < kapanis else atr_stop_u
        )
        stop_loss = round(
            min(atr_stop_u, max(sma200_stop, dip250_stop)), 2
        )
        if (kapanis - stop_loss) < (atr * 2.10):
            stop_loss = round(kapanis - (atr * 2.35), 2)
        if (kapanis - stop_loss) > (kapanis * 0.22):
            stop_loss = round(kapanis * 0.80, 2)

        uzun_destek_ana = (
            sma200
            if (not np.isnan(sma200) and sma200 < kapanis)
            else sma50
        )
        al_alt = round(
            max(uzun_destek_ana * 0.975, stop_loss + (atr * 0.90)), 2
        )
        al_ust = round(
            min(
                kapanis * 1.01,
                max(al_alt + (atr * 0.70), min(sma50, kapanis) * 0.995)
            ),
            2
        )
        if al_ust <= al_alt:
            al_ust = round(max(al_alt, kapanis * 0.995) * 1.012, 2)

        uzun_zirve_kirildi = kapanis >= (fib_tepe * 0.97)
        if uzun_zirve_kirildi:
            h1_uzun = max(fib_ext_1272, kapanis + (atr * 4.50))
            h2_uzun = max(fib_ext_1618, h1_uzun + (atr * 2.80))
        else:
            h1_uzun = (
                fib_tepe
                if (kapanis + atr * 2.8 < fib_tepe <= kapanis * 1.45)
                else max(fib_ext_1272 * 0.95, kapanis + (atr * 4.20))
            )
            h2_uzun = max(
                fib_ext_1618,
                fib_tepe * 1.15,
                h1_uzun + (atr * 2.60)
            )

        hedef_1 = round(min(h1_uzun, kapanis * 1.50), 2)
        hedef_2 = round(
            min(max(h2_uzun, hedef_1 + (atr * 2.00)), kapanis * 1.85), 2
        )

    if al_ust > kapanis * 1.002:
        al_ust = round(kapanis * 0.995, 2)
        al_alt = round(max(stop_loss + (atr * 0.25), al_ust * 0.975), 2)
        if al_alt >= al_ust:
            al_alt = round(al_ust * 0.985, 2)

    if kapanis > stop_loss:
        iz_suren_stop = round(
            max(iz_suren_stop, stop_loss + (atr * 0.25)), 2
        )

    risk = max(kapanis - stop_loss, 0.01)
    odul = max(hedef_1 - kapanis, 0.0)
    rr_oran = round(odul / risk, 2)

    toplam_sermaye = float(ayarlar.get("toplam_sermaye", 100000.0))
    risk_yuzde = float(ayarlar.get("risk_yuzde", 1.5))
    risk_tutari_tl = toplam_sermaye * (risk_yuzde / 100.0)
    ham_lot = (
        int(np.floor(risk_tutari_tl / risk))
        if (kapanis > stop_loss and rr_oran >= 1.0)
        else 0
    )
    onerilen_lot = ham_lot
    if kapanis > 0 and (onerilen_lot * kapanis) > (toplam_sermaye * 0.30):
        onerilen_lot = int(np.floor((toplam_sermaye * 0.30) / kapanis))

    if kapanis > stop_loss and rr_oran >= 1.0 and ham_lot == 0:
        satis_plani_metin = (
            f"⚠️ Risk Bütçesi Yetersiz (1 Lot Stop Riski {risk:.2f} ₺ > "
            f"Maks. Risk {risk_tutari_tl:.2f} ₺)"
        )
    else:
        satis_plani_metin = "⏳ Alım Önerilmiyor (Onay Bekleniyor)"

    sikisma_veya_patlama_secili = bool(
        ayarlar.get("sadece_sikisma", False)
        or ayarlar.get("sadece_hacimli_sikisma", False)
        or ayarlar.get("sadece_patlama", False)
    )
    min_rr_esik = 1.15 if vade == "Günlük Al-Sat" else 1.25
    if (
        filtre_uygula
        and ayarlar.get("elit_secici_mod", True)
        and not rontgen_aktif
        and not momentum_avcisi
        and not sikisma_veya_patlama_secili
    ):
        if rr_oran < min_rr_esik:
            return None, None
# ==================== PARÇA 15 / 26 (KISIM 1A - v26.2 - DENGELİ BOĞA TUZAĞI & ZİRVE KORUMA) ====================
    if hizli_tarama and not ayarlar.get("sadece_yuksek_karne", False):
        gecmis_adet, gecmis_oran, gecmis_getiri, karne_ozet, guven_puani = (
            0, 50.0, 0.0, "Aday Doğrulamada", 50
        )
    else:
        gecmis_adet, gecmis_oran, gecmis_getiri, karne_ozet, guven_puani = (
            gecmis_sinyal_karnesi_hesapla(df, vade=vade)
        )

    vwap_5g = float(
        hesapla_vwap(df["High"], df["Low"], df["Close"], df["Volume"], 5).iat[-1]
    )
    if vade == "Günlük Al-Sat":
        aktif_vwap = seans_vwap_son if seans_vwap_son > 0 else vwap_5g
    else:
        aktif_vwap = seans_vwap_son if seans_vwap_son > 0 else vwap

    al_onay = sum([
        kapanis > aktif_vwap,
        kapanis > ema9,
        kapanis > ema21,
        obv_pozitif,
        macd_son > sig_son,
        44 <= rsi <= 67,
        cmf_son > 0.03,
        psar_pozitif or st_son_yon == 1,
        kapanis_konum_clv >= 0.65,
        haftalik_onay or aroon_taze_trend
    ])

    zirveden_gevseme_yuzde = (
        ((en_yuksek_gun - kapanis) / en_yuksek_gun) * 100.0
        if en_yuksek_gun > 0 else 0.0
    )
    gun_ici_marj_yuzde = (
        ((en_yuksek_gun - en_dusuk_gun) / en_dusuk_gun) * 100.0
        if en_dusuk_gun > 0 else 0.0
    )
    gunluk_zirve_bozuldu = bool(
        (
            vade == "Günlük Al-Sat"
            and (
                zirveden_gevseme_yuzde > 3.10
                or (gun_ici_marj_yuzde > 1.80 and kapanis_konum_clv < 0.45)
            )
        )
        or (vade != "Günlük Al-Sat" and zirveden_gevseme_yuzde > 3.20 and getiri >= 3.0)
    )
    gunluk_tepe_gevseme_alim_engel = bool(
        (vade == "Günlük Al-Sat")
        and (
            zirveden_gevseme_yuzde > 2.65
            or (gun_ici_marj_yuzde > 1.80 and kapanis_konum_clv < 0.52)
        )
    )

    eski_zirve_60 = float(df["High"].iloc[-61:-1].max()) if len(df) >= 61 else fib_tepe
    zirve_ustu_pay = ((kapanis - eski_zirve_60) / eski_zirve_60) * 100.0 if eski_zirve_60 > 0 else -1.0
    boga_tuzagi_riski = bool(
        (0.0 <= zirve_ustu_pay <= 2.2)
        and (hacim_x < 1.10 or cmf_son < 0.005 or kapanis_konum_clv < 0.60)
    )

    yarin_dikkat_adayi = bool(
        (cmf_son >= 0.045)
        and obv_pozitif
        and (kapanis > ema9)
        and (kapanis >= acilis)
        and (kapanis_konum_clv >= 0.80)
        and (0.15 <= getiri <= 2.20)
        and (getiri_5g <= 10.5)
        and (44.0 <= rsi <= 64.0)
        and (zirveden_gevseme_yuzde <= 0.65)
        and (
            (bugun_sikisma and sqz_mom_son > 0)
            or ("Pozitif Uyumsuzluk" in uyumsuzluk_durum)
            or (mum_formasyon != "Standart")
            or (hacim_x >= 1.25)
        )
    )

    endeks_veya_sektor_zayif = bool(
        (endeks_degisim <= -0.80)
        or (sektor_degisim is not None and sektor_degisim <= -0.95)
    )
    endeks_sert_saticili = bool(
        (endeks_degisim <= -1.40)
        or (sektor_degisim is not None and sektor_degisim <= -1.55)
    )
    sektor_ayrisma_yetersiz = bool(
        sektor_rolatif_guc is not None and sektor_rolatif_guc < 0.65
    )
    gunluk_ayrisma_yetersiz = bool(
        (vade == "Günlük Al-Sat")
        and (
            (endeks_sert_saticili and (rolatif_guc < 2.00 or sektor_ayrisma_yetersiz))
            or (endeks_veya_sektor_zayif and (rolatif_guc < 1.20 or sektor_ayrisma_yetersiz))
        )
    )

    endeks_baskili = endeks_degisim <= -1.5
    zayif_gecmis_riski = bool(
        (not hizli_tarama) and gecmis_adet >= 4 and (gecmis_oran < 42.0 or guven_puani < 30)
    )

    gunluk_erken_esik = 4.50 if momentum_avcisi else maks_gunluk_esik

    gunluk_ilk_yukselis = bool(
        (vade == "Günlük Al-Sat")
        and (0.20 <= getiri <= gunluk_erken_esik)
        and (getiri_5g <= 12.0)
        and (kapanis >= acilis * 0.998)
        and (kapanis > ema5 * 0.998)
        and (kapanis > ema9)
        and (kapanis > aktif_vwap * 0.997)
        and obv_pozitif
        and (cmf_son >= 0.025)
        and (44 <= rsi <= 67)
        and (hacim_x >= 1.00)
        and (kapanis_konum_clv >= 0.60 or gun_ici_marj_yuzde <= 1.60)
        and not gap_veya_tavan_riski
        and not gunluk_zirve_bozuldu
        and not gunluk_tepe_gevseme_alim_engel
        and not gunluk_ayrisma_yetersiz
        and not boga_tuzagi_riski
    )
# ==================== PARÇA 15 / 26 (KISIM 1B - GÜNCEL v26.5 - UZUN VADE SIRALAMA DÜZELTİLDİ) ====================
    st_son_deger = float(df["ST"].iat[-1])
    if vade == "Günlük Al-Sat":
        hizli_ort = max(ema5, ema9)
        ort_direnc = (
            hizli_ort if kapanis < hizli_ort else max(ema9, aktif_vwap, kapanis)
        )
        kontrol_esik_fiyat = round(ort_direnc * 1.004, 2)
    elif vade == "Orta Vade":
        ort_direnc = (
            max(ema21, sma50) if kapanis < sma50 else max(ema21, kapanis)
        )
        kontrol_esik_fiyat = round(ort_direnc * 1.008, 2)
    else:
        uzun_ort = max(sma50, sma200) if not np.isnan(sma200) else sma50
        ort_direnc = uzun_ort if kapanis < uzun_ort else max(sma50, kapanis)
        kontrol_esik_fiyat = round(uzun_ort * 1.01, 2)

    if vade == "Günlük Al-Sat":
        aday_direncler = sorted([
            d for d in (piv_r1, piv_r2, bbu, swing_tepe, fib_tepe)
            if d > kontrol_esik_fiyat * 1.012
        ])
        if aday_direncler:
            hedef_1 = round(aday_direncler[0], 2)
            ust_direncler = [d for d in aday_direncler[1:] if d > hedef_1 * 1.02]
            if ust_direncler:
                hedef_2 = round(ust_direncler[0], 2)
            else:
                hedef_2 = round(max(hedef_2, hedef_1 + (atr * 1.0)), 2)

        if kapanis > 0:
            maks_gunluk_h1 = round(max(kapanis + (atr * 1.8), kapanis * 1.06), 2)
            if hedef_1 > maks_gunluk_h1:
                hedef_1 = maks_gunluk_h1
            maks_gunluk_h2 = round(max(hedef_1 + (atr * 1.5), kapanis * 1.11), 2)
            if hedef_2 > maks_gunluk_h2:
                hedef_2 = maks_gunluk_h2
            if hedef_2 <= hedef_1:
                hedef_2 = round(hedef_1 + max(atr * 0.8, kapanis * 0.025), 2)

    elif vade == "Orta Vade":
        orta_direncler = sorted([
            d for d in (fib_tepe, fib_ext_1272, fib_ext_1618)
            if d > max(kontrol_esik_fiyat * 1.02, kapanis + (atr * 1.8))
        ])
        if orta_direncler:
            hedef_1 = round(min(orta_direncler[0], kapanis * 1.24), 2)
            ust_orta = [d for d in orta_direncler[1:] if d > hedef_1 * 1.03]
            if ust_orta:
                hedef_2 = round(min(ust_orta[0], kapanis * 1.38), 2)
            else:
                hedef_2 = round(max(hedef_2, hedef_1 + (atr * 1.6)), 2)
        if hedef_2 <= hedef_1:
            hedef_2 = round(hedef_1 + max(atr * 1.4, kapanis * 0.05), 2)

        if kontrol_esik_fiyat >= hedef_1 * 0.94:
            ara_orta = min(ema21, sma50) if kapanis < min(ema21, sma50) else max(ema21, kapanis)
            kontrol_esik_fiyat = round(min(ara_orta * 1.008, hedef_1 * 0.90), 2)

    else:
        uzun_direncler = sorted([
            d for d in (fib_tepe, fib_ext_1272, fib_ext_1618)
            if d > max(kontrol_esik_fiyat * 1.04, kapanis + (atr * 3.5))
        ])
        if uzun_direncler:
            hedef_1 = round(min(max(hedef_1, uzun_direncler[0]), kapanis * 1.55), 2)
            ust_uzun = [d for d in uzun_direncler[1:] if d > hedef_1 * 1.05]
            if ust_uzun:
                hedef_2 = round(min(max(hedef_2, ust_uzun[0]), kapanis * 1.90), 2)
        if hedef_2 <= hedef_1:
            hedef_2 = round(hedef_1 + max(atr * 2.5, kapanis * 0.10), 2)

        if kontrol_esik_fiyat >= hedef_1 * 0.92:
            ara_uzun = (
                sma50 if (kapanis < sma50 and sma50 < hedef_1 * 0.88)
                else max(ema21, kapanis)
            )
            kontrol_esik_fiyat = round(min(ara_uzun * 1.01, hedef_1 * 0.85), 2)

    risk = max(kapanis - stop_loss, 0.01)
    odul = max(hedef_1 - kapanis, 0.0)
    rr_oran = round(odul / risk, 2)
    yetersiz_rr = rr_oran < (1.15 if vade == "Günlük Al-Sat" else 1.25)

    gunluk_trend_uygun = bool(
        (vade == "Günlük Al-Sat")
        and (kapanis > ema9)
        and (kapanis > ema21)
        and (kapanis > aktif_vwap)
        and (st_son_yon == 1 or psar_pozitif)
    )

    orta_vade_trend_uygun = bool(
        (vade == "Orta Vade")
        and (kapanis > ema21)
        and (kapanis > sma50)
        and (ema21 >= sma50 * 0.995)
        and (st_son_yon == 1)
        and (adx_son >= 18.0)
        and (cmf_son >= 0.015)
        and (40.0 <= rsi <= 70.0)
        and (haftalik_onay or haftalik_st_pozitif)
    )

    uzun_temel_saglam = bool(
        (fk is None or (0 < fk <= 24.0))
        and (roe is None or roe >= 12.0)
        and (borc_ozsermaye is None or borc_ozsermaye <= 190.0)
    )
    uzun_vade_trend_uygun = bool(
        (vade == "Uzun Vade")
        and (not np.isnan(sma200) and kapanis > sma200)
        and (kapanis > sma50)
        and (kapanis > ichi_ust)
        and (st_son_yon == 1)
        and (cmf_son >= 0.0)
        and (38.0 <= haftalik_rsi <= 70.0)
        and uzun_temel_saglam
    )

    if vade == "Günlük Al-Sat":
        en_yakin_direnc = min([d for d in (piv_r1, swing_tepe, fib_tepe) if d > kapanis], default=hedef_1)
        en_yakin_destek = max([d for d in (ema9, ema21, piv_s1) if d <= kapanis], default=al_alt)
        direnc_tampon_esik = 1.5
    elif vade == "Orta Vade":
        en_yakin_direnc = min([d for d in (fib_tepe, fib_ext_1272, hedef_1) if d > kapanis * 1.015], default=hedef_1)
        en_yakin_destek = max([d for d in (ema21, sma50, fib_618) if d <= kapanis], default=al_alt)
        direnc_tampon_esik = 2.8
    else:
        en_yakin_direnc = min([d for d in (fib_ext_1272, fib_ext_1618, hedef_1) if d > kapanis * 1.04], default=hedef_1)
        uzun_destek_adaylar = [d for d in (sma50, fib_618) if d <= kapanis]
        if not np.isnan(sma200) and sma200 <= kapanis:
            uzun_destek_adaylar.append(sma200)
        en_yakin_destek = max(uzun_destek_adaylar, default=al_alt)
        direnc_tampon_esik = 4.5

    ilk_dirence_uzaklik = ((en_yakin_direnc - kapanis) / kapanis) * 100.0 if kapanis > 0 else 99.0
    ilk_dirence_geldi = bool(
        (vade != "Uzun Vade" and 0 <= ilk_dirence_uzaklik <= direnc_tampon_esik)
        or (vade == "Uzun Vade" and 0 <= ilk_dirence_uzaklik <= 2.0 and not uzun_vade_trend_uygun)
    )

    destege_uzaklik = ((kapanis - en_yakin_destek) / kapanis) * 100.0 if kapanis > 0 else 99.0
    destege_geldi = bool(0 <= destege_uzaklik <= 2.2 and kapanis > stop_loss)

    temel_notlar = []
    if fk is not None and fk > 0:
        if fk <= 10.0:
            temel_notlar.append("şirket çarpanları oldukça ucuz")
        elif fk <= 18.0:
            temel_notlar.append("şirket değeri makul")
        elif fk >= 35.0:
            temel_notlar.append("şirket çarpanları pahalı")
    if pddd is not None and 0 < pddd <= 1.8:
        temel_notlar.append("defter değerine göre iskontolu")
    if roe is not None and roe >= 25.0:
        temel_notlar.append("kârlılığı güçlü")

    if temel_notlar:
        birlesik_temel = ", ".join(temel_notlar)
        birlesik_temel = birlesik_temel[0].upper() + birlesik_temel[1:]
        temel_cumle = f" {birlesik_temel}."
    else:
        temel_cumle = ""

    if cmf_son > 0.05:
        para_cumle = "Güçlü para girişi ve hacim yükselişi destekliyor."
    elif cmf_son >= 0.0:
        para_cumle = "Para akışı pozitif seyrediyor."
    else:
        para_cumle = "Para çıkışı gözlense de diğer trend göstergeleri pozitif."

    if yarin_dikkat_adayi:
        para_cumle += " ✨ ERKEN TİYO: Sıkışma, mum yapısı ve para girişi bir sonraki seans için yükseliş potansiyeline işaret ediyor."

    hacim_yuksek_mi = bool(hacim_x >= 1.40)
    sikisma_yon_asagi = bool(
        (bugun_sikisma or son_3_sikisma)
        and sqz_mom_son < 0
        and cmf_son < 0
        and kapanis < aktif_vwap
    )
    dipte_sikisma_var = bool(
        (bugun_sikisma or son_3_sikisma)
        and rsi < 46
        and ("Pozitif Uyumsuzluk" in uyumsuzluk_durum or cmf_son > 0.01)
    )

    hacim_onayli = bool(hacim_x >= float(ayarlar.get("min_hacim", 0.85)))
# ==================== PARÇA 15 / 26 (KISIM 2A - 1. PARÇA - v26.4 - DİRENCİ KIRAMADI / ZİRVE GEVŞEDİ) ====================
    sikisma_modu_aktif = bool(
        ayarlar.get("sadece_sikisma", False)
        or ayarlar.get("sadece_hacimli_sikisma", False)
    )
    pozisyonda_mi = bool(float(ayarlar.get("kisisel_maliyet", 0.0) or 0.0) > 0)
    guclu_tavan_akisi = bool(
        (vade == "Günlük Al-Sat")
        and getiri >= 4.0
        and hacim_x >= 1.35
        and cmf_son > 0.03
        and kapanis_konum_clv >= 0.78
        and kapanis > iz_suren_stop
    )
    gun_ici_artidan_dondu = bool(
        onceki_kapanis > 0
        and en_yuksek_gun > onceki_kapanis * 1.003
        and zirveden_gevseme_yuzde >= 1.20
    )

    if bolunme_temettu_suphesi:
        karar = "⚠️ BÖLÜNME / TEMETTÜ — BEKLE"
        ozet = (
            f"Fiyatta olağandışı boşluk var, düzeltme tamamlanana kadar "
            f"bekle. {kontrol_esik_fiyat} ₺ seviyesinde tekrar kontrol et."
        )
    elif kapanis < stop_loss or (
        st_son_yon == -1
        and macd_son < sig_son
        and round(getiri, 2) < 0
        and not gunluk_ilk_yukselis
    ):
        if gun_ici_artidan_dondu:
            karar = f"🟡 DİRENCİ KIRAMADI / ZİRVE GEVŞEDİ (-%{zirveden_gevseme_yuzde:.1f}) — BEKLE"
            ozet = (
                f"Hisse gün içinde artı bölgeye çıkıp ({round(en_yuksek_gun, 2)} ₺) "
                f"direnci kıramadan kâr satışıyla (-%{zirveden_gevseme_yuzde:.1f}) geri geldi. "
                f"Yeni alım için {kontrol_esik_fiyat} ₺ üzerine kalıcı yerleşmesini bekle.{temel_cumle}"
            )
        elif hacim_yuksek_mi:
            karar = f"🛑 HACİMLİ AŞAĞI KIRILIM ({hacim_x:.1f}x) — SATILABİLİR"
            ozet = (
                f"Hacimli düşüş ({hacim_x:.1f}x) ile ana destekler kırıldı, "
                f"alıma uygun değil; elinde varsa satılabilir. Yeniden "
                f"değerlendirmek için {kontrol_esik_fiyat} ₺ üzerine "
                f"hacimli çıkışını bekle."
            )
        else:
            karar = f"🛑 AŞAĞI KIRILIM ({hacim_x:.1f}x) — SATILABİLİR"
            ozet = (
                f"Ana destekler aşağı kırıldı (hacim: {hacim_x:.1f}x), "
                f"alıma uygun değil; elinde varsa satılabilir. "
                f"{kontrol_esik_fiyat} ₺ üzerine çıkarsa tekrar kontrol et."
            )
    elif kapanis < iz_suren_stop and round(getiri, 2) < 0 and not gunluk_ilk_yukselis:
        if gun_ici_artidan_dondu:
            karar = f"🟡 DİRENCİ KIRAMADI / ZİRVE GEVŞEDİ (-%{zirveden_gevseme_yuzde:.1f}) — BEKLE"
            ozet = (
                f"Hisse gün içinde yükseldikten sonra direnci aşamayıp zirvesinden "
                f"(-%{zirveden_gevseme_yuzde:.1f}) geri çekildi; yeni alım için "
                f"{kontrol_esik_fiyat} ₺ üzerini bekle.{temel_cumle}"
            )
        elif hacim_yuksek_mi:
            karar = f"🟠 HACİMLİ DESTEK KAYBI ({hacim_x:.1f}x) — SATILABİLİR"
            ozet = (
                f"Hacimli düşüş ({hacim_x:.1f}x) ile kâr koruma desteği "
                f"aşağı kırıldı, alıma uygun değil. Yeniden alım için "
                f"{kontrol_esik_fiyat} ₺ üzerini tekrar kontrol et."
            )
        else:
            karar = "🟠 AŞAĞI KIRILIM UYARISI — SATILABİLİR"
            ozet = (
                f"Fiyat kâr koruma desteğinin altına sarktı, kârı korumak "
                f"için satılabilir. Yeniden alım için {kontrol_esik_fiyat} ₺ "
                f"üzerini tekrar kontrol et."
            )
    elif getiri <= -2.2 and vade != "Uzun Vade":
        if hacim_yuksek_mi:
            karar = f"🛑 HACİMLİ SERT DÜŞÜŞ ({hacim_x:.1f}x) — SATILABİLİR"
            ozet = (
                f"Hacimli satış baskısı ({hacim_x:.1f}x, %{getiri:.2f}) "
                f"başladı, alıma uygun değil; elinde varsa satılabilir. "
                f"Toparlanıp {kontrol_esik_fiyat} ₺ üzerine çıkarsa tekrar "
                f"kontrol et."
            )
        else:
            karar = f"🔴 SERT DÜŞÜŞ (%{getiri:.2f}) — UYGUN DEĞİL"
            ozet = (
                f"Satıcılar çok baskın, düşüş durulmadan uzak dur. "
                f"Toparlanıp {kontrol_esik_fiyat} ₺ üzerine çıkarsa "
                f"tekrar kontrol et."
            )
    elif (vade == "Günlük Al-Sat") and (gap_veya_tavan_riski or getiri >= 8.5 or guclu_tavan_akisi) and not momentum_avcisi:
        if pozisyonda_mi:
            karar = f"🟢 RALLİ / TAVAN AKIŞI (%{getiri:+.2f}) — İZ SÜREN STOPLA TUT"
            ozet = (
                f"Hisse güçlü hacim ({hacim_x:.1f}x) ve alıcı baskısıyla zirveye/tavana yürüyor! "
                f"Erken satma; {iz_suren_stop} ₺ iz süren stop kırılmadığı sürece kârı büyüt."
            )
        else:
            karar = f"🟡 GÜÇLÜ YÜKSELİŞ (%{getiri:+.2f}) — YENİ ALIM BEKLE (ELİNDE VARSA TUT)"
            ozet = (
                f"Dışarıdaysan %{maks_gunluk_esik:.1f} erken giriş sınırını aştığı için tepeden atlama "
                f"({al_alt}-{al_ust} ₺ desteğini bekle). 💡 Elinde hisse varsa SATMA: Hacim ({hacim_x:.1f}x) "
                f"ve momentum güçlü, {iz_suren_stop} ₺ iz süren stop kırılmadıkça tavana kadar tutulabilir."
            )
    elif (gunluk_zirve_bozuldu or gunluk_tepe_gevseme_alim_engel) and not patlama_var and not sikisma_modu_aktif:
        if round(getiri, 2) < 0 and not gun_ici_artidan_dondu:
            karar = f"🔴 ZİRVEDEN SERT DÖNÜŞ (-%{zirveden_gevseme_yuzde:.1f}) — SATILABİLİR"
            ozet = (
                f"Hisse gün içi zirvesinden (-%{zirveden_gevseme_yuzde:.1f}) sert satıcı yiyerek "
                f"eksiye (%{getiri:+.2f}) geçti; alıma uygun değil, elinde varsa kâr/zarar kontrolü yapılabilir. "
                f"Yeniden güç kazanması için {kontrol_esik_fiyat} ₺ üzerini bekle.{temel_cumle}"
            )
        else:
            destek_notu = (
                f"şu an {al_alt}-{al_ust} ₺ destek bandında tutunuyor, tekrar güç kazanması için {round(en_yuksek_gun, 2)} ₺ üzerini bekle."
                if kapanis <= al_ust * 1.003
                else f"tekrar güç kazanması için {round(en_yuksek_gun, 2)} ₺ üzerini veya {al_alt}-{al_ust} ₺ desteğini bekle."
            )
            karar = f"🟡 DİRENCİ KIRAMADI / ZİRVE GEVŞEDİ (-%{zirveden_gevseme_yuzde:.1f}) — BEKLE"
            ozet = (
                f"Hisse gün içinde yükselip direnci kıramadı ve zirvesinden (-%{zirveden_gevseme_yuzde:.1f}) geri "
                f"çekildi, tepeden alma; {destek_notu}{temel_cumle}"
            )
# ==================== PARÇA 15 / 26 (KISIM 2A - 2. PARÇA - GÜNCEL v26.5 - DESTEK/DİRENÇ ÇELİŞKİ GİDERİLDİ) ====================
    elif erken_prim_astimi and not patlama_var and not sikisma_modu_aktif:
        if pozisyonda_mi:
            karar = f"🟢 YÜKSELİŞ SÜRÜYOR (%{getiri:+.2f}) — POZİSYONU TUT"
            ozet = (
                f"Hisse günlük %{getiri:+.2f} primle ivmesini koruyor! "
                f"Maliyetin aşağıda olduğu için erken satma; {iz_suren_stop} ₺ iz süren stop "
                f"veya {hedef_1} ₺ hedefine kadar pozisyonu koru."
            )
        else:
            karar = f"🟡 YUKARI GİTTİ / PRİMLENDİ (%{getiri:+.2f}) — YENİ ALIM BEKLE (ELİNDE VARSA TUT)"
            ozet = (
                f"Dışarıdaysan %{maks_gunluk_esik:.1f} erken giriş sınırını aştığı için tepeden kovalama "
                f"({al_alt}-{al_ust} ₺ desteğini bekle). 💡 Elinde hisse varsa SATMA: Trend pozitif, "
                f"{iz_suren_stop} ₺ iz süren stop korunduğu sürece tavana/hedefe kadar tutulabilir."
            )
    elif (rsi >= 82 or (mfi >= 88 and ilk_dirence_geldi)) and kapanis_konum_clv < 0.72:
        karar = "🔴 DİRENCE DAYANDI / ŞİŞTİ — SATILABİLİR"
        ozet = (
            f"Yükseliş aşırı doygunluğa ulaştı ve zirveden gevşeme başladı, "
            f"elinde varsa kâr alınabilir. Yeni alım için "
            f"{al_alt}-{al_ust} ₺ desteğine çekilmesini bekle."
        )
    elif (
        (vade == "Günlük Al-Sat" and (rsi >= 76 or (willr_son >= -5.0 and rsi >= 72)))
        or (vade == "Orta Vade" and rsi >= 78)
        or (vade == "Uzun Vade" and haftalik_rsi >= 76)
    ) and not ilk_dirence_geldi:
        if vade == "Günlük Al-Sat":
            karar = "🟡 HIZLI TOPARLANDI / ŞİŞTİ — YENİ ALIM BEKLE (ELİNDE VARSA TUT)"
            ozet = (
                f"Gün içi göstergeler aşırı alım bölgesine girdi ancak alıcılar hâlâ güçlü. "
                f"Günlük al-sat için {al_alt}-{al_ust} ₺ desteğini bekle; "
                f"elinde varsa {iz_suren_stop} ₺ iz süren stop ile tutabilirsin."
            )
        elif vade == "Orta Vade":
            karar = "🟡 ORTA VADE HIZLI PRİMLENDİ — DÜZELTME BEKLE"
            ozet = (
                f"Hisse orta vadede hızlı yükselerek aşırı alım bölgesine ulaştı, yeni alım için "
                f"{al_alt}-{al_ust} ₺ (EMA21/SMA50) destek bandına geri çekilmesini bekle. "
                f"Elinde varsa {iz_suren_stop} ₺ stop ile trendi takip edebilirsin."
            )
        else:
            karar = "🟡 UZUN VADE ZİRVE BÖLGESİ — KADEMELİ BİRİKİM BEKLE"
            ozet = (
                f"Haftalık göstergeler aşırı alım sınırına yaklaştı; uzun vadeli toplu alım yerine "
                f"düzeltmelerde {al_alt}-{al_ust} ₺ (SMA50/SMA200) destek bölgesini bekle. "
                f"Elinde varsa {iz_suren_stop} ₺ ana stop korundukça tutulabilir.{temel_cumle}"
            )
    elif (yanlis_kirilim_riski or boga_tuzagi_riski) and al_onay >= 5 and not sikisma_modu_aktif:
        zirve_20_deger = float(df["High"].iloc[-21:-1].max()) if len(df) >= 21 else fib_tepe
        hedef_zirve_referans = eski_zirve_60 if boga_tuzagi_riski else zirve_20_deger
        kontrol_esik_fiyat = round(max(kapanis * 1.01, hedef_zirve_referans * 1.012), 2)
        yarin_dikkat_adayi = False

        if cmf_son >= 0.08 and obv_pozitif:
            para_detay_not = (
                f"Hacim henüz düşük ({hacim_x:.2f}x) ancak güçlü para girişi "
                f"(CMF: {cmf_son:+.2f}) hissenin yavaş yavaş toplandığını gösteriyor"
            )
        elif cmf_son > 0.0:
            para_detay_not = (
                f"Hacim düşük ({hacim_x:.2f}x), para girişi pozitif (CMF: {cmf_son:+.2f}) "
                f"ancak kırılım onayı için hacim artışı şart"
            )
        else:
            para_detay_not = (
                f"Hacim ({hacim_x:.2f}x) ve para girişi (CMF: {cmf_son:+.2f}) yetersiz, "
                f"boğa tuzağı olabilir"
            )
        karar = "🟡 DİRENÇ ZORLANIYOR / TUZAK RİSKİ — BEKLE"
        ozet = (
            f"Fiyat kısa vadeli zirve bölgesini ({round(hedef_zirve_referans, 2)} ₺) deniyor; {para_detay_not}. "
            f"{kontrol_esik_fiyat} ₺ üzerinde hacimli kalıcı olursa veya "
            f"{al_alt}-{al_ust} ₺ desteğine çekilirse tekrar kontrol et."
        )
    elif testere_piyasa_riski and al_onay >= 5 and not patlama_var and not sikisma_modu_aktif:
        karar = "🟡 YATAY SEYİR — BEKLE"
        ozet = (
            f"Hisse yatay bantta sıkışıyor, yön henüz net değil. "
            f"{kontrol_esik_fiyat} ₺ üzerine çıkarsa tekrar kontrol et."
            f"{temel_cumle}"
        )
    elif gunluk_ayrisma_yetersiz and al_onay >= 4 and not sikisma_modu_aktif:
        karar = "🛡️ ENDEKS KALKANI (AYRIŞAMADI) — BEKLE"
        destek_ifade = (
            f"fiyat destek bölgesinde ({al_alt}-{al_ust} ₺) tutunuyor, piyasanın sakinleşmesini bekle."
            if kapanis <= al_ust * 1.003
            else f"piyasa sakinleşene kadar veya {al_alt}-{al_ust} ₺ desteğini bekle."
        )
        ozet = (
            f"BIST100 (%{endeks_degisim:+.2f}) veya sektör endeksi satıcılıyken hisse endeksten "
            f"yeterince pozitif ayrışamadı (Göreli Güç: %{rolatif_guc:+.2f}), "
            f"{destek_ifade}{temel_cumle}"
        )
    elif ilk_dirence_geldi and al_onay >= 6 and not sikisma_modu_aktif:
        if vade == "Günlük Al-Sat":
            if kapanis <= al_ust * 1.003:
                karar = "⚠️ DAR BANTTA SIKIŞTI — BEKLE"
                ozet = (
                    f"Fiyat alttaki {al_alt}-{al_ust} ₺ desteği ile üstteki {round(en_yakin_direnc, 2)} ₺ "
                    f"gün içi direnci arasında dar bir banda sıkıştı. Yön netleşmeden alma; "
                    f"{round(en_yakin_direnc, 2)} ₺ direncinin hacimli kırılmasını bekle.{temel_cumle}"
                )
            else:
                karar = "⚠️ GÜNLÜK DİRENCE GELDİ — BEKLE"
                ozet = (
                    f"Kısa vadeli yükseliş var ama hisse ilk dirence ({round(en_yakin_direnc, 2)} ₺) dayandı, "
                    f"tepeden alma. Günlük al-sat için {round(en_yakin_direnc, 2)} ₺ direncinin kırılmasını "
                    f"ya da {al_alt}-{al_ust} ₺ desteğine gevşemesini bekle.{temel_cumle}"
                )
        elif vade == "Orta Vade":
            karar = "⚠️ ORTA VADE ZİRVE DİRENCİ — KADEMELİ BEKLE"
            ozet = (
                f"Orta vadeli trend pozitif ancak hisse 3 aylık ana direnç bölgesine ({round(en_yakin_direnc, 2)} ₺) yaklaştı. "
                f"Tek seferde alım yerine {round(en_yakin_direnc, 2)} ₺ üzeri haftalık kapanışı veya "
                f"{al_alt}-{al_ust} ₺ (EMA21/SMA50) desteğine geri çekilmeyi bekle.{temel_cumle}"
            )
        else:
            karar = "⚠️ UZUN VADE ANA DİRENÇ BÖLGESİ — KADEMELİ İZLE"
            ozet = (
                f"Uzun vadeli ana direnç ({round(en_yakin_direnc, 2)} ₺) test ediliyor. "
                f"Birikim için düzeltmelerde {al_alt}-{al_ust} ₺ (SMA50/SMA200) destek bandını değerlendir.{temel_cumle}"
            )
    elif gunluk_ilk_yukselis and al_onay >= 5 and (
        not tekil_mod or gun_ici_onay
    ):
        if hacim_yuksek_mi:
            karar = f"🟢 HACİMLİ KIRILIM ({hacim_x:.1f}x) — ALINABİLİR"
            ozet = (
                f"Güçlü hacimli yükseliş ({hacim_x:.1f}x) ve net para girişiyle "
                f"EMA5/EMA9 kırıldı, gecikmesiz erken girişe uygun. {para_cumle}{temel_cumle}"
            )
        else:
            karar = f"🟢 İLK YÜKSELİŞ ({hacim_x:.1f}x) — ALINABİLİR"
            ozet = (
                f"Hisse EMA5, EMA9 ve kısa VWAP üzerinde hacim desteğiyle ({hacim_x:.1f}x) "
                f"erken yükseliş başlattı, alım bölgesinden alınabilir. "
                f"{para_cumle}{temel_cumle}"
            )

# ==================== PARÇA 15 / 26 (KISIM 2B2 - 1. YARI - GÜNCEL v26.5) ====================
    elif st_son_yon == 1 and kapanis > ema21 and cmf_son > 0:
        if vade == "Günlük Al-Sat":
            karar = "🟡 KISA VADE TREND POZİTİF — TUT / DESTEK BEKLE"
            ozet = (
                f"Kısa vadeli yükseliş trendi ve para girişi korunuyor, elinde varsa tutulabilir; "
                f"günlük yeni alım için {al_alt}-{al_ust} ₺ destek bandına geri çekilmesini bekle.{temel_cumle}"
            )
        elif vade == "Orta Vade":
            karar = "🟡 ORTA VADE YÜKSELİŞ SÜRÜYOR — KADEMELİ İZLE"
            ozet = (
                f"Orta vadeli trend (EMA21/SuperTrend) ve para girişi pozitif; mevcut pozisyonlar korunabilir. "
                f"Yeni alım için {al_alt}-{al_ust} ₺ destek bölgesine gevşemeyi bekle.{temel_cumle}"
            )
        else:
            karar = "🟡 UZUN VADE ANA TREND POZİTİF — DÜZELTMEDE BİRİKTİR"
            ozet = (
                f"Uzun vadeli ana yükseliş trendi ve para akışı güçlü; elinde varsa {iz_suren_stop} ₺ stop ile tutulabilir. "
                f"Yeni uzun vadeli birikim için {al_alt}-{al_ust} ₺ ana destek bölgesini bekle.{temel_cumle}"
            )
    elif (kapanis > ema9 and kapanis > ema21 and psar_pozitif) and (
        mum_formasyon != "Standart" or al_onay >= 4
    ):
        if hacim_x >= 1.20:
            karar = f"🟡 SEANS ONAYI BEKLENİYOR ({hacim_x:.1f}x) — BEKLE"
            ozet = (
                f"Günlük görünüm ve hacim ({hacim_x:.1f}x) güçlü ancak 1 saatlik "
                f"seans içi ortalamalar henüz tam onay vermedi. {kontrol_esik_fiyat} ₺ "
                f"üzerinde kalıcı olursa tekrar kontrol et.{temel_cumle}"
            )
        else:
            karar = f"🟡 HACİM ZAYIF ({hacim_x:.1f}x) — BEKLE"
            if cmf_son >= 0.03:
                hacim_yorum = (
                    f"Yukarı dönüş sinyali ve para girişi pozitif ancak işlem hacmi "
                    f"henüz düşük ({hacim_x:.1f}x), acele etme."
                )
            else:
                hacim_yorum = (
                    f"Yukarı dönüş sinyali belirdi ama hacim ve para girişi henüz "
                    f"zayıf ({hacim_x:.1f}x), bekle."
                )
            ozet = (
                f"{hacim_yorum} {kontrol_esik_fiyat} ₺ üzerinde hacimli kapanış "
                f"olursa tekrar kontrol et.{temel_cumle}"
            )
    elif (getiri >= 0.0 and kapanis > stop_loss) or (
        kapanis > stop_loss * 1.015 and getiri > -1.0 and rsi >= 40.0
    ):
        karar = f"🟡 DESTEKTE / ORTALAMA ALTI ({hacim_x:.1f}x) — BEKLE"
        ozet = (
            f"Fiyat {stop_loss} ₺ ana stop üzerinde tutunuyor (%{getiri:+.2f}) ancak "
            f"kısa vadeli ortalamalar henüz geçilmedi. Alım onayı için "
            f"{kontrol_esik_fiyat} ₺ üzerine çıkmasını bekle.{temel_cumle}"
        )
    else:
        if getiri > 0.5:
            karar = f"🟡 TEPKİ YÜKSELİŞİ ({hacim_x:.1f}x) — BEKLE"
            ozet = (
                f"Gün içi tepki yükselişi (%{getiri:+.2f}, hacim: "
                f"{hacim_x:.1f}x) görülse de ana düşüş trendi henüz "
                f"kırılmadı, acele etme. Hisse {kontrol_esik_fiyat} ₺ "
                f"üzerine çıkarsa tekrar kontrol et.{temel_cumle}"
            )
        else:
            karar = f"🔴 AŞAĞI YÖNLÜ ({hacim_x:.1f}x) — UYGUN DEĞİL"
            ozet = (
                f"Yükseliş onayı yok ve satıcılar baskın (hacim: "
                f"{hacim_x:.1f}x), şu an alıma uygun değil. Hisse "
                f"{kontrol_esik_fiyat} ₺ üzerine çıkarsa tekrar kontrol et."
                f"{temel_cumle}"
            )
# ==================== PARÇA 15 / 26 (KISIM 2B2 - 2. YARI - GÜNCEL v26.5) ====================
    if (
        "SATILABİLİR" in karar
        or "AŞAĞI KIRILIM" in karar
        or "DESTEK KAYBI" in karar
        or "SERT DÜŞÜŞ" in karar
        or "AŞAĞI PATLAMA" in karar
    ):
        karar = f"🔴 YARIN DİKKAT (Düşüş Riski) | {karar}"
        if "YARIN DİKKAT" not in ozet:
            ozet += " | 🔴 YARIN DİKKAT: Satış baskısı ve destek kırılımı nedeniyle yarın da düşüş riski sürüyor."
    elif (
        yarin_dikkat_adayi
        and "SATILABİLİR" not in karar
        and "UYGUN DEĞİL" not in karar
        and "ERKEN KIRILIM GEÇTİ" not in karar
    ):
        if "ŞİŞTİ" in karar or "HIZLI YÜKSELDİ" in karar:
            karar = f"🟢 ERKEN TİYO (Destekten İzle) | {karar}"
            if "ERKEN TİYO" not in ozet:
                ozet += " | 🟢 ERKEN TİYO: Yükseliş ivmesi güçlü ancak kısa vadede gerildiği için destek bölgesinden kademeli izle."
        else:
            karar = f"🟢 YARIN DİKKAT (Erken Tiyo) | {karar}"
            if "ERKEN TİYO" not in ozet:
                ozet += " | 🟢 ERKEN TİYO: Sıkışma, mum yapısı ve para girişi bir sonraki seans için yükseliş potansiyeline işaret ediyor."

    alim_uygun_degil_etiketleri = (
        "BÖLÜNME", "AŞAĞI KIRILIM", "AŞAĞI YÖNLÜ", "ANA TREND AŞAĞI",
        "DESTEK KAYBI", "SATILABİLİR", "UYGUN DEĞİL", "AŞAĞI PATLAMA"
    )
    bekleme_etiketleri = (
        "BEKLE", "DİRENCE GELDİ", "DAR BANTTA SIKIŞTI", "DİPTEN DÖNÜŞ", "HIZLI TOPARLANDI",
        "DİRENÇ ZORLANIYOR", "YÖNÜ NET DEĞİL", "HACİM BEKLENİYOR",
        "YUKARI DÖNÜŞ ADAYI", "HACİM ZAYIF", "SEANS ONAYI BEKLENİYOR",
        "KADEMELİ İZLE", "DÜZELTMEDE BİRİKTİR", "HIZLI PRİMLENDİ", "ZİRVE BÖLGESİ"
    )

    etkin_sikisma_lot_esik = max(1.20, float(ayarlar.get("min_hacim", 0.85)))
    hacimli_sikisma_hazir = bool("YUKARI PATLAMA BEKLİYOR" in karar and hacim_x >= etkin_sikisma_lot_esik)

    if any(etk in karar for etk in alim_uygun_degil_etiketleri):
        onerilen_lot = 0
        al_bolgesi_metin = f"Tekrar Kontrol: {kontrol_esik_fiyat} ₺ Üstü"
        satis_plani_metin = (
            f"📤 Satış/Çıkış Planı: Elinde varsa kademeli azalt | "
            f"Yeni alım için {kontrol_esik_fiyat} ₺ üstünü bekle"
        )
    elif hacimli_sikisma_hazir:
        al_bolgesi_metin = f"{al_alt} - {al_ust}"
        if onerilen_lot <= 0 and kapanis > stop_loss and kapanis > 0:
            onerilen_lot = max(1, int(np.floor(risk_tutari_tl / risk)))
        if onerilen_lot >= 2:
            alim_l1 = onerilen_lot // 2
            alim_l2 = onerilen_lot - alim_l1
            satis_plani_metin = (
                f"🔥 Öncü Sıkışma Planı — 1. Kademe: {al_ust}₺ ({alim_l1} Lot) | "
                f"Kırılım ({kontrol_esik_fiyat}₺): {alim_l2} Lot"
            )
        elif onerilen_lot == 1:
            satis_plani_metin = (
                f"🔥 Öncü Sıkışma Planı — {al_alt} - {al_ust}₺ veya {kontrol_esik_fiyat}₺ üstü (1 Lot)"
            )
    elif any(b_etk in karar for b_etk in bekleme_etiketleri):
        onerilen_lot = 0
        al_bolgesi_metin = f"{al_alt} - {al_ust}"
        if "DESTEKTE / ORTALAMA ALTI" in karar:
            satis_plani_metin = (
                f"⏳ Şu An Alım Yok — Fiyat destek üzerinde tutunuyor, "
                f"onay için {kontrol_esik_fiyat} ₺ üzerini bekle"
            )
        elif "DAR BANTTA SIKIŞTI" in karar:
            satis_plani_metin = (
                f"⏳ Şu An Alım Yok — Destek ({al_alt} - {al_ust} ₺) ile direnç "
                f"({round(en_yakin_direnc, 2)} ₺) arasında sıkıştı, kırılım bekle"
            )
        elif kapanis <= al_ust * 1.003:
            satis_plani_metin = (
                f"⏳ Şu An Alım Yok — Fiyat destek bölgesinde ({al_alt} - {al_ust} ₺), "
                f"hacimli yükseliş onayı bekle"
            )
        elif (
            "TEPKİ YÜKSELİŞİ" in karar
            or "YATAY SEYİR" in karar
            or "DİPTEN DÖNÜŞ" in karar
            or "DİRENÇ ZORLANIYOR" in karar
            or "YÖNÜ NET DEĞİL" in karar
            or "HACİM BEKLENİYOR" in karar
            or "HACİM ZAYIF" in karar
            or "SEANS ONAYI BEKLENİYOR" in karar
            or "YUKARI DÖNÜŞ ADAYI" in karar
        ):
            satis_plani_metin = (
                f"⏳ Şu An Alım Yok — {kontrol_esik_fiyat} ₺ üzerine çıkmasını "
                f"veya {al_alt} - {al_ust} ₺ desteğini bekle"
            )
        else:
            satis_plani_metin = (
                f"⏳ Şu An Alım Yok — {al_alt} - {al_ust} ₺ desteğine "
                f"gevşemesini bekle"
            )
    else:
        al_bolgesi_metin = f"{al_alt} - {al_ust}"
        if onerilen_lot >= 2:
            alim_l1 = onerilen_lot // 2
            alim_l2 = onerilen_lot - alim_l1
            satis_plani_metin = (
                f"📥 1. Kademe: {al_ust}₺ ({alim_l1} Lot) | "
                f"2. Kademe: {al_alt}₺ ({alim_l2} Lot)"
            )
        elif onerilen_lot == 1:
            satis_plani_metin = (
                f"📥 Tek Kademe: {al_alt} - {al_ust}₺ aralığından 1 Lot"
            )

    if kapanis < iz_suren_stop:
        iz_suren_stop_metin = f"Kırıldı ({iz_suren_stop} ₺)"
    else:
        iz_suren_stop_metin = f"{iz_suren_stop} ₺"

    if vbts_tedbir_suphesi:
        ozet += (
            " | 🚨 Dikkat: Son günlerde sert hareketler var, "
            "tedbir riski olabilir."
        )

    if (
        vade == "Günlük Al-Sat"
        and "BEKLE" in karar
        and haftalik_onay
        and kapanis > sma200
    ):
        ozet += " | 💡 Not: Uzun vadeli görünüm pozitif."

    if "Negatif Uyumsuzluk" in uyumsuzluk_durum:
        ozet += " | ⚠️ Uyarı: Fiyat yükselirken güç azalıyor, dikkatli ol."
    elif (
        "Pozitif Uyumsuzluk" in uyumsuzluk_durum
        and "SATILABİLİR" not in karar
        and "UYGUN DEĞİL" not in karar
        and "AŞAĞI KIRILIM" not in karar
    ):
        ozet += " | ✨ Destek: Dipten yukarı dönüş işareti var."

    saf_sikisma_modu = bool(
        ayarlar.get("sadece_sikisma", False)
        or ayarlar.get("sadece_hacimli_sikisma", False)
    )
    sikisma_veya_patlama_aktif = bool(
        saf_sikisma_modu or ayarlar.get("sadece_patlama", False)
    )

    if filtre_uygula and not ayarlar.get("piyasa_rontgeni", False):
        if saf_sikisma_modu:
            if (
                "SATILABİLİR" in karar
                or "Düşüş Riski" in karar
                or "UYGUN DEĞİL" in karar
                or "AŞAĞI PATLAMA" in karar
                or "YÖNÜ NET DEĞİL" in karar
            ):
                return None, None
            if "SIKIŞTI" not in karar and "PATLAMA" not in karar and not patlama_var:
                return None, None

        olumsuz_etiketler = (
            "BÖLÜNME",
            "AŞAĞI KIRILIM",
            "AŞAĞI YÖNLÜ",
            "ANA TREND AŞAĞI",
            "DESTEK KAYBI",
            "SATILABİLİR",
            "UYGUN DEĞİL",
            "ÇOK HIZLI YÜKSELDİ",
            "HACİM ZAYIF",
            "AŞAĞI PATLAMA"
        )
        if not sikisma_veya_patlama_aktif:
            if any(etiket in karar for etiket in olumsuz_etiketler):
                return None, None
# ==================== PARÇA 16 / 26 (KISIM A - v25.0 - SESSİZ MAL TOPLAMA RVOL & 5 GRUPLU SKOR) ====================
    son3_ort_h = float(df.get("Volume").iloc[:-1].tail(3).mean()) if len(df) >= 5 else ort_h20
    rvol_3g = round(son3_ort_h / ort_h20, 2) if ort_h20 > 0 else 1.0
    sessiz_mal_toplama = bool(
        (rvol_3g >= 1.25)
        and (cmf_son >= 0.03)
        and obv_pozitif
        and (-1.0 <= getiri_5g <= 7.5)
        and (kapanis >= ema21 * 0.99)
    )

    trend_puani = 0
    if st_son_yon == 1:
        trend_puani += 8
    if kapanis > aktif_vwap:
        trend_puani += 6
    if kapanis > ichi_ust:
        trend_puani += 5
    if psar_pozitif:
        trend_puani += 3
    if haftalik_onay:
        trend_puani += 3
    trend_puani = min(trend_puani, 25)

    para_hacim_puani = 0
    if cmf_son >= 0.06:
        para_hacim_puani += 10
    elif cmf_son > 0.01:
        para_hacim_puani += 5
    if obv_pozitif:
        para_hacim_puani += 6
    if hacim_x >= 1.50:
        para_hacim_puani += 9
    elif hacim_x >= 1.15:
        para_hacim_puani += 5
    if sessiz_mal_toplama:
        para_hacim_puani += 3
    para_hacim_puani = min(para_hacim_puani, 25)

    momentum_puani = 0
    if 45 <= rsi <= 68:
        momentum_puani += 7
    elif 40 <= rsi <= 72:
        momentum_puani += 4
    if macd_son > sig_son:
        momentum_puani += 6
    if adx_son >= 22:
        momentum_puani += 7
    elif adx_son >= 18:
        momentum_puani += 4
    momentum_puani = min(momentum_puani, 20)

    yapi_puani = 0
    if direnc_mesafe_yuzde >= 4.5:
        yapi_puani += 6
    elif direnc_mesafe_yuzde >= 2.0:
        yapi_puani += 3
    if patlama_var or bugun_sikisma or son_3_sikisma:
        yapi_puani += 6
    if "Pozitif Uyumsuzluk" in uyumsuzluk_durum:
        yapi_puani += 4
    elif "Negatif Uyumsuzluk" in uyumsuzluk_durum:
        yapi_puani -= 6
    if fk is not None and 0 < fk <= 15.0:
        yapi_puani += 2
    if roe is not None and roe >= 25.0:
        yapi_puani += 2
    yapi_puani = int(np.clip(yapi_puani, 0, 20))

    piyasa_puani = 5
    if rolatif_guc >= 1.0:
        piyasa_puani += 3
    elif rolatif_guc < -0.5:
        piyasa_puani -= 2
    if sektor_rolatif_guc is not None:
        if sektor_rolatif_guc >= 0.8:
            piyasa_puani += 2
        elif sektor_rolatif_guc < -0.8:
            piyasa_puani -= 2
    piyasa_puani = int(np.clip(piyasa_puani, 0, 10))

    skor = trend_puani + para_hacim_puani + momentum_puani + yapi_puani + piyasa_puani

    if sessiz_mal_toplama:
        ozet += f" | 🏦 Sessiz Mal Toplama (3G Hacim: {rvol_3g:.2f}x, Para Girişi Pozitif)"

    kap_skor_etki = 0
    kap_not = ""
    if tekil_mod:
        kap_skor_etki, kap_not, _ = kap_haber_analiz_et(temiz, getiri)
        skor = max(skor + kap_skor_etki, 0)
        if kap_not:
            ozet += f" | {kap_not}"
        if halka_arz_uyari_notu:
            ozet += f" | {halka_arz_uyari_notu}"

    if kaynak_uyumsuzluk_riski:
        skor = max(skor - 12, 0)
        guven_puani = max(0, guven_puani - 15)
        ozet += " | ⚠️ Uyarı: Veri kaynakları arasında fiyat farkı gözlendi."

    if endeks_degisim <= -2.5:
        skor = max(skor - 12, 0)
    elif endeks_degisim <= -1.5:
        skor = max(skor - 6, 0)

    nihai_skor = int(np.clip(skor, 0, 100))

    rr_puan = min(rr_oran / 2.5, 1.0) * 100.0
    if hizli_tarama:
        kalite_endeksi = int(
            round((nihai_skor * 0.70) + (rr_puan * 0.30))
        )
    else:
        kalite_endeksi = int(
            round((nihai_skor * 0.45) + (guven_puani * 0.35) + (rr_puan * 0.20))
        )
    if endeks_degisim <= -2.5:
        kalite_endeksi = max(0, kalite_endeksi - 8)
    elif endeks_degisim <= -1.5:
        kalite_endeksi = max(0, kalite_endeksi - 5)

    h_etiket = (
        "✅" if haftalik_onay else ("⚠️" if haftalik_veri_var else "❓")
    )
    if vade == "Günlük Al-Sat":
        if tekil_mod:
            e_1s = "✅" if onay_1h else ("⏳" if veri_1h_var else "❓")
            e_15d = "✅" if onay_15m else ("⏳" if veri_15m_var else "❓")
            mtf_ozet = f"1S:{e_1s} | 15D:{e_15d} | 1H:{h_etiket}"
        else:
            mtf_ozet = f"1G:✅ | 1H:{h_etiket} | ⏳ Ön Eleme"
    else:
        mtf_ozet = f"1G:✅ | 1H:{h_etiket}"

    sektor_gucu_metin = (
        f"{sektor_kodu}: {sektor_rolatif_guc:+.2f}%"
        if sektor_rolatif_guc is not None
        else f"{sektor_kodu}: Veri Yok (puan katkısı yok)"
    )
# ==================== PARÇA 16 / 26 (KISIM B - GÜNCEL v26.0 - HACİM ORANI TUTARLI) ====================
    sonuc_dict = {
        "Hisse": temiz,
        "Karar / Sinyal": karar,
        "Güncel Fiyat": round(kapanis, 2),
        "Önceki Fiyat": round(onceki_kapanis, 2),
        "Günlük (%)": round(getiri, 2),
        "Kalite Endeksi": kalite_endeksi,
        "Skor": nihai_skor,
        "Güven Puanı": guven_puani,
        "Önerilen Lot": onerilen_lot,
        "Kademeli Satış Planı": satis_plani_metin,
        "Al Bölgesi": al_bolgesi_metin,
        "Stop-Loss": stop_loss,
        "İz Süren Stop": iz_suren_stop,
        "İz Süren Stop Metin": iz_suren_stop_metin,
        "Hedef 1": hedef_1,
        "Hedef 2": hedef_2,
        "Risk/Ödül": f"1 : {rr_oran}",
        "Zaman Dilimi Onay": mtf_ozet,
        "Sektör Gücü (%)": sektor_gucu_metin,
        "Uyumsuzluk": uyumsuzluk_durum,
        "Mum Formasyonu": mum_formasyon,
        "Sıkışma / Patlama": sikisma_etiket,
        "Bilanço Durumu": bilanco_durum,
        "Geçmiş Başarı": karne_ozet,
        "Ort. Sinyal Getiri (%)": gecmis_getiri,
        "F/K": fk,
        "PD/DD": pddd,
        "ROE (%)": roe,
        "Borç/Özsermaye (%)": borc_ozsermaye,
        "Rölatif Güç (%)": round(rolatif_guc, 2),
        "Oynaklık (%)": round(oynaklik_yuzde, 2),
        "Trend Gücü (ADX)": round(adx_son, 1),
        "Choppiness (CHOP)": round(chop_son, 1),
        "Williams %R": round(willr_son, 1),
        "Aroon (Up/Down)": f"{aroon_up:.0f} / {aroon_down:.0f}",
        "CMF Para Girişi": round(cmf_son, 2),
        "3G Hacim İvmesi": rvol_3g,
        "Robot Özeti": ozet
    }
    kontrol = kontrol_zekasi_degerlendir(df, sonuc_dict, vade=vade)
    kontrol["Hacim Oranı"] = round(hacim_x, 2)
    sonuc_dict.update(kontrol)

    def _temkinli_metin_donustur(metin):
        return (
            str(metin)
            .replace("gecikmesiz erken girişe uygun", "kademeli ve temkinli izlemeye uygun")
            .replace("erken girişe uygun", "kademeli ve temkinli izlemeye uygun")
            .replace("alınabilir", "kademeli izlenebilir")
            .replace("alıma uygun", "kademeli izlemeye uygun")
        )

    uzun_vade_bilanco_zayif = bool(
        vade == "Uzun Vade"
        and (
            (roe is not None and roe < 10.0)
            or (borc_ozsermaye is not None and borc_ozsermaye > 220.0)
        )
    )

    sikisma_veya_patlama_aktif_s = bool(
        ayarlar.get("sadece_sikisma", False)
        or ayarlar.get("sadece_hacimli_sikisma", False)
        or ayarlar.get("sadece_patlama", False)
    )
    dusuk_hacim_uyari = bool(hacim_x < 0.85 and not sikisma_veya_patlama_aktif_s)
    dusuk_kalite_uyari = bool(sonuc_dict["Kalite Endeksi"] < 46 and not sikisma_veya_patlama_aktif_s)

    if (
        kontrol["Kontrol Zekası Puanı"] < 45
        or vbts_tedbir_suphesi
        or kaynak_uyumsuzluk_riski
        or cmf_son < 0.0
        or kap_skor_etki < 0
        or dusuk_hacim_uyari
        or dusuk_kalite_uyari
        or uzun_vade_bilanco_zayif
    ):
        if kontrol["Kontrol Zekası Puanı"] < 40 or kap_skor_etki < 0:
            sonuc_dict["Kalite Endeksi"] = max(
                0, int(sonuc_dict["Kalite Endeksi"] * 0.90)
            )
        if (
            (
                "ALINABİLİR" in str(sonuc_dict["Karar / Sinyal"])
                or "DİREKT AL" in str(sonuc_dict["Karar / Sinyal"])
                or "GÜÇLÜ AL" in str(sonuc_dict["Karar / Sinyal"])
            )
            and "SATILABİLİR" not in str(sonuc_dict["Karar / Sinyal"])
        ):
            if kap_skor_etki < 0:
                neden_etiket = "KAP Riskli Haber"
            elif kaynak_uyumsuzluk_riski:
                neden_etiket = "Veri Tutarsızlığı"
            elif vbts_tedbir_suphesi:
                neden_etiket = "Tedbir / Oynaklık"
            elif uzun_vade_bilanco_zayif:
                neden_etiket = "Bilanço / Borç Sınırı"
            elif cmf_son < 0.0:
                neden_etiket = "Para Girişi Zayıf"
            elif dusuk_hacim_uyari:
                neden_etiket = f"Hacim {hacim_x:.1f}x < 0.85x"
            elif dusuk_kalite_uyari:
                neden_etiket = f"Kalite {sonuc_dict['Kalite Endeksi']}/46"
            else:
                neden_etiket = "Kontrol Zekâsı"

            sonuc_dict["Karar / Sinyal"] = f"🟡 TEMKİNLİ AL ({neden_etiket})"
            sonuc_dict["Robot Özeti"] = (
                _temkinli_metin_donustur(sonuc_dict["Robot Özeti"])
                + " | 🛡️ Kalite ve likidite barajı nedeniyle "
                "temkinli sınıfa alındı."
            )

    if (
        "Negatif Uyumsuzluk" in uyumsuzluk_durum
        and (
            "ALINABİLİR" in str(sonuc_dict["Karar / Sinyal"])
            or "DİREKT AL" in str(sonuc_dict["Karar / Sinyal"])
            or "GÜÇLÜ AL" in str(sonuc_dict["Karar / Sinyal"])
        )
        and "SATILABİLİR" not in str(sonuc_dict["Karar / Sinyal"])
    ):
        sonuc_dict["Karar / Sinyal"] = "🟡 TEMKİNLİ AL (Negatif Uyumsuzluk)"
        sonuc_dict["Robot Özeti"] = _temkinli_metin_donustur(
            sonuc_dict["Robot Özeti"]
        )

    if (
        "TEMKİNLİ" in str(sonuc_dict["Karar / Sinyal"])
        and int(sonuc_dict.get("Önerilen Lot") or 0) >= 2
    ):
        yarim_lot = max(1, int(sonuc_dict["Önerilen Lot"]) // 2)
        sonuc_dict["Önerilen Lot"] = yarim_lot
        if yarim_lot >= 2:
            al1 = yarim_lot // 2
            al2 = yarim_lot - al1
            sonuc_dict["Kademeli Satış Planı"] = (
                f"Temkinli (%50 Lot) — 📥 1. Kademe: {al_ust}₺ ({al1} Lot) | "
                f"2. Kademe: {al_alt}₺ ({al2} Lot)"
            )
        else:
            sonuc_dict["Kademeli Satış Planı"] = (
                f"Temkinli (%50 Lot) — 📥 Tek Kademe: {al_alt} - {al_ust}₺ (1 Lot)"
            )

    return sonuc_dict, df
# ==================== PARÇA 17 / 26 (1. YARI - GÜNCEL v26.8 - DİKEY/YATAY ARTILI KILAVUZ & HOVER) ====================
def grafik_ciz(sembol, df, satir_bilgi, sira_no, haftalik_mod=False):
    if df is None or df.empty:
        return go.Figure()

    df_islem = df.copy()
    if "ST" not in df_islem.columns:
        st_d, _ = hesapla_supertrend(df_islem["High"], df_islem["Low"], df_islem["Close"])
        df_islem["ST"] = st_d
    if "PSAR" not in df_islem.columns:
        df_islem["PSAR"] = hesapla_psar(df_islem["High"], df_islem["Low"], df_islem["Close"])
    if "EMA21" not in df_islem.columns:
        df_islem["EMA21"] = df_islem["Close"].ewm(span=21, adjust=False).mean()
    if "SMA50" not in df_islem.columns:
        df_islem["SMA50"] = df_islem["Close"].rolling(window=50).mean()
    if "SMA200" not in df_islem.columns:
        df_islem["SMA200"] = df_islem["Close"].rolling(window=200).mean()

    if haftalik_mod and len(df_islem) >= 35:
        df_plot = haftalik_mumlara_donustur(df_islem).tail(60).copy()
        st_h, _ = hesapla_supertrend(
            df_plot["High"], df_plot["Low"], df_plot["Close"],
            periyot=10, carpan=2.2
        )
        df_plot["ST"] = st_h
        df_plot["PSAR"] = hesapla_psar(df_plot["High"], df_plot["Low"], df_plot["Close"])
        df_plot["EMA21"] = df_plot["Close"].ewm(span=21, adjust=False).mean()
        df_plot["SMA50"] = df_plot["Close"].rolling(window=50).mean()
        df_plot["SMA200"] = np.nan
        periyot_etiket = "Haftalık (1W)"
    else:
        df_plot = df_islem.tail(60).copy()
        periyot_etiket = "Günlük (1G)"

    son_60 = df_plot
    tarih_etiket = (
        son_60.index.strftime("%d.%m.%Y")
        if isinstance(son_60.index, pd.DatetimeIndex)
        else son_60.index.astype(str)
    )

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.75, 0.25]
    )

    fig.add_trace(
        go.Candlestick(
            x=tarih_etiket,
            open=son_60["Open"],
            high=son_60["High"],
            low=son_60["Low"],
            close=son_60["Close"],
            name="Fiyat (₺)",
            increasing_line_color="#00e676",
            decreasing_line_color="#ff5252"
        ),
        row=1, col=1
    )

    if "ST" in son_60.columns:
        fig.add_trace(
            go.Scatter(
                x=tarih_etiket,
                y=son_60["ST"],
                mode="lines",
                name="SuperTrend",
                line=dict(color="#00e5ff", width=1.6),
                hovertemplate="SuperTrend: %{y:.2f} ₺<extra></extra>"
            ),
            row=1, col=1
        )

    if "EMA21" in son_60.columns:
        fig.add_trace(
            go.Scatter(
                x=tarih_etiket,
                y=son_60["EMA21"],
                mode="lines",
                name="EMA 21",
                line=dict(color="#69f0ae", width=1.3, dash="dot"),
                hovertemplate="EMA 21: %{y:.2f} ₺<extra></extra>"
            ),
            row=1, col=1
        )

    if not haftalik_mod and "IZ_STOP" in son_60.columns:
        iz_son_deger = satir_bilgi.get("İz Süren Stop")
        fig.add_trace(
            go.Scatter(
                x=tarih_etiket,
                y=son_60["IZ_STOP"],
                mode="lines",
                name=f"İz Süren ({iz_son_deger}₺)",
                line=dict(color="#e040fb", width=1.5, dash="dashdot"),
                hovertemplate="İz Süren Stop: %{y:.2f} ₺<extra></extra>"
            ),
            row=1, col=1
        )

    if "PSAR" in son_60.columns:
        fig.add_trace(
            go.Scatter(
                x=tarih_etiket,
                y=son_60["PSAR"],
                mode="markers",
                name="PSAR",
                marker=dict(color="#ffd740", size=5),
                hovertemplate="PSAR: %{y:.2f} ₺<extra></extra>"
            ),
            row=1, col=1
        )

    if "SMA50" in son_60.columns:
        fig.add_trace(
            go.Scatter(
                x=tarih_etiket,
                y=son_60["SMA50"],
                mode="lines",
                name="SMA 50",
                line=dict(color="#ffab00", width=1.3),
                hovertemplate="SMA 50: %{y:.2f} ₺<extra></extra>"
            ),
            row=1, col=1
        )

    if not haftalik_mod and "SMA200" in son_60.columns:
        fig.add_trace(
            go.Scatter(
                x=tarih_etiket,
                y=son_60["SMA200"],
                mode="lines",
                name="SMA 200",
                line=dict(color="#ff5252", width=1.3),
                hovertemplate="SMA 200: %{y:.2f} ₺<extra></extra>"
            ),
            row=1, col=1
        )

    h1 = satir_bilgi.get("Hedef 1")
    h2 = satir_bilgi.get("Hedef 2")
    sl = satir_bilgi.get("Stop-Loss")

    if h1 is not None:
        fig.add_hline(
            y=h1, line_dash="dash", line_color="#69f0ae",
            annotation_text=f"Hedef 1: {h1} ₺",
            annotation_position="top right",
            annotation_font=dict(size=12, color="#69f0ae"),
            row=1, col=1
        )
    if h2 is not None:
        fig.add_hline(
            y=h2, line_dash="dash", line_color="#00b0ff",
            annotation_text=f"Hedef 2: {h2} ₺",
            annotation_position="top right",
            annotation_font=dict(size=12, color="#00b0ff"),
            row=1, col=1
        )
    if sl is not None:
        fig.add_hline(
            y=sl, line_dash="dot", line_color="#ff9800",
            annotation_text=f"Stop: {sl} ₺",
            annotation_position="bottom right",
            annotation_font=dict(size=12, color="#ff9800"),
            row=1, col=1
        )
# ==================== PARÇA 17 / 26 (2. YARI - GÜNCEL v26.9 - PARMAKLA AKICI HASSAS TAKİP) ====================
    hacim_renkler = [
        "#00e676" if c >= o else "#ff5252"
        for c, o in zip(son_60["Close"], son_60["Open"])
    ]
    fig.add_trace(
        go.Bar(
            x=tarih_etiket,
            y=son_60["Volume"],
            name="Hacim",
            marker_color=hacim_renkler,
            opacity=0.85,
            hovertemplate="Hacim: %{y:,.0f}<extra></extra>"
        ),
        row=2, col=1
    )

    hisse_adi = satir_bilgi.get("Hisse")
    sinyal_adi = pc_simge_duzelt(str(satir_bilgi.get("Karar / Sinyal") or ""))
    kalite_deger = satir_bilgi.get("Kalite Endeksi", "-")
    skor_deger = satir_bilgi.get("Skor")
    guven_deger = satir_bilgi.get("Güven Puanı", "-")
    sp_durum = pc_simge_duzelt(str(satir_bilgi.get("Sıkışma / Patlama") or ""))
    ek_etiket = f" | {sp_durum}" if sp_durum and sp_durum != "Normal" else ""

    fig.update_layout(
        title=dict(
            text=(
                f"<b>#{sira_no} - {hisse_adi} [{periyot_etiket}]</b><br>"
                f"<span style='font-size:12px;color:#e2e8f0;'>{sinyal_adi}</span><br>"
                f"<span style='font-size:11px;color:#cbd5e0;'>Kalite: {kalite_deger}/100 | "
                f"Skor: {skor_deger} | Güven: {guven_deger}{ek_etiket}</span>"
            ),
            y=0.95,
            x=0.02,
            xanchor="left",
            font=dict(color="#ffffff", size=15)
        ),
        font=dict(color="#ffffff", size=12),
        paper_bgcolor="#121212",
        plot_bgcolor="#1a1d24",
        height=680,
        dragmode=False,
        hovermode="x unified",
        hoverdistance=-1,
        spikedistance=-1,
        hoverlabel=dict(
            bgcolor="rgba(15, 23, 42, 0.94)",
            bordercolor="#38bdf8",
            font=dict(color="#ffffff", size=12, family="Segoe UI, sans-serif")
        ),
        xaxis_rangeslider_visible=False,
        margin=dict(l=48, r=16, t=115, b=115),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.15,
            xanchor="left",
            x=0,
            bgcolor="rgba(18,18,18,0.85)",
            font=dict(color="#ffffff", size=11)
        )
    )
    fig.update_yaxes(
        title_text="Fiyat (₺)",
        row=1, col=1,
        gridcolor="#2d3748",
        zerolinecolor="#2d3748",
        color="#ffffff",
        title_font=dict(color="#ffffff", size=12),
        tickfont=dict(color="#ffffff", size=11),
        showspikes=True,
        spikemode="across",
        spikesnap="data",
        spikecolor="#38bdf8",
        spikethickness=1,
        spikedash="dot"
    )
    fig.update_yaxes(
        title_text="Hacim",
        row=2, col=1,
        gridcolor="#2d3748",
        zerolinecolor="#2d3748",
        color="#ffffff",
        title_font=dict(color="#ffffff", size=12),
        tickfont=dict(color="#ffffff", size=11),
        showspikes=True,
        spikemode="across",
        spikesnap="data",
        spikecolor="#38bdf8",
        spikethickness=1,
        spikedash="dot"
    )
    fig.update_xaxes(
        type="category",
        nticks=6,
        gridcolor="#2d3748",
        linecolor="#4a5568",
        color="#ffffff",
        tickfont=dict(color="#ffffff", size=11),
        showspikes=True,
        spikemode="across",
        spikesnap="data",
        spikecolor="#38bdf8",
        spikethickness=1,
        spikedash="dot",
        range=[-0.5, len(son_60) + 2.5]
    )
    return fig


def kiyaslama_grafik_ciz(kiyas_grafikler):
    """Kıyaslanan hisselerin son 60 günlük performanslarını %0 baz noktasından normalize ederek karşılaştırır."""
    fig = go.Figure()
    renk_paleti = ["#00e676", "#00b0ff", "#ffab00", "#e040fb", "#ff5252", "#64ffda"]

    for idx, (sembol, df_h) in enumerate(kiyas_grafikler.items()):
        if df_h is None or df_h.empty or "Close" not in df_h.columns:
            continue
        son_60 = df_h.tail(60).copy()
        kapanislar = pd.to_numeric(son_60["Close"], errors="coerce").dropna()
        if len(kapanislar) < 2:
            continue

        baz_fiyat = float(kapanislar.iloc[0])
        if baz_fiyat <= 0:
            continue

        norm_getiri = ((kapanislar - baz_fiyat) / baz_fiyat) * 100.0
        tarih_etiket = (
            kapanislar.index.strftime("%d.%m.%Y")
            if isinstance(kapanislar.index, pd.DatetimeIndex)
            else kapanislar.index.astype(str)
        )
        temiz_ad = sembol.replace(".IS", "")
        son_getiri = float(norm_getiri.iloc[-1])

        fig.add_trace(
            go.Scatter(
                x=tarih_etiket,
                y=norm_getiri.round(2),
                mode="lines",
                name=f"{temiz_ad} (%{son_getiri:+.2f})",
                line=dict(color=renk_paleti[idx % len(renk_paleti)], width=2.2),
                hovertemplate=f"{temiz_ad}: %{{y:+.2f}}%<extra></extra>"
            )
        )

    fig.add_hline(y=0, line_dash="dash", line_color="#94a3b8", opacity=0.8)
    fig.update_layout(
        title=dict(
            text="<b>⚖️ Son 60 Gün Normalize Getiri</b><br><sup>(%0 Baz Noktası Karşılaştırması)</sup>",
            x=0.02,
            xanchor="left",
            y=0.94,
            font=dict(color="#ffffff", size=15)
        ),
        font=dict(color="#ffffff", size=12),
        paper_bgcolor="#121212",
        plot_bgcolor="#1a1d24",
        height=500,
        dragmode=False,
        hovermode="x unified",
        hoverdistance=-1,
        spikedistance=-1,
        hoverlabel=dict(
            bgcolor="rgba(15, 23, 42, 0.94)",
            bordercolor="#38bdf8",
            font=dict(color="#ffffff", size=12, family="Segoe UI, sans-serif")
        ),
        margin=dict(l=48, r=16, t=95, b=95),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.16,
            xanchor="left",
            x=0,
            bgcolor="rgba(18,18,18,0.85)",
            font=dict(color="#ffffff", size=11)
        )
    )
    fig.update_yaxes(
        title_text="Getiri (%)",
        gridcolor="#2d3748",
        zerolinecolor="#2d3748",
        color="#ffffff",
        title_font=dict(color="#ffffff", size=12),
        tickfont=dict(color="#ffffff", size=11),
        showspikes=True,
        spikemode="across",
        spikesnap="data",
        spikecolor="#38bdf8",
        spikethickness=1,
        spikedash="dot"
    )
    fig.update_xaxes(
        type="category",
        nticks=8,
        gridcolor="#2d3748",
        linecolor="#4a5568",
        color="#ffffff",
        tickfont=dict(color="#ffffff", size=11),
        showspikes=True,
        spikemode="across",
        spikesnap="data",
        spikecolor="#38bdf8",
        spikethickness=1,
        spikedash="dot"
    )
    return fig
# ==================== PARÇA 18 / 26 (KISIM 1 - v26.4 - KISA DİRENCİ KIRAMADI & TAM YORUM) ====================
def tablo_sutun_sirala(df):
    """En başa Sıra numarası ekler; yanına Hisse, Karar / Sinyal ve fiyat sütunlarını getirir."""
    if df is None or df.empty:
        return df
    df_kopya = df.copy().reset_index(drop=True)
    if "Sıra" not in df_kopya.columns:
        df_kopya.insert(0, "Sıra", range(1, len(df_kopya) + 1))

    oncelikli = [
        "Sıra", "Hisse", "Karar / Sinyal", "Güncel Fiyat", "Günlük (%)",
        "Alarm Durumu", "Al Bölgesi", "Stop-Loss", "İz Süren Stop",
        "Hedef 1", "Hedef 2", "Önerilen Lot", "Kademeli Satış Planı",
        "Lot", "Maliyet", "Kâr/Zarar (₺)", "Kâr/Zarar (%)",
        "F/K", "PD/DD", "Bilanço Durumu", "Robot Özeti",
        "Önceki Fiyat", "Kalite Endeksi", "Skor",
        "Güven Puanı", "Kontrol Zekası Puanı", "Kontrol Zekâsı",
        "Kontrol Kararı", "Dirence Uzaklık (%)", "Hacim Oranı",
        "Risk/Ödül", "Zaman Dilimi Onay", "Sektör Gücü (%)", "Uyumsuzluk",
        "Mum Formasyonu", "Sıkışma / Patlama", "Geçmiş Başarı",
        "Ort. Sinyal Getiri (%)", "ROE (%)", "Borç/Özsermaye (%)",
        "Rölatif Güç (%)", "Oynaklık (%)", "Trend Gücü (ADX)",
        "Choppiness (CHOP)", "Williams %R", "Aroon (Up/Down)",
        "CMF Para Girişi", "Kontrol Notları"
    ]
    mevcut = [c for c in oncelikli if c in df_kopya.columns]
    diger = [c for c in df_kopya.columns if c not in mevcut]
    return df_kopya[mevcut + diger]

def _mobil_karar_kisalt(metin):
    s = pc_simge_duzelt(str(metin or ""))
    s = re.sub(r"\s*\([+-]?%\d+(?:\.\d+)?\)", "", s)
    kisaltmalar = (
        ("● YARIN DİKKAT (Düşüş Riski) | ● ", "● DÜŞÜŞ: "),
        ("● YARIN DİKKAT (Düşüş Riski) | ■ ", "■ "),
        ("● YARIN DİKKAT (Düşüş Riski) | ", "● DÜŞÜŞ: "),
        ("🔴 YARIN DİKKAT (Düşüş Riski) | 🔴 ", "🔴 DÜŞÜŞ: "),
        ("🔴 YARIN DİKKAT (Düşüş Riski) | 🛑 ", "🛑 "),
        ("🔴 YARIN DİKKAT (Düşüş Riski) | 🟠 ", "🟠 "),
        ("🔴 YARIN DİKKAT (Düşüş Riski) | ", "🔴 DÜŞÜŞ: "),
        ("● YARIN DİKKAT (Erken Tiyo) | ", "● TİYO: "),
        ("🟢 YARIN DİKKAT (Erken Tiyo) | ", "🟢 TİYO: "),
        ("● ERKEN TİYO (Destekten İzle) | ", "● İZLE: "),
        ("🟢 ERKEN TİYO (Destekten İzle) | ", "🟢 İZLE: "),
        (" — YENİ ALIM BEKLE (ELİNDE VARSA TUT)", ""),
        (" — PATLAMA YÖNÜ NET DEĞİL", " YÖNSÜZ"),
        (" — YUKARI EĞİLİMLİ (HACİM BEKLENİYOR)", " HACİMSİZ"),
        (" — YUKARI PATLAMA BEKLİYOR", " YÖN YUKARI"),
        (" — AŞAĞI PATLAMA RİSKİ", ""),
        (" — YUKARI DÖNÜŞ ADAYI", " DÖNÜŞ ADAYI"),
        (" — ALINABİLİR", " AL"),
        (" — SATILABİLİR", " SAT"),
        (" — UYGUN DEĞİL", " UYGUN DEĞİL"),
        (" — BEKLE", ""),
        ("DİRENCİ KIRAMADI / ZİRVE GEVŞEDİ", "DİRENCİ KIRAMADI"),
        ("DİRENCE GELDİ", "DİRENÇTE"),
        ("GÜÇLÜ YÜKSELİŞ", "GÜÇLÜ PRİM (TUT)"),
        ("ZİRVEDEN GEVŞEDİ", "ZİRVE GEVŞEDİ"),
        ("ZİRVEDEN SERT DÖNÜŞ", "ZİRVEDEN DÖNDÜ"),
        ("HACİMLİ SERT DÜŞÜŞ", "SERT DÜŞÜŞ"),
        ("HACİMLİ AŞAĞI KIRILIM", "AŞAĞI KIRILIM"),
        ("YÜKSELİŞ TRENDİ", "TREND AL"),
        ("HACİMLİ YÜKSELİŞ", "HACİMLİ AL"),
        ("DİRENÇ ZORLANIYOR / TUZAK RİSKİ", "TUZAK RİSKİ"),
    )
    for uzun, kisa in kisaltmalar:
        s = s.replace(uzun, kisa)
    return s.strip()

def tablo_sade_gorunum_al(df):
    """Rakam kalabalığını gizleyip sadece karar, fiyat, hedef ve kesilmeyen yorum sütunlarını bırakır."""
    if df is None or df.empty:
        return df
    sade_liste = [
        "Sıra", "Hisse", "Karar / Sinyal", "Güncel Fiyat", "Günlük (%)",
        "Alarm Durumu", "Al Bölgesi", "Stop-Loss", "Hedef 1", "Hedef 2",
        "Önerilen Lot", "Kademeli Satış Planı", "Lot", "Maliyet",
        "Kâr/Zarar (₺)", "Kâr/Zarar (%)", "F/K", "Bilanço Durumu",
        "Robot Özeti"
    ]
    mevcut = [c for c in sade_liste if c in df.columns]
    df_sade = df[mevcut].copy()
    if "Karar / Sinyal" in df_sade.columns:
        df_sade["Karar / Sinyal"] = df_sade["Karar / Sinyal"].apply(_mobil_karar_kisalt)
    if "Bilanço Durumu" in df_sade.columns:
        df_sade["Bilanço Durumu"] = df_sade["Bilanço Durumu"].apply(
            lambda x: pc_simge_duzelt(str(x)) if pd.notna(x) else "-"
        )
    if "Kademeli Satış Planı" in df_sade.columns:
        df_sade["Kademeli Satış Planı"] = df_sade["Kademeli Satış Planı"].apply(
            lambda x: pc_simge_duzelt(
                str(x)
                .replace("Satış/Çıkış Planı: Elinde varsa kademeli azalt | Yeni alım için ", "Elinde varsa azalt | Alım: ")
                .replace(" üstünü bekle", " üstü")
            ) if pd.notna(x) else ""
        )
    if "Robot Özeti" in df_sade.columns:
        df_sade["Robot Özeti"] = df_sade["Robot Özeti"].apply(
            lambda x: pc_simge_duzelt(str(x).strip()) if pd.notna(x) and str(x).strip() else ""
        )
    return df_sade
# ==================== PARÇA 18 / 26 (KISIM 2 - GÜNCEL v14.8) ====================
def robot_yorumlari_genis_goster(df_tablo, baslik="🤖 Robotun Sade Karar ve Yorum Kartları"):
    """27 indikatör, hacim, para akışı, bilanço ve hedef potansiyelini sade Türkçe özet kartı olarak gösterir."""
    if df_tablo is None or df_tablo.empty:
        return
    if "Robot Özeti" not in df_tablo.columns:
        return
    with st.expander(baslik, expanded=True):
        for _, satir in df_tablo.iterrows():
            hisse = satir.get("Hisse", "-")
            fiyat = satir.get("Güncel Fiyat", "-")
            gunluk = satir.get("Günlük (%)", 0.0)
            sinyal = str(satir.get("Karar / Sinyal", "-"))
            yorum = str(satir.get("Robot Özeti", ""))
            satis_plani = satir.get("Kademeli Satış Planı", "")
            al_bolge = satir.get("Al Bölgesi", "-")
            stop_f = satir.get("Stop-Loss", "-")
            h1_f = satir.get("Hedef 1", "-")
            h2_f = satir.get("Hedef 2", "-")
            fk_val = satir.get("F/K")
            pddd_val = satir.get("PD/DD")
            hacim_orani = satir.get("Hacim Oranı")
            cmf_val = satir.get("CMF Para Girişi")
            adx_val = satir.get("Trend Gücü (ADX)")
            kalite_val = satir.get("Kalite Endeksi")
            sektor_txt = str(satir.get("Sektör Gücü (%)", ""))
            kontrol_not = str(satir.get("Kontrol Notları", ""))

            if "🔴 YARIN DİKKAT" in sinyal or "AŞAĞI KIRILIM" in sinyal or "UYGUN DEĞİL" in sinyal or "SATILABİLİR" in sinyal or "STOP" in sinyal:
                kenar_renk = "#ff5252"
                kart_arka = "#2a1619"
            elif "🟢 YARIN DİKKAT" in sinyal or (("ALINABİLİR" in sinyal or "DİREKT AL" in sinyal or "GÜÇLÜ AL" in sinyal) and "TEMKİNLİ" not in sinyal):
                kenar_renk = "#00e676"
                kart_arka = "#13291e"
            else:
                kenar_renk = "#ffb74d"
                kart_arka = "#1a202c"

            try:
                g_val = float(gunluk)
                g_str = f"+%{g_val:.2f}" if g_val > 0 else f"%{g_val:.2f}"
            except Exception:
                g_str = str(gunluk)

            ek_detaylar = []
            try:
                if pd.notna(hacim_orani) and float(hacim_orani) > 0:
                    h_f = float(hacim_orani)
                    h_durum = "güçlü" if h_f >= 1.4 else ("dengeli" if h_f >= 0.9 else "zayıf")
                    ek_detaylar.append(f"📊 <b>Hacim:</b> {h_f:.2f}x ({h_durum})")
            except Exception:
                pass

            try:
                if pd.notna(cmf_val):
                    c_f = float(cmf_val)
                    c_durum = "Güçlü Para Girişi" if c_f >= 0.05 else ("Para Girişi Var" if c_f > 0 else "Para Çıkışı")
                    ek_detaylar.append(f"💵 <b>Para Akışı:</b> {c_durum} ({c_f:+.2f})")
            except Exception:
                pass

            try:
                if pd.notna(adx_val):
                    a_f = float(adx_val)
                    a_durum = "Güçlü Trend" if a_f >= 25 else ("Orta Trend" if a_f >= 18 else "Yatay/Zayıf")
                    ek_detaylar.append(f"📈 <b>Trend (ADX):</b> {a_f:.1f} ({a_durum})")
            except Exception:
                pass

            try:
                f_num = float(fiyat)
                h1_num = float(h1_f)
                s_num = float(stop_f)
                if f_num > 0 and h1_num > f_num:
                    pot_getiri = ((h1_num - f_num) / f_num) * 100.0
                    stop_risk = ((f_num - s_num) / f_num) * 100.0 if s_num > 0 else 0.0
                    ek_detaylar.append(f"🎯 <b>Hedef 1 Marjı:</b> +%{pot_getiri:.1f} (Stop Riski: -%{stop_risk:.1f})")
            except Exception:
                pass

            if sektor_txt and "Veri Yok" not in sektor_txt:
                ek_detaylar.append(f"🏛️ <b>Sektör:</b> {sektor_txt}")

            detay_satir_html = ""
            if ek_detaylar:
                detay_satir_html = (
                    f"<div style='color:#cbd5e0;font-size:0.85rem;margin-top:6px;"
                    f"background-color:rgba(255,255,255,0.04);padding:5px 8px;border-radius:4px;'>"
                    f"{' &nbsp;|&nbsp; '.join(ek_detaylar)}</div>"
                )

            kontrol_html = ""
            if kontrol_not and kontrol_not not in ("Standart görünüm", "Yeterli teknik veri yok"):
                kontrol_html = (
                    f"<div style='color:#90cdf4;font-size:0.83rem;margin-top:4px;'>"
                    f"🛡️ <b>Kontrol Notu:</b> {kontrol_not}</div>"
                )

            fk_metin = f" • <b>F/K:</b> {fk_val}" if pd.notna(fk_val) and fk_val is not None else ""
            pddd_metin = f" • <b>PD/DD:</b> {pddd_val}" if pd.notna(pddd_val) and pddd_val is not None else ""
            kalite_metin = f" • <b>Kalite:</b> {int(kalite_val)}/100" if pd.notna(kalite_val) else ""

            plan_html = ""
            if satis_plani and satis_plani != "Pozisyon Önerilmiyor":
                plan_html = (
                    f"<div style='color:#69f0ae;font-size:0.88rem;margin-top:5px;'>"
                    f"<b>📋 İşlem Planı:</b> {satis_plani}</div>"
                )

            al_bolge_metin = str(al_bolge)
            if "Tekrar Kontrol" in al_bolge_metin or al_bolge_metin == "Alım Uygun Değil":
                bolge_baslik = "İzleme Eşiği"
                al_bolge_goster = al_bolge_metin
            elif ("ALINABİLİR" in sinyal or "DİREKT AL" in sinyal or "GÜÇLÜ AL" in sinyal) and "SATILABİLİR" not in sinyal:
                bolge_baslik = "Al Bölgesi"
                al_bolge_goster = al_bolge_metin if "₺" in al_bolge_metin else f"{al_bolge_metin} ₺"
            else:
                bolge_baslik = "Destek İzleme"
                al_bolge_goster = al_bolge_metin if "₺" in al_bolge_metin else f"{al_bolge_metin} ₺"

            kart_html = (
                f"<div style='background-color:{kart_arka};border-left:5px solid {kenar_renk};"
                f"padding:11px 14px;border-radius:6px;margin-bottom:9px;'>"
                f"<div style='font-size:1.02rem;font-weight:700;color:#ffffff;'>"
                f"📌 {hisse} | {sinyal} | {fiyat} ₺ ({g_str})</div>"
                f"<div style='color:#e2e8f0;font-size:0.93rem;margin-top:6px;line-height:1.48;'>"
                f"{yorum}</div>"
                f"{detay_satir_html}"
                f"{kontrol_html}"
                f"{plan_html}"
                f"<div style='color:#a0aec0;font-size:0.84rem;margin-top:6px;'>"
                f"<b>{bolge_baslik}:</b> {al_bolge_goster} • <b>Stop:</b> {stop_f} ₺ • "
                f"<b>Hedef 1:</b> {h1_f} ₺ • <b>Hedef 2:</b> {h2_f} ₺"
                f"{fk_metin}{pddd_metin}{kalite_metin}</div>"
                f"</div>"
            )
            st.markdown(kart_html, unsafe_allow_html=True)

def tablo_stil_uygula(df, *args, **kwargs):
    """Mobilde kaydırma titremesini önlemek için Styler yerine temiz sayısal DataFrame döndürür."""
    df_temiz = tablo_sutun_sirala(df.copy())
    iki_hane = (
        "Önceki Fiyat", "Güncel Fiyat", "Stop-Loss", "İz Süren Stop",
        "Hedef 1", "Hedef 2", "Maliyet", "Kâr/Zarar (₺)",
        "CMF Para Girişi", "Oynaklık (%)", "Günlük (%)",
        "Rölatif Güç (%)", "Kâr/Zarar (%)", "Ort. Sinyal Getiri (%)",
        "F/K", "PD/DD", "ROE (%)", "Borç/Özsermaye (%)",
        "Dirence Uzaklık (%)", "Hacim Oranı"
    )
    for col in iki_hane:
        if col in df_temiz.columns:
            df_temiz[col] = pd.to_numeric(df_temiz[col], errors="coerce").round(2)

    for tek_hane in ("Trend Gücü (ADX)", "Choppiness (CHOP)", "Williams %R"):
        if tek_hane in df_temiz.columns:
            df_temiz[tek_hane] = pd.to_numeric(
                df_temiz[tek_hane], errors="coerce"
            ).round(1)

    return df_temiz
# ==================== PARÇA 19 / 26 (v25.2 - BİLANÇO & ROBOT YORUMU TAM SIĞMA) ====================
def sutun_ayarlari_getir():
    return {
        "Sıra": st.column_config.NumberColumn("#", format="%d", width=28),
        "Hisse": st.column_config.TextColumn("Hisse", width=55),
        "Karar / Sinyal": st.column_config.TextColumn("Karar / Sinyal", width=215),
        "Güncel Fiyat": st.column_config.NumberColumn("Fiyat", format="%.2f₺", width=65),
        "Önceki Fiyat": st.column_config.NumberColumn("Önceki Fiyat", format="%.2f ₺"),
        "Günlük (%)": st.column_config.NumberColumn("%", format="%.1f%%", width=52),
        "Dirence Uzaklık (%)": st.column_config.NumberColumn("Dirence Uzaklık (%)", format="%.2f%%"),
        "Hacim Oranı": st.column_config.NumberColumn("Hacim Oranı", format="%.2fx"),
        "Önerilen Lot": st.column_config.NumberColumn("Önerilen Lot", format="%d", width=75),
        "Kademeli Satış Planı": st.column_config.TextColumn("📋 Kademeli Satış Planı", width=240),
        "Kalite Endeksi": st.column_config.ProgressColumn("🏆 Kalite Endeksi", min_value=0, max_value=100, format="%d"),
        "Skor": st.column_config.ProgressColumn("Teknik/Temel Skor", min_value=0, max_value=100, format="%d"),
        "Güven Puanı": st.column_config.ProgressColumn("Güven Puanı", min_value=0, max_value=100, format="%d"),
        "Zaman Dilimi Onay": st.column_config.TextColumn("Çoklu Zaman Dilimi", width="small"),
        "Sektör Gücü (%)": st.column_config.TextColumn("Sektör Göreli Güç", width="small"),
        "Uyumsuzluk": st.column_config.TextColumn("RSI/MFI Uyumsuzluk", width="small"),
        "Mum Formasyonu": st.column_config.TextColumn("Mum Formasyonu", width="small"),
        "Bilanço Durumu": st.column_config.TextColumn("Bilanço", width=85),
        "Geçmiş Başarı": st.column_config.TextColumn("Geçmiş Başarı & KF", width="medium"),
        "Ort. Sinyal Getiri (%)": st.column_config.NumberColumn("Ort. Sinyal Getiri (%)", format="%.2f%%"),
        "F/K": st.column_config.NumberColumn("F/K", format="%.2f", width=55),
        "PD/DD": st.column_config.NumberColumn("PD/DD", format="%.2f"),
        "ROE (%)": st.column_config.NumberColumn("ROE (%)", format="%.2f%%"),
        "Borç/Özsermaye (%)": st.column_config.NumberColumn("Borç/Özsermaye (%)", format="%.2f%%"),
        "Rölatif Güç (%)": st.column_config.NumberColumn("BIST100 Göreli Güç (%)", format="%.2f%%"),
        "Oynaklık (%)": st.column_config.NumberColumn("Oynaklık (%)", format="%.2f%%"),
        "Risk/Ödül": st.column_config.TextColumn("Risk/Ödül", width="small"),
        "Trend Gücü (ADX)": st.column_config.NumberColumn("Trend Gücü (ADX)", format="%.1f"),
        "Choppiness (CHOP)": st.column_config.NumberColumn("Choppiness (CHOP)", format="%.1f"),
        "Williams %R": st.column_config.NumberColumn("Williams %R", format="%.1f"),
        "Aroon (Up/Down)": st.column_config.TextColumn("Aroon (Up/Down)", width="small"),
        "CMF Para Girişi": st.column_config.NumberColumn("CMF Para Girişi", format="%.2f"),
        "Kâr/Zarar (%)": st.column_config.NumberColumn("Kâr/Zarar (%)", format="%.2f%%"),
        "Stop-Loss": st.column_config.NumberColumn(format="%.2f ₺", width=75),
        "İz Süren Stop": st.column_config.NumberColumn("İz Süren Stop", format="%.2f ₺"),
        "Hedef 1": st.column_config.NumberColumn(format="%.2f ₺", width=75),
        "Hedef 2": st.column_config.NumberColumn(format="%.2f ₺", width=75),
        "Maliyet": st.column_config.NumberColumn(format="%.2f ₺"),
        "Kâr/Zarar (₺)": st.column_config.NumberColumn(format="%.2f ₺"),
        "Robot Özeti": st.column_config.TextColumn("Robot Yorumu", width=360),
        "Kontrol Notları": st.column_config.TextColumn("🛡️ Kontrol Zekâsı Notları", width="medium"),
    }
# ==================== PARÇA 20 / 26 (1. YARI - GÜNCEL v14.1) ====================
with st.sidebar:
    st.header("🔌 Veri Kaynağı Ayarları")
    st.caption(
        "Sistem otomatik olarak borsapy, Bigpara ve İş Yatırım "
        "kaynaklarından güncel veriyi çeker."
    )
    if st.button(
        "🔄 Canlı Verileri Şimdi Yenile",
        use_container_width=True,
        key="sidebar_cache_temizle_btn"
    ):
        st.session_state["canli_son_yenileme_ts"] = time.time()
        st.cache_data.clear()
        st.rerun()

    canli_seans_modu = st.toggle(
        "⏱️ Canlı Seans Modu (60 sn Oto-Yenile)",
        value=False,
        help=(
            "Açık olduğunda aktif sorgulanan Tekil Analiz ve Portföy "
            "ekranlarını her 60 saniyede bir günceller."
        ),
        key="sidebar_canli_seans_toggle"
    )

    harici_api_url = st.text_input(
        "Özel Aracı Kurum API URL (Opsiyonel)",
        value="",
        placeholder="https://kurum.com{SEMBOL}",
        key="harici_api_url_input"
    )

    st.divider()
    st.header("💰 Sermaye & Risk Yönetimi")
    toplam_sermaye_input = st.number_input(
        "Toplam Sermaye (₺)",
        min_value=1000.0,
        max_value=100_000_000.0,
        value=100000.0,
        step=5000.0,
        key="sidebar_sermaye_num"
    )
    risk_yuzde_input = st.slider(
        "İşlem Başına Maksimum Risk (%)",
        min_value=0.5,
        max_value=5.0,
        value=1.5,
        step=0.25,
        key="sidebar_risk_slider"
    )

tum_hisseler_raw, _ = liste_getir()
hisse_secenekleri = sorted([h.replace(".IS", "") for h in tum_hisseler_raw])

xu_fiyat, xu_degisim, xu_trend, xu_durum = endeks_durumu_getir(harici_api_url)
sektor_degisim_haritasi = sektor_endeksleri_ozet_getir(harici_api_url)


def _sektor_metin_hazirla(kod, ad):
    val = sektor_degisim_haritasi.get(kod)
    if val is None or not np.isfinite(float(val)):
        return f" | {ad} ({kod}): Veri Yok"
    return f" | {ad} ({kod}): %{float(val):+.2f}"


if xu_fiyat > 0:
    sektor_bilgi_txt = (
        _sektor_metin_hazirla("XBANK", "Banka")
        + _sektor_metin_hazirla("XUTEK", "Tekno")
        + _sektor_metin_hazirla("XUMAL", "Mali/GYO")
        + _sektor_metin_hazirla("XUHIZ", "Hizmet")
        + _sektor_metin_hazirla("XUSIN", "Sınai")
    )
    if xu_degisim >= 1.25:
        para_akis_etiket = "🟢 BORSAYA GÜÇLÜ PARA GİRİŞİ VAR"
    elif xu_degisim >= 0.30:
        para_akis_etiket = "🟢 BORSAYA PARA GİRİŞİ VAR"
    elif xu_degisim > -0.40:
        para_akis_etiket = "🟡 PARA AKIŞI YATAY / KARARSIZ"
    elif xu_degisim > -1.25:
        para_akis_etiket = "🟠 BORSADAN PARA ÇIKIŞI BAŞLADI"
    else:
        para_akis_etiket = "🔴 BORSADAN SERT PARA ÇIKIŞI VAR"

    if xu_degisim <= -1.5:
        st.error(
            f"🛡️ **ENDEKS KALKANI AKTİF — BIST100:** {xu_fiyat:,.2f} "
            f"(%{xu_degisim:.2f}) | **{para_akis_etiket}** ({xu_durum})"
            f"{sektor_bilgi_txt}"
        )
    elif xu_degisim < -0.4:
        st.warning(
            f"🛡️ **BIST100:** {xu_fiyat:,.2f} "
            f"(%{xu_degisim:.2f}) | **{para_akis_etiket}** ({xu_durum})"
            f"{sektor_bilgi_txt}"
        )
    elif xu_degisim >= 0.30:
        st.success(
            f"🛡️ **BIST100:** {xu_fiyat:,.2f} "
            f"(+%{xu_degisim:.2f}) | **{para_akis_etiket}** ({xu_durum})"
            f"{sektor_bilgi_txt}"
        )
    else:
        isaret_xu = "+" if xu_degisim > 0 else ""
        st.info(
            f"🛡️ **BIST100:** {xu_fiyat:,.2f} "
            f"({isaret_xu}%{xu_degisim:.2f}) | **{para_akis_etiket}** ({xu_durum})"
            f"{sektor_bilgi_txt}"
        )

sekme1, sekme2, sekme3, sekme4, sekme5 = st.tabs((
    "🔍 Tarama",
    "🌅 Yarın Açılış",
    "🎯 Tekil Analiz",
    "⚖️ Kıyaslama",
    "💼 Portföy"
))
# ==================== PARÇA 20 / 26 (2. YARI - v26.6 - TELEFON 5 STRATEJİ BUTONU & KAPALI FİLTRE) ====================
with sekme1:
    st.markdown("##### 📊 Kurumsal Analist & Teknik Tarama Stratejileri (Tıkla & Tara)")
    p_col1, p_col2, p_col3, p_col4, p_col5 = st.columns(5)
    with p_col1:
        if st.button("🎯 Trend & Para Girişi", use_container_width=True, key="profil_standart_btn"):
            st.session_state["tarama_vade_sec"] = "Günlük Al-Sat"
            st.session_state["tarama_strateji_sec"] = "🎯 Kurumsal Trend & Para Girişi (Ana Yön)"
            st.session_state["tarama_min_hacim_num"] = 1.00
            st.session_state["tarama_rsi_slider"] = (44, 67)
            st.session_state["tarama_max_gunluk_slider"] = 3.2
            st.session_state["tarama_fk_chk"] = False
            st.session_state["tarama_trend_chk"] = True
            st.session_state["otomatik_tarama_tetikle"] = True
            st.rerun()
    with p_col2:
        if st.button("🔄 Dip Dönüş & Uyumsuzluk", use_container_width=True, key="profil_sabah_btn"):
            st.session_state["tarama_vade_sec"] = "Günlük Al-Sat"
            st.session_state["tarama_strateji_sec"] = "🔄 Dip Dönüş & Pozitif Uyumsuzluk (Tepki Avı)"
            st.session_state["tarama_min_hacim_num"] = 1.00
            st.session_state["tarama_rsi_slider"] = (28, 48)
            st.session_state["tarama_max_gunluk_slider"] = 3.5
            st.session_state["tarama_fk_chk"] = False
            st.session_state["tarama_trend_chk"] = False
            st.session_state["otomatik_tarama_tetikle"] = True
            st.rerun()
    with p_col3:
        if st.button("🔥 Volatilite Sıkışması", use_container_width=True, key="profil_sikisma_btn"):
            st.session_state["tarama_vade_sec"] = "Günlük Al-Sat"
            st.session_state["tarama_strateji_sec"] = "🔥 Volatilite Sıkışması & Kırılım (Squeeze Pro)"
            st.session_state["tarama_min_hacim_num"] = 1.15
            st.session_state["tarama_rsi_slider"] = (40, 66)
            st.session_state["tarama_max_gunluk_slider"] = 3.2
            st.session_state["tarama_fk_chk"] = False
            st.session_state["tarama_trend_chk"] = False
            st.session_state["otomatik_tarama_tetikle"] = True
            st.rerun()
    with p_col4:
        if st.button("💎 Değer & Kârlılık", use_container_width=True, key="profil_temel_btn"):
            st.session_state["tarama_vade_sec"] = "Orta Vade"
            st.session_state["tarama_strateji_sec"] = "💎 Değer & Kârlılık (Ucuz F/K + Güçlü ROE)"
            st.session_state["tarama_fk_chk"] = True
            st.session_state["tarama_max_fk_num"] = 14.0
            st.session_state["tarama_min_hacim_num"] = 0.85
            st.session_state["tarama_rsi_slider"] = (35, 64)
            st.session_state["tarama_max_gunluk_slider"] = 3.0
            st.session_state["tarama_trend_chk"] = True
            st.session_state["otomatik_tarama_tetikle"] = True
            st.rerun()
    with p_col5:
        if st.button("🚩 Boğa Bayrağı & Çanak-Kulp", use_container_width=True, key="profil_boga_canak_btn"):
            st.session_state["tarama_vade_sec"] = "Günlük Al-Sat"
            st.session_state["tarama_strateji_sec"] = "🚩 Boğa Bayrağı & Çanak-Kulp Formasyonu"
            st.session_state["tarama_min_hacim_num"] = 1.25
            st.session_state["tarama_rsi_slider"] = (45, 70)
            st.session_state["tarama_max_gunluk_slider"] = 4.2
            st.session_state["tarama_fk_chk"] = False
            st.session_state["tarama_trend_chk"] = True
            st.session_state["otomatik_tarama_tetikle"] = True
            st.rerun()

    with st.expander("⚙️ Vade Seçimi ve Detaylı Teknik Filtreler", expanded=False):
        f1, f2, f3 = st.columns(3)
        with f1:
            vade_secimi = st.selectbox(
                "İşlem Vadesi Seçin",
                options=["Günlük Al-Sat", "Orta Vade", "Uzun Vade"],
                index=0,
                key="tarama_vade_sec"
            )
            strateji_secenekleri = [
                "🎯 Kurumsal Trend & Para Girişi (Ana Yön)",
                "🔄 Dip Dönüş & Pozitif Uyumsuzluk (Tepki Avı)",
                "🔥 Volatilite Sıkışması & Kırılım (Squeeze Pro)",
                "💎 Değer & Kârlılık (Ucuz F/K + Güçlü ROE)",
                "🚀 Onaylı Hacim Patlaması (%0.55 - %4.0 | ≥1.30x)",
                "🚩 Boğa Bayrağı & Çanak-Kulp Formasyonu",
                "📡 Piyasa Röntgeni (Tüm Yönler: Al / Bekle / Sat)"
            ]
            secili_strateji = st.selectbox(
                "Analist Tarama Stratejisi",
                options=strateji_secenekleri,
                index=0,
                help="Piyasa koşuluna uygun tek bir analist stratejisi çalıştırır.",
                key="tarama_strateji_sec"
            )

            dip_donus_modu = (secili_strateji == strateji_secenekleri[1])
            sadece_hacimli_sikisma = (secili_strateji == strateji_secenekleri[2])
            deger_karlilik_modu = (secili_strateji == strateji_secenekleri[3])
            sadece_patlama = (secili_strateji == strateji_secenekleri[4])
            sadece_formasyon = (secili_strateji == "🚩 Boğa Bayrağı & Çanak-Kulp Formasyonu")
            piyasa_rontgeni = (secili_strateji == "📡 Piyasa Röntgeni (Tüm Yönler: Al / Bekle / Sat)")
            momentum_avcisi = False
            sadece_sikisma = False

            sadece_bist100 = st.checkbox(
                "🏛️ Sadece BIST 100 Hisseleri",
                value=False,
                help="Kapalı olduğunda tüm BIST hisseleri taranır.",
                key="tarama_bist100_chk"
            )
            elit_secici_mod = st.checkbox(
                "🎯 Kurumsal Risk/Ödül Filtresi (R/Ö ≥ 1.15)",
                value=True,
                help="Stop mesafesine göre ilk hedef marjı yetersiz olan hisseleri eler.",
                key="tarama_elit_mod_chk"
            )
        with f2:
            rsi_aralik = st.slider(
                "Güç Endeksi (RSI) Aralığı",
                min_value=10,
                max_value=95,
                value=(44, 67),
                key="tarama_rsi_slider"
            )
            max_gunluk_getiri = st.slider(
                "🎯 Maks. Günlük Yükseliş (%) — Tepeden Alma Koruması",
                min_value=1.0,
                max_value=6.0,
                value=3.2,
                step=0.2,
                help="Aşırı primlenmiş hisseleri eleyerek hareketin başındaki kurulumları yakalar.",
                key="tarama_max_gunluk_slider"
            )
            trend_sarti = st.checkbox(
                "📈 Yükseliş Trendi Şartı (EMA9 & VWAP Üstü)",
                value=True,
                help="Ana yönü yukarı olan hisseleri filtreler.",
                key="tarama_trend_chk"
            )
            sadece_al_bolgesi = st.checkbox(
                "🟢 Sadece 'ALINABİLİR' Sinyalleri",
                value=False,
                help="Yalnızca tüm teknik onayları tamamlanmış net alım sinyallerini gösterir.",
                key="tarama_guclu_al_chk"
            )
        with f3:
            min_hacim = st.number_input(
                "Min. Hacim Artışı (x kat)",
                min_value=0.1,
                max_value=10.0,
                value=1.00,
                step=0.05,
                help="20 günlük ortalama hacme göre minimum hacim katı.",
                key="tarama_min_hacim_num"
            )
            varsayilan_tl = 35.0 if vade_secimi == "Günlük Al-Sat" else 20.0
            min_tl_milyon = st.number_input(
                "Min. İşlem Hacmi (Milyon TL)",
                min_value=0.0,
                max_value=1000.0,
                value=varsayilan_tl,
                step=5.0,
                key="tarama_min_tl_num"
            )
            fk_aktif = st.checkbox(
                "💰 F/K Oranı Filtresi",
                value=False,
                help="Belirlediğiniz F/K çarpanının altındaki şirketleri getirir.",
                key="tarama_fk_chk"
            )
            max_fk = st.number_input(
                "Maksimum F/K (≤14 Ucuz, ≤20 Makul)",
                min_value=1.0,
                max_value=100.0,
                value=14.0,
                step=1.0,
                disabled=not fk_aktif,
                key="tarama_max_fk_num"
            )
            sadece_yuksek_karne = st.checkbox(
                "🏆 Backtest Başarısı Yüksek (≥50 Puan)",
                value=False,
                help="Son 2 yıllık geçmiş sinyal başarısı yüksek hisseleri seçer.",
                key="tarama_yuksek_karne_chk"
            )

    maks_aday_sayisi = 15
    grafik_sayisi = 5

    ayarlar_sozluk = dict(
        vade=vade_secimi,
        dip_donus_modu=dip_donus_modu,
        deger_karlilik_modu=deger_karlilik_modu,
        momentum_avcisi=momentum_avcisi,
        piyasa_rontgeni=piyasa_rontgeni,
        piyasa_genisligi_yuzde=st.session_state.get("piyasa_genisligi_yuzde", 50.0),
        sadece_bist100=sadece_bist100,
        elit_secici_mod=elit_secici_mod,
        min_rsi=rsi_aralik[0],
        max_rsi=rsi_aralik[1],
        max_gunluk_getiri=max_gunluk_getiri,
        min_hacim=min_hacim,
        min_tl_hacim=min_tl_milyon * 1_000_000,
        fk_aktif=fk_aktif,
        max_fk=max_fk,
        trend_sarti=trend_sarti,
        sadece_sikisma=sadece_sikisma,
        sadece_hacimli_sikisma=sadece_hacimli_sikisma,
        sadece_patlama=sadece_patlama,
        sadece_formasyon=sadece_formasyon,
        sadece_yuksek_karne=sadece_yuksek_karne,
        toplam_sermaye=toplam_sermaye_input,
        risk_yuzde=risk_yuzde_input
    )
# ==================== PARÇA 21 / 26 (KISIM A1 - v25.8 - KISMİ BORSAPY YEDEK & RÖNTGEN SIRALAMA) ====================
    @st.cache_data(ttl=300, max_entries=2, show_spinner=False)
    def _piyasa_verisi_cek_önbellekli(hisse_listesi_tuple, periyot):
        sonuc_sozluk = {}
        liste = list(hisse_listesi_tuple)

        # 1. Aşama: 1 GB RAM uyumlu 45'erli hızlı toplu Yahoo Finance paketi
        for i in range(0, len(liste), 45):
            paket = liste[i:i + 45]
            try:
                veri = yf.download(
                    paket, period=periyot, group_by="ticker",
                    auto_adjust=True, progress=False,
                    threads=True, timeout=6
                )
                if veri is not None and not veri.empty:
                    for s in paket:
                        try:
                            if len(paket) == 1:
                                d = veri.copy()
                            elif (
                                isinstance(veri.columns, pd.MultiIndex)
                                and s in veri.columns.get_level_values(0)
                            ):
                                d = veri[s].copy()
                            else:
                                d = None
                            if d is not None:
                                d = d.dropna(subset=["Close"])
                                if len(d) >= 30:
                                    for c in ("Open", "High", "Low", "Close", "Volume"):
                                        if c in d.columns:
                                            d[c] = d[c].astype("float32")
                                    sonuc_sozluk[s] = d
                        except Exception:
                            pass
            except Exception:
                pass

        # 2. Aşama: Kısmi veya toplu eksik verileri 4 iş parçacığıyla güvenli borsapy ile tamamla
        eksik_semboller = [s for s in liste if s not in sonuc_sozluk]
        yedek_esik = max(12, int(len(liste) * 0.50))
        if eksik_semboller and (
            len(sonuc_sozluk) < max(5, len(liste) // 3)
            or len(eksik_semboller) <= yedek_esik
        ):
            def _bp_tekil_yedek(sembol_ad):
                kod_bp = sembol_ad.replace(".IS", "").strip().upper()
                try:
                    t_bp = bp.Ticker(kod_bp)
                    d_bp = t_bp.history(period=periyot)
                    if d_bp is not None and not d_bp.empty:
                        d_bp.columns = [str(c).title() for c in d_bp.columns]
                        gerekli = ["Close", "High", "Low", "Open", "Volume"]
                        if all(col in d_bp.columns for col in gerekli):
                            d_bp = d_bp.dropna(subset=gerekli).sort_index()
                            if len(d_bp) >= 30:
                                for c in gerekli:
                                    d_bp[c] = pd.to_numeric(d_bp[c], errors="coerce").astype("float32")
                                return sembol_ad, d_bp
                except Exception:
                    pass
                return sembol_ad, None

            with ThreadPoolExecutor(max_workers=4) as bp_havuzu:
                for s_ad, d_res in bp_havuzu.map(_bp_tekil_yedek, eksik_semboller):
                    if d_res is not None:
                        sonuc_sozluk[s_ad] = d_res

        return sonuc_sozluk

    def _sinyal_oncelik_puani(sinyal_metin):
        metin = str(sinyal_metin or "").upper()
        if (
            "SATILABİLİR" in metin
            or "AŞAĞI KIRILIM" in metin
            or "UYGUN DEĞİL" in metin
            or "DÜŞÜŞ RİSKİ" in metin
            or "AŞAĞI PATLAMA" in metin
            or "DESTEK KAYBI" in metin
            or "SERT DÜŞÜŞ" in metin
        ):
            return 1.0
        if "TEMKİNLİ" in metin:
            return 3.8
        if "ALINABİLİR" in metin or "DİREKT AL" in metin or "GÜÇLÜ AL" in metin:
            return 5.0
        if "SIKIŞTI" in metin:
            if "YÖNÜ NET DEĞİL" in metin:
                return 2.4
            if "YUKARI PATLAMA BEKLİYOR" in metin:
                return 4.6
            return 3.4
        if "DİRENCE" in metin or "BEKLE" in metin or "TUT" in metin:
            return 2.8
        return 2.0

    def _erken_asama_adayi_mi(satir):
        sp = str(satir.get("Sıkışma / Patlama", ""))
        uyum = str(satir.get("Uyumsuzluk", ""))
        mum = str(satir.get("Mum Formasyonu", ""))
        sinyal = str(satir.get("Karar / Sinyal", ""))
        ozet = str(satir.get("Robot Özeti", ""))
        olumsuz = (
            "SATILABİLİR", "AŞAĞI KIRILIM", "AŞAĞI YÖNLÜ",
            "ANA TREND AŞAĞI", "DESTEK KAYBI", "UYGUN DEĞİL",
            "DÜŞÜŞ RİSKİ", "ÇOK HIZLI YÜKSELDİ", "HACİM ZAYIF"
        )
        if any(etiket in sinyal.upper() or etiket in ozet.upper() for etiket in olumsuz):
            return False
        return (
            ("PATLAMA" in sp and "AŞAĞI" not in sp)
            or ("SIKIŞTI" in sp and "YÖNÜ NET DEĞİL" not in sp)
            or ("POZİTİF SIKIŞMA" in sp)
            or ("Pozitif Uyumsuzluk" in uyum)
            or ("Sessiz Mal Toplama" in ozet)
            or (mum != "Standart")
        )

    def _tv_hizli_on_filtrele(hisse_listesi, tv_map):
        if not tv_map:
            return hisse_listesi

        if piyasa_rontgeni:
            skorlu_rontgen = []
            for sembol in hisse_listesi:
                kod = sembol.replace(".IS", "")
                kayit = tv_map.get(kod, {})
                sf = kayit.get("son_fiyat") or 0.0
                of = kayit.get("onceki_fiyat") or 0.0
                hc = kayit.get("hacim") or 0.0
                deg = ((sf - of) / of) * 100.0 if (sf > 0 and of > 0) else 0.0
                tl_h = sf * hc
                if tl_h >= 15_000_000:
                    skorlu_rontgen.append((sembol, deg, tl_h))
            if skorlu_rontgen:
                en_yukselen = [x[0] for x in sorted(skorlu_rontgen, key=lambda t: t[1], reverse=True)[:55]]
                en_dusen = [x[0] for x in sorted(skorlu_rontgen, key=lambda t: t[1])[:55]]
                en_hacimli = [x[0] for x in sorted(skorlu_rontgen, key=lambda t: t[2], reverse=True)[:40]]
                birlesik = list(dict.fromkeys(en_yukselen + en_dusen + en_hacimli))
                return birlesik if birlesik else hisse_listesi[:150]
            return hisse_listesi[:150]

        elenmemis = []
        min_tl_esik = ayarlar_sozluk.get("min_tl_hacim", 0)
        herhangi_sikisma_tv = bool(sadece_sikisma or sadece_hacimli_sikisma)
        for sembol in hisse_listesi:
            kod = sembol.replace(".IS", "")
            kayit = tv_map.get(kod)
            if not kayit:
                elenmemis.append(sembol)
                continue
            son_f = kayit.get("son_fiyat")
            onc_f = kayit.get("onceki_fiyat")
            hacim = kayit.get("hacim") or 0.0
            if fk_aktif:
                tv_fk = kayit.get("fk")
                if tv_fk is None or float(tv_fk) <= 0 or float(tv_fk) > max_fk:
                    continue
            if not sadece_bist100 and min_tl_esik > 0 and son_f and hacim > 0:
                if (float(son_f) * float(hacim)) < (min_tl_esik * 0.45):
                    continue
            if son_f and onc_f and float(onc_f) > 0:
                tv_getiri = ((float(son_f) - float(onc_f)) / float(onc_f)) * 100.0
                if momentum_avcisi:
                    if tv_getiri < 1.00 or tv_getiri > 4.80:
                        continue
                elif not sadece_patlama and not herhangi_sikisma_tv:
                    if vade_secimi == "Günlük Al-Sat":
                        if tv_getiri < -2.00 or tv_getiri > (max_gunluk_getiri + 1.0):
                            continue
                    elif vade_secimi == "Orta Vade":
                        if tv_getiri <= -3.50:
                            continue
            elenmemis.append(sembol)
        return elenmemis if elenmemis else hisse_listesi
# ==================== PARÇA 21 / 26 (KISIM A2 - v25.6 - 45'Lİ PAKET & 12 YEDEK HAFIZA) ====================
    oto_tetik = st.session_state.pop("otomatik_tarama_tetikle", False)
    if st.button(
        "🚀 Elit Piyasa Taramasını Başlat",
        use_container_width=True,
        key="tarama_baslat_btn"
    ) or oto_tetik:
        tarama_baslangic_ts = time.time()
        st.session_state.pop("tarama_son_df", None)
        st.session_state.pop("tarama_son_grafikler", None)
        gc.collect()

        tarama_ayarlar = {**ayarlar_sozluk, "hizli_tarama": True}
        indirme_periyodu = (
            "2y" if vade_secimi == "Uzun Vade"
            else ("1y" if vade_secimi == "Orta Vade" else "6mo")
        )

        durum_kutusu = st.status("🚀 Hızlı ön eleme ve 1 GB RAM koruma modunda tarama başlatıldı...", expanded=True)
        with durum_kutusu:
            hisseler_tum, temel_veriler = liste_getir()
            ham_liste = (
                sorted([f"{k}.IS" for k in BIST100_DERINLIKLI])
                if sadece_bist100 else hisseler_tum
            )
            hisseler = _tv_hizli_on_filtrele(ham_liste, temel_veriler)

            def _tv_guc_sirala_anahtar(sembol_ad):
                k_tv = sembol_ad.replace(".IS", "")
                kay = temel_veriler.get(k_tv, {}) if isinstance(temel_veriler, dict) else {}
                sf = kay.get("son_fiyat") or 0.0
                of = kay.get("onceki_fiyat") or 0.0
                hc = kay.get("hacim") or 0.0
                deg = ((sf - of) / of) * 100.0 if (sf > 0 and of > 0) else 0.0
                tl_h = sf * hc
                if fk_aktif:
                    fk_v = kay.get("fk") or 999.0
                    uygun_prim = 1 if (-1.0 <= deg <= max_gunluk_getiri) else 0
                    return (uygun_prim, round(100.0 / max(float(fk_v), 1.0), 2), tl_h)
                return (1 if (0.2 <= deg <= max_gunluk_getiri) else 0, round(deg, 1), tl_h)

            hisseler = sorted(hisseler, key=_tv_guc_sirala_anahtar, reverse=True)

            elenen_adet = max(0, len(ham_liste) - len(hisseler))
            if elenen_adet > 0:
                st.write(
                    f"⚡ TradingView ön elemesiyle **{elenen_adet}** hisse anında elendi; "
                    f"kalan **{len(hisseler)}** güçlü aday 45'erli paketlerle taranıyor..."
                )
            else:
                st.write(f"📡 **{len(hisseler)}** hisse güç sırasıyla 45'erli paketler halinde taranıyor...")
            ilerleme = st.progress(0)

            ema21_ustu_sayac = 0
            gecerli_piyasa_sayac = 0
            sonuclar = []
            toplu_veri = {}
            toplam_aday_islem = max(len(hisseler), 1)
            islenen_sayac = 0

            def _paralel_hisse_tara(item_ikili):
                sembol, df_hisse = item_ikili
                ema21_durum = None
                try:
                    if len(df_hisse) >= 21:
                        son_kap = float(df_hisse["Close"].iat[-1])
                        ema21_val = float(
                            df_hisse["Close"].ewm(span=21, adjust=False).mean().iat[-1]
                        )
                        ema21_durum = son_kap > ema21_val
                except Exception:
                    pass

                satir_sonuc = None
                try:
                    satir_bilgi, _ = hisse_analiz_et(
                        sembol, df_hisse, temel_veriler,
                        filtre_uygula=True, ayarlar=tarama_ayarlar, tekil_mod=False,
                        endeks_degisim=xu_degisim,
                        sektor_degisimleri=sektor_degisim_haritasi,
                        api_url=harici_api_url
                    )
                    if satir_bilgi is not None:
                        sinyal_kontrol = str(satir_bilgi.get("Karar / Sinyal", ""))
                        if not (sadece_al_bolgesi and _sinyal_oncelik_puani(sinyal_kontrol) < 3.5):
                            satir_sonuc = satir_bilgi
                except Exception:
                    pass
                return sembol, df_hisse, ema21_durum, satir_sonuc

            for p_idx in range(0, len(hisseler), 45):
                paket = hisseler[p_idx:p_idx + 45]
                paket_veri = _piyasa_verisi_cek_önbellekli(tuple(paket), indirme_periyodu)

                with ThreadPoolExecutor(max_workers=2) as tarama_havuzu:
                    for sembol, df_h, ema21_durum, satir_sonuc in tarama_havuzu.map(
                        _paralel_hisse_tara, paket_veri.items()
                    ):
                        if ema21_durum is not None:
                            gecerli_piyasa_sayac += 1
                            if ema21_durum:
                                ema21_ustu_sayac += 1
                        if satir_sonuc is not None:
                            sonuclar.append(satir_sonuc)
                            if len(toplu_veri) < 35:
                                toplu_veri[sembol] = df_h.tail(120).copy()
                        elif len(toplu_veri) < 12 and len(df_h) >= 80:
                            toplu_veri[sembol] = df_h.tail(120).copy()

                paket_veri.clear()
                islenen_sayac = min(p_idx + len(paket), toplam_aday_islem)
                ilerleme.progress(min(islenen_sayac / toplam_aday_islem, 1.0))
                if (p_idx // 45) % 2 == 1:
                    gc.collect()

            if gecerli_piyasa_sayac == 0 and not sonuclar:
                durum_kutusu.update(label="⚠️ Veri sağlayıcı yanıt vermedi", state="error")
                st.error("⚠️ Veri sağlayıcı şu an yanıt vermiyor. 10 saniye sonra tekrar deneyin.")
                st.stop()

            tv_ort_ustu = 0
            tv_gecerli = 0
            if isinstance(temel_veriler, dict):
                for tv_k in temel_veriler.values():
                    if isinstance(tv_k, dict):
                        sf = tv_k.get("son_fiyat")
                        sm20 = tv_k.get("sma20")
                        if sf and sm20 and sf > 0 and sm20 > 0:
                            tv_gecerli += 1
                            if sf > sm20:
                                tv_ort_ustu += 1

            if tv_gecerli >= 200:
                st.session_state["piyasa_genisligi_yuzde"] = round(
                    (tv_ort_ustu / tv_gecerli) * 100.0, 1
                )
                st.session_state["piyasa_genisligi_detay"] = f"{tv_ort_ustu}/{tv_gecerli}"
            elif gecerli_piyasa_sayac > 0:
                st.session_state["piyasa_genisligi_yuzde"] = round(
                    (ema21_ustu_sayac / gecerli_piyasa_sayac) * 100.0, 1
                )
                st.session_state["piyasa_genisligi_detay"] = f"{ema21_ustu_sayac}/{gecerli_piyasa_sayac}"
# ==================== PARÇA 21 / 26 (KISIM B1 - v25.6 - İLK 15 ADAYDA 1H VWAP TEYİDİ) ====================
            if sonuclar:
                herhangi_sikisma_tarama = bool(sadece_sikisma or sadece_hacimli_sikisma)
                on_eleme_limiti = (
                    28 if (herhangi_sikisma_tarama or sadece_patlama)
                    else 15
                )
                kota_dilim = max(8, on_eleme_limiti // 3)
                st.write(
                    f"🔎 En güçlü **{min(len(sonuclar), on_eleme_limiti)}** "
                    "aday canlı fiyat, geçmiş karne ve 1 saatlik (1h) VWAP ile doğrulanıyor..."
                )

                df_tum_adaylar = pd.DataFrame(sonuclar)
                df_tum_adaylar["_oncelik"] = (
                    df_tum_adaylar["Karar / Sinyal"].apply(_sinyal_oncelik_puani)
                )
                df_tum_adaylar["_erken"] = (
                    df_tum_adaylar.apply(_erken_asama_adayi_mi, axis=1)
                )

                df_kalite_havuz = df_tum_adaylar.sort_values(
                    by=["_oncelik", "Kalite Endeksi", "Güven Puanı", "Skor"],
                    ascending=[False, False, False, False]
                ).head(kota_dilim)

                df_hacim_havuz = df_tum_adaylar.sort_values(
                    by=["_oncelik", "CMF Para Girişi", "Günlük (%)"],
                    ascending=[False, False, False]
                ).head(kota_dilim)

                if piyasa_rontgeni and not sadece_al_bolgesi:
                    df_bekle_havuz = df_tum_adaylar[
                        (df_tum_adaylar["_oncelik"] >= 2.0)
                        & (df_tum_adaylar["_oncelik"] < 3.5)
                    ].sort_values(
                        by=["Kalite Endeksi"], ascending=[False]
                    ).head(kota_dilim)

                    df_sat_havuz = df_tum_adaylar[
                        df_tum_adaylar["_oncelik"] < 2.0
                    ].sort_values(
                        by=["Hacim Oranı", "Günlük (%)"], ascending=[False, True]
                    ).head(kota_dilim)

                    havuz_listesi = [df_kalite_havuz, df_bekle_havuz, df_sat_havuz]
                else:
                    df_erken_havuz = df_tum_adaylar[
                        df_tum_adaylar["_erken"]
                    ].sort_values(
                        by=["_oncelik", "Kalite Endeksi", "CMF Para Girişi"],
                        ascending=[False, False, False]
                    ).head(kota_dilim)
                    havuz_listesi = [df_kalite_havuz, df_hacim_havuz, df_erken_havuz]

                df_on_eleme = (
                    pd.concat(havuz_listesi, ignore_index=True)
                    .drop_duplicates(subset=["Hisse"], keep="first")
                    .head(on_eleme_limiti)
                    .drop(columns=["_oncelik", "_erken"], errors="ignore")
                    .reset_index(drop=True)
                )

                def _hizli_canli_fiyat_guncelle(satir_dict):
                    kod_h = satir_dict["Hisse"]
                    sembol_yenile = f"{kod_h}.IS"
                    tr_son, _, _ = turk_kaynak_fiyat_getir(kod_h, harici_api_url)
                    if tr_son and float(tr_son) > 0:
                        canli_f = round(float(tr_son), 2)
                    else:
                        tv_kayit = temel_veriler.get(kod_h, {}) if isinstance(temel_veriler, dict) else {}
                        tv_son = tv_kayit.get("son_fiyat")
                        canli_f = round(float(tv_son), 2) if (tv_son and float(tv_son) > 0) else 0.0

                    islenmis_g_df = None
                    kaynak_df_tek = toplu_veri.get(sembol_yenile)
                    if kaynak_df_tek is None:
                        kaynak_df_tek = sembol_verisi_indir(kod_h, period=indirme_periyodu)

                    if kaynak_df_tek is not None:
                        guncel_satir, g_df = hisse_analiz_et(
                            sembol_yenile,
                            kaynak_df_tek,
                            temel_veriler,
                            filtre_uygula=False,
                            ayarlar=ayarlar_sozluk,
                            tekil_mod=True,
                            manuel_fiyat=canli_f,
                            endeks_degisim=xu_degisim,
                            sektor_degisimleri=sektor_degisim_haritasi,
                            api_url=harici_api_url
                        )
                        if guncel_satir is not None:
                            satir_dict.update(guncel_satir)
                            islenmis_g_df = g_df

                    karar_guncel = str(satir_dict.get("Karar / Sinyal", ""))
                    sp_guncel = str(satir_dict.get("Sıkışma / Patlama", ""))
                    canli_getiri = float(satir_dict.get("Günlük (%)", 0.0))

                    if (
                        not piyasa_rontgeni
                        and not dip_donus_modu
                        and (vade_secimi == "Günlük Al-Sat" or sadece_patlama)
                    ):
                        _, _, onay_1s, var_1s, _, _, rsi_1s, _, svwap_1s = (
                            gun_ici_coklu_onay_kontrol_et(kod_h, sadece_1h=True)
                        )
                        guncel_f_kontrol = float(satir_dict.get("Güncel Fiyat") or 0.0)
                        if var_1s and (not onay_1s or rsi_1s > 75.0):
                            return None, None
                        if svwap_1s > 0 and guncel_f_kontrol < (svwap_1s * 0.997):
                            return None, None

                    if herhangi_sikisma_tarama and (
                        "SIKIŞTI" not in sp_guncel
                        and "SIKIŞTI" not in karar_guncel
                        and "PATLAMA" not in sp_guncel
                        and "PATLAMA" not in karar_guncel
                    ):
                        return None, None

                    if sadece_patlama:
                        if "PATLAMA" not in sp_guncel and "PATLAMA" not in karar_guncel:
                            return None, None
                        min_p_esik = 0.35 if xu_degisim <= -0.80 else 0.50
                        if canli_getiri < min_p_esik or canli_getiri > 4.50:
                            return None, None

                    if not piyasa_rontgeni and not herhangi_sikisma_tarama and not sadece_patlama:
                        olumsuz_etiketler = (
                            "BÖLÜNME", "AŞAĞI KIRILIM", "AŞAĞI YÖNLÜ",
                            "ANA TREND AŞAĞI", "DESTEK KAYBI", "SATILABİLİR",
                            "UYGUN DEĞİL", "AŞAĞI PATLAMA"
                        )
                        if any(etk in karar_guncel for etk in olumsuz_etiketler):
                            return None, None

                        if momentum_avcisi:
                            if canli_getiri < 1.10 or canli_getiri > 4.80:
                                return None, None
                        else:
                            if vade_secimi == "Günlük Al-Sat" and (
                                canli_getiri < -0.60 or canli_getiri > (max_gunluk_getiri + 0.50)
                            ):
                                return None, None
                            if vade_secimi == "Orta Vade" and canli_getiri <= -3.5:
                                return None, None

                    return satir_dict, islenmis_g_df   
# ==================== PARÇA 21 / 26 (KISIM B2-1 - 1. YARI - GÜNCEL v23.1) ====================
                aday_listesi = df_on_eleme.to_dict("records")
                dogrulama_baslangic = time.time()
                with ThreadPoolExecutor(max_workers=3) as havuz:
                    ham_sonuclar = list(
                        havuz.map(_hizli_canli_fiyat_guncelle, aday_listesi)
                    )
                dogrulama_suresi = round(time.time() - dogrulama_baslangic, 1)

                guncel_sonuclar = []
                dogrulanmis_df_haritasi = {}
                for s_dict, g_df in ham_sonuclar:
                    if s_dict is not None:
                        guncel_sonuclar.append(s_dict)
                        if g_df is not None:
                            dogrulanmis_df_haritasi[f"{s_dict['Hisse']}.IS"] = g_df

                if sadece_al_bolgesi:
                    guncel_sonuclar = [
                        s for s in guncel_sonuclar
                        if _sinyal_oncelik_puani(s.get("Karar / Sinyal", "")) >= 3.5
                    ]

                if herhangi_sikisma_tarama and not sadece_patlama:
                    guncel_sonuclar = [
                        s for s in guncel_sonuclar
                        if (
                            "YUKARI PATLAMA BEKLİYOR" in str(s.get("Karar / Sinyal", ""))
                            or "YUKARI EĞİLİMLİ" in str(s.get("Karar / Sinyal", ""))
                            or "YUKARI DÖNÜŞ ADAYI" in str(s.get("Karar / Sinyal", ""))
                            or "PATLAMA" in str(s.get("Karar / Sinyal", ""))
                        )
                        and "Düşüş Riski" not in str(s.get("Karar / Sinyal", ""))
                    ]

                yedek_yakin_modu = False
                if not guncel_sonuclar and not df_on_eleme.empty:
                    yedek_yakin_modu = True
                    df_yedek = df_on_eleme.copy()
                    df_yedek["_oncelik"] = df_yedek["Karar / Sinyal"].apply(_sinyal_oncelik_puani)
                    df_yedek = df_yedek.sort_values(
                        by=["_oncelik", "Kalite Endeksi", "Skor"],
                        ascending=[False, False, False]
                    ).head(8).drop(columns=["_oncelik"])
                    if not df_yedek.empty:
                        guncel_sonuclar = df_yedek.to_dict("records")
                        for y_item in guncel_sonuclar:
                            y_item["Robot Özeti"] = (
                                "⚠️ YAKIN ADAY (En Güçlü Teknik Görünüm): " + str(y_item.get("Robot Özeti", ""))
                            ) 
# ==================== PARÇA 21 / 26 (KISIM B2-1 - 2. YARI - v25.0 - GERÇEK ANALİST DİSİPLİNİ) ====================
                if guncel_sonuclar:
                    df_sonuc = pd.DataFrame(guncel_sonuclar)
                    df_sonuc["_oncelik"] = df_sonuc["Karar / Sinyal"].apply(
                        _sinyal_oncelik_puani
                    )
                    if piyasa_rontgeni and not sadece_al_bolgesi and not herhangi_sikisma_tarama:
                        df_al = df_sonuc[df_sonuc["_oncelik"] >= 3.5].sort_values(
                            by=["_oncelik", "Kalite Endeksi"],
                            ascending=[False, False]
                        ).head(5)
                        df_bekle = df_sonuc[
                            (df_sonuc["_oncelik"] >= 2.0)
                            & (df_sonuc["_oncelik"] < 3.5)
                        ].sort_values(
                            by=["Kalite Endeksi"], ascending=[False]
                        ).head(5)
                        df_sat = df_sonuc[df_sonuc["_oncelik"] < 2.0].sort_values(
                            by=["Günlük (%)"], ascending=[True]
                        ).head(5)
                        df_sonuc = (
                            pd.concat([df_al, df_bekle, df_sat], ignore_index=True)
                            .drop_duplicates(subset=["Hisse"], keep="first")
                            .drop(columns=["_oncelik"])
                            .head(maks_aday_sayisi)
                            .reset_index(drop=True)
                        )
                    elif herhangi_sikisma_tarama:
                        df_sonuc["_sikisma_grup"] = df_sonuc["Karar / Sinyal"].apply(
                            lambda m: 2 if "PATLAMA" in str(m) else 1
                        )
                        df_sonuc["_sinyal_x"] = (
                            df_sonuc["Karar / Sinyal"]
                            .astype(str)
                            .str.extract(r"\((\d+(?:\.\d+)?)x\)", expand=False)
                            .astype(float)
                            .fillna(0.0)
                        )
                        df_sonuc = (
                            df_sonuc.sort_values(
                                by=["_sikisma_grup", "_sinyal_x", "Kalite Endeksi", "Skor"],
                                ascending=[False, False, False, False]
                            )
                            .drop(columns=["_oncelik", "_sikisma_grup", "_sinyal_x"])
                            .head(maks_aday_sayisi)
                            .reset_index(drop=True)
                        )
                    else:
                        df_sonuc = (
                            df_sonuc.sort_values(
                                by=["_oncelik", "Kalite Endeksi", "Güven Puanı", "Skor"],
                                ascending=[False, False, False, False]
                            )
                            .drop(columns=["_oncelik"])
                            .head(maks_aday_sayisi)
                            .reset_index(drop=True)
                        )

                    grafik_sutunlar = [
                        "Open", "High", "Low", "Close", "Volume",
                        "ST", "EMA21", "IZ_STOP", "PSAR", "SMA50", "SMA200"
                    ]
                    secili_grafikler = {}
                    for _, g_satir in df_sonuc.head(grafik_sayisi).iterrows():
                        g_sembol = f"{g_satir.get('Hisse')}.IS"
                        kaynak_g = dogrulanmis_df_haritasi.get(g_sembol)
                        if kaynak_g is None:
                            kaynak_g = toplu_veri.get(g_sembol)
                        if kaynak_g is not None:
                            mevcut_kol = [c for c in grafik_sutunlar if c in kaynak_g.columns]
                            secili_grafikler[g_sembol] = kaynak_g[mevcut_kol].tail(65).copy()

                    dogrulanmis_df_haritasi.clear()
                    st.session_state["tarama_son_df"] = df_sonuc
                    st.session_state["tarama_son_grafikler"] = secili_grafikler
                    st.session_state["tarama_son_toplam"] = gecerli_piyasa_sayac
                    st.session_state["tarama_son_vade"] = vade_secimi
                    toplu_veri.clear()
                    durum_kutusu.update(
                        label=f"✅ Analist taraması tamamlandı! ({dogrulama_suresi} sn)",
                        state="complete",
                        expanded=False
                    )
                    gc.collect()
                else:
                    dogrulanmis_df_haritasi.clear()
                    toplu_veri.clear()
                    st.session_state.pop("tarama_son_df", None)
                    st.session_state.pop("tarama_son_grafikler", None)
                    durum_kutusu.update(
                        label=f"ℹ️ Seçili stratejiye uygun onaylı kurulum bulunamadı ({dogrulama_suresi} sn)",
                        state="complete",
                        expanded=False
                    )
                    gc.collect()
                    st.info(
                        "📊 **Analist Notu:** Mevcut piyasa koşullarında bu stratejinin "
                        "tüm teknik şartlarını aynı anda karşılayan onaylı bir hisse oluşmamış. "
                        "Baskılı piyasa günlerinde **'🔄 Dip Dönüş & Uyumsuzluk'** veya "
                        "**'💎 Değer & Kârlılık'** stratejisini deneyebilirsiniz."
                    )
            else:
                toplu_veri.clear()
                st.session_state.pop("tarama_son_df", None)
                st.session_state.pop("tarama_son_grafikler", None)
                durum_kutusu.update(
                    label="ℹ️ Seçili stratejiye uygun onaylı kurulum bulunamadı",
                    state="complete",
                    expanded=False
                )
                gc.collect()
                st.info(
                    f"📊 **Analist Notu:** Taranan **{gecerli_piyasa_sayac}** hisse içinde "
                    "seçili stratejinin teknik ve temel kriterlerini karşılayan onaylı kurulum bulunamadı. "
                    "Alternatif olarak **'🔄 Dip Dönüş & Uyumsuzluk'** veya **'💎 Değer & Kârlılık'** "
                    "stratejisine geçebilirsiniz."
                )                         
# ==================== PARÇA 21 / 26 (KISIM B2-2 - v25.6 - SON 20/50/100 İŞLEM KARNE ÖZETİ) ====================
    st.caption(
        "Not: Teknik uyum/güven puanı geçmişte kalibre edilmiş başarı "
        "olasılığı değildir. Canlı seans verileri geçici olabilir."
    )

    if "piyasa_genisligi_yuzde" in st.session_state:
        pg_yuzde = st.session_state["piyasa_genisligi_yuzde"]
        pg_detay = st.session_state.get("piyasa_genisligi_detay", "")
        if pg_yuzde >= 60.0:
            st.info(
                f"🌡️ **Piyasa Genişliği (Isı Ölçer):** Hisselerin "
                f"**%{pg_yuzde}**'i ({pg_detay}) 21 günlük ortalamasının "
                "üzerinde — **Geniş Tabanlı Ralli Ortamı**"
            )
        elif pg_yuzde >= 40.0:
            st.warning(
                f"🌡️ **Piyasa Genişliği (Isı Ölçer):** Hisselerin "
                f"**%{pg_yuzde}**'i ({pg_detay}) 21 günlük ortalamasının "
                "üzerinde — **Dengeli / Seçici Piyasa**"
            )
        else:
            st.error(
                f"🌡️ **Piyasa Genişliği (Isı Ölçer):** Hisselerin yalnızca "
                f"**%{pg_yuzde}**'i ({pg_detay}) 21 günlük ortalamasının "
                "üzerinde — **Genel Baskı Var, Seçici Olun**"
            )

    if (
        "tarama_son_df" in st.session_state
        and not st.session_state["tarama_son_df"].empty
    ):
        df_sonuc = st.session_state["tarama_son_df"]
        grafikler = st.session_state.get("tarama_son_grafikler", {})
        t_toplam = st.session_state.get("tarama_son_toplam", len(df_sonuc))
        t_vade = st.session_state.get("tarama_son_vade", vade_secimi)

        st.success(
            f"Tarama tamamlandı! ({t_toplam} hisse tarandı) **{t_vade}** "
            f"için en net **{len(df_sonuc)}** sonuç listelendi."
        )
        df_tam_hazir = tablo_stil_uygula(df_sonuc)
        st.dataframe(
            tablo_sade_gorunum_al(df_tam_hazir),
            use_container_width=True,
            hide_index=True,
            column_config=sutun_ayarlari_getir()
        )

        # Stratejinin Son 20 / 50 / 100 İşlem Başarı Özeti
        karne_kayitlar = []
        for _, r_k in df_sonuc.iterrows():
            m_k = re.search(r"\((\d+)/(\d+)\)", str(r_k.get("Geçmiş Başarı", "")))
            if m_k:
                karne_kayitlar.append((int(m_k.group(1)), int(m_k.group(2))))

        if karne_kayitlar:
            def _dilim_basari_hesapla(hedef_islem):
                top_bas, top_isl = 0, 0
                for b_s, t_s in karne_kayitlar:
                    if top_isl >= hedef_islem:
                        break
                    alinan = min(t_s, hedef_islem - top_isl)
                    oran_h = b_s / max(t_s, 1)
                    top_bas += round(alinan * oran_h)
                    top_isl += alinan
                yuzde = (top_bas / top_isl * 100.0) if top_isl > 0 else 0.0
                return top_bas, top_isl, yuzde

            b20, t20, y20 = _dilim_basari_hesapla(20)
            b50, t50, y50 = _dilim_basari_hesapla(50)
            b100, t100, y100 = _dilim_basari_hesapla(100)
            ort_sinyal_g = pd.to_numeric(df_sonuc.get("Ort. Sinyal Getiri (%)"), errors="coerce").mean()

            km1, km2, km3, km4 = st.columns(4)
            km1.metric("📊 Son 20 Sinyal Başarısı", f"%{y20:.1f}" if t20 > 0 else "-", f"{b20}/{t20} İşlem" if t20 > 0 else None)
            km2.metric("📈 Son 50 Sinyal Başarısı", f"%{y50:.1f}" if t50 > 0 else "-", f"{b50}/{t50} İşlem" if t50 > 0 else None)
            km3.metric("🏆 Son 100 Sinyal Başarısı", f"%{y100:.1f}" if t100 > 0 else "-", f"{b100}/{t100} İşlem" if t100 > 0 else None)
            km4.metric("💰 Ort. Geçmiş Sinyal Getirisi", f"%{ort_sinyal_g:+.2f}" if pd.notna(ort_sinyal_g) else "-")

        pt1, pt2 = st.columns((2, 1.5))
        with pt1:
            eklenecek_tarama_kod = st.selectbox(
                "Portföye Aktarılacak Tarama Hissesi",
                options=df_sonuc["Hisse"].tolist(),
                key="tarama_portfoy_sec"
            )
        with pt2:
            st.write("")
            st.write("")
            if st.button(
                "➕ Seçili Hisseyi Önerilen Lot ile Portföye Ekle",
                use_container_width=True,
                key="tarama_portfoy_ekle_btn"
            ):
                sec_satir = df_sonuc[
                    df_sonuc["Hisse"] == eklenecek_tarama_kod
                ].iloc[0]
                if int(sec_satir.get("Önerilen Lot") or 0) <= 0:
                    st.warning(
                        f"⚠️ **{eklenecek_tarama_kod}** şu an **BEKLE / "
                        "UYGUN DEĞİL** sınıfında olduğu için eklenmedi."
                    )
                else:
                    bilgi_msg = portfoye_hizli_ekle(
                        eklenecek_tarama_kod,
                        sec_satir.get("Güncel Fiyat"),
                        sec_satir.get("Önerilen Lot"),
                        sec_satir.get("Hedef 1"),
                        sec_satir.get("Stop-Loss")
                    )
                    st.toast(bilgi_msg)
                    st.success(bilgi_msg)

        robot_yorumlari_genis_goster(
            df_sonuc,
            baslik="🤖 Robotun Sade Karar ve Yorum Kartları"
        )

        with st.expander(
            "📊 27 İndikatörün Detaylı Rakamsal Tablosunu Göster",
            expanded=False
        ):
            st.dataframe(
                df_tam_hazir,
                use_container_width=True,
                hide_index=True,
                column_config=sutun_ayarlari_getir()
            )

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            tablo_sutun_sirala(df_sonuc).to_excel(
                writer, index=False, sheet_name='BIST_Elit_Tarama'
            )
        st.download_button(
            "📥 Excel Olarak İndir",
            data=buffer.getvalue(),
            file_name="unalin_bist_robotu_pro_v25_6_tarama.xlsx",
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            key="tarama_excel_btn"
        )

        haftalik_grafik_aktif = t_vade in ("Orta Vade", "Uzun Vade")
        adet = min(grafik_sayisi, len(df_sonuc))
        with st.expander(
            f"📊 En Yüksek Kalite Endeksli İlk {adet} Hisse Grafiğini Aç (PC Hız Korumalı)",
            expanded=False
        ):
            for idx, satir in df_sonuc.head(grafik_sayisi).iterrows():
                sembol_tam = f"{satir.get('Hisse')}.IS"
                if grafikler.get(sembol_tam) is not None:
                    st.plotly_chart(
                        grafik_ciz(
                            sembol_tam,
                            grafikler.get(sembol_tam),
                            satir,
                            idx + 1,
                            haftalik_mod=haftalik_grafik_aktif
                        ),
                        use_container_width=True,
                        config={"scrollZoom": True, "displayModeBar": True},
                        key=f"tarama_grafik_{idx}_{satir.get('Hisse')}"
                    )
# ==================== PARÇA 22 / 26 (KISIM 1 - GÜNCEL v25.9 - HIZLI ORTA/UZUN VADE VERİ) ====================
with sekme3:
    st.subheader(
        "🎯 Tekil Hisse Al / Sat / Tut ve Stop-Loss Sorgulama"
    )
    col_t1, col_t2, col_t3, col_t4, col_t5 = st.columns(
        (1.8, 1.3, 1.2, 1.2, 1)
    )
    with col_t1:
        default_idx = (
            hisse_secenekleri.index("TUPRS")
            if "TUPRS" in hisse_secenekleri else 0
        )
        secili_kod = st.selectbox(
            "Listeden Hisse Seçin",
            options=hisse_secenekleri,
            index=default_idx,
            key="tekil_hisse_sec"
        )
        manuel_kod = st.text_input(
            "Listede yoksa hisse kodunu buraya yazın",
            value="",
            placeholder="Örn: ALTNY, IZENR, CATES",
            key="tekil_hisse_manuel"
        )
        tek_kod = manuel_kod.strip().upper() if manuel_kod.strip() else secili_kod
    with col_t2:
        vade_opsiyonlar = ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"]
        varsayilan_vade_idx = (
            vade_opsiyonlar.index(vade_secimi)
            if vade_secimi in vade_opsiyonlar else 0
        )
        tek_vade = st.selectbox(
            "Analiz Vadesi",
            vade_opsiyonlar,
            index=varsayilan_vade_idx,
            key="tek_vade"
        )
    with col_t3:
        banka_fiyat_str = st.text_input(
            "Banka Fiyatı (Opsiyonel)", value="",
            placeholder="Anlık aracı kurum fiyatı",
            key="tekil_banka_fiyat"
        ).strip()
    with col_t4:
        kisisel_maliyet_str = st.text_input(
            "Elimdeki Maliyet (₺)", value="",
            placeholder="Varsa yazın",
            key="tekil_kisisel_maliyet"
        ).strip()
    with col_t5:
        st.write("")
        st.write("")
        tek_buton = st.button(
            "🔎 Analiz Et", use_container_width=True,
            key="tekil_analiz_btn"
        )

    if tek_buton:
        turk_kaynak_fiyat_getir.clear()
        st.session_state["tekil_aktif_kod"] = tek_kod
        if banka_fiyat_str:
            st.session_state[f"kayitli_banka_fiyat_{tek_kod}"] = banka_fiyat_str
        else:
            st.session_state.pop(f"kayitli_banka_fiyat_{tek_kod}", None)

    calisacak_tek_kod = (
        tek_kod if tek_buton
        else st.session_state.get("tekil_aktif_kod", "")
    )

    if calisacak_tek_kod:
        temiz_tek = str(calisacak_tek_kod).strip().upper().replace(".IS", "")
        temiz_tek = re.sub(r"[^A-Z0-9]", "", temiz_tek)
        if not temiz_tek:
            st.error("Geçerli bir BIST hisse kodu girin.")
            st.stop()
        sembol_tek = f"{temiz_tek}.IS"
        etkin_banka_str = (
            banka_fiyat_str
            if banka_fiyat_str
            else st.session_state.get(f"kayitli_banka_fiyat_{temiz_tek}", "")
        )
        try:
            banka_fiyat = (
                float(etkin_banka_str.replace(",", "."))
                if etkin_banka_str
                else 0.0
            )
        except Exception:
            banka_fiyat = 0.0

        try:
            kisisel_maliyet = (
                float(kisisel_maliyet_str.replace(",", "."))
                if kisisel_maliyet_str
                else 0.0
            )
        except Exception:
            kisisel_maliyet = 0.0

        with st.spinner(
            f"{temiz_tek} verileri 27 indikatör ve bilanço oranlarıyla değerlendiriliyor..."
        ):
            _, temel_veriler = liste_getir()
            tek_periyot = "5y" if tek_vade == "Uzun Vade" else "2y"
            tek_veri = sembol_verisi_indir(temiz_tek, period=tek_periyot)
            tek_ayar = {
                'vade': tek_vade,
                'max_gunluk_getiri': st.session_state.get("tarama_max_gunluk_slider", 4.2),
                'momentum_avcisi': st.session_state.get("tarama_momentum_avcisi_chk", False),
                'kisisel_maliyet': kisisel_maliyet,
                'toplam_sermaye': toplam_sermaye_input,
                'risk_yuzde': risk_yuzde_input
            }
            bilgi, islenmis_df = hisse_analiz_et(
                sembol_tek,
                tek_veri,
                temel_veriler,
                filtre_uygula=False,
                ayarlar=tek_ayar,
                tekil_mod=True,
                manuel_fiyat=banka_fiyat,
                endeks_degisim=xu_degisim,
                sektor_degisimleri=sektor_degisim_haritasi,
                api_url=harici_api_url
            )
# ==================== PARÇA 22 / 26 (KISIM 2A - GÜNCEL v26.3 - POZİTİF TREND MAVİ KUTU) ====================
            if bilgi is not None:
                ozet_txt = bilgi.get("Robot Özeti")
                sinyal_durum = str(bilgi.get("Karar / Sinyal", ""))
                ust_mesaj = f"**{temiz_tek}** ({tek_vade}) — {ozet_txt}"

                satis_uyarisi_var = bool(
                    "AŞAĞI KIRILIM" in sinyal_durum
                    or "DESTEK KAYBI" in sinyal_durum
                    or "UYGUN DEĞİL" in sinyal_durum
                    or "SATILABİLİR" in sinyal_durum
                    or "SERT DÜŞÜŞ" in sinyal_durum
                )

                pozitif_trend_izleme = bool(
                    (
                        "TREND POZİTİF" in sinyal_durum
                        or "YÜKSELİŞ SÜRÜYOR" in sinyal_durum
                    )
                    and not satis_uyarisi_var
                )

                if satis_uyarisi_var:
                    st.error(f"❌ {ust_mesaj}")
                elif (
                    (
                        "ALINABİLİR" in sinyal_durum
                        or "DİREKT AL" in sinyal_durum
                        or "GÜÇLÜ AL" in sinyal_durum
                        or "POZİSYONU TUT" in sinyal_durum
                        or "RALLİ / TAVAN AKIŞI" in sinyal_durum
                    )
                    and "TEMKİNLİ" not in sinyal_durum
                ):
                    st.success(f"✅ {ust_mesaj}")
                elif pozitif_trend_izleme:
                    st.info(f"📈 {ust_mesaj}")
                else:
                    st.warning(f"⚠️ {ust_mesaj}")

                if kisisel_maliyet > 0:
                    g_fiyat = float(bilgi.get("Güncel Fiyat") or 0)
                    t_stop = float(bilgi.get("Stop-Loss") or 0)
                    iz_st = float(bilgi.get("İz Süren Stop") or 0)
                    h1_f = float(bilgi.get("Hedef 1") or 0)
                    kz_orani = (
                        ((g_fiyat - kisisel_maliyet) / kisisel_maliyet)
                        * 100.0
                    )
                    if g_fiyat < t_stop:
                        st.error(
                            f"💼 **Kişisel Pozisyon Yorumu "
                            f"({kisisel_maliyet:.2f} ₺ Maliyet | "
                            f"%{kz_orani:+.2f}):** Fiyat ({g_fiyat:.2f} ₺) "
                            f"teknik stop-loss ({t_stop:.2f} ₺) seviyesinin "
                            f"altında; zararı büyütmemek için pozisyonu "
                            f"kapatmayı veya azaltmayı değerlendirin."
                        )
                    elif satis_uyarisi_var:
                        stop_mesafe = (
                            ((g_fiyat - t_stop) / g_fiyat) * 100.0
                            if g_fiyat > 0
                            else 0.0
                        )
                        st.error(
                            f"💼 **Kişisel Pozisyon Yorumu "
                            f"({kisisel_maliyet:.2f} ₺ Maliyet | "
                            f"%{kz_orani:+.2f}):** Ana stop (**{t_stop:.2f} ₺**, "
                            f"uzaklık %{stop_mesafe:.1f}) henüz kırılmadı ancak "
                            f"gün içi satış baskısı ve aşağı dönüş sinyali "
                            f"nedeniyle riski büyütmemek için pozisyonu "
                            f"kademeli azaltmayı değerlendirin."
                        )
                    elif kz_orani >= 5.0 and iz_st > kisisel_maliyet:
                        st.success(
                            f"💼 **Kişisel Pozisyon Yorumu "
                            f"({kisisel_maliyet:.2f} ₺ Maliyet | "
                            f"+%{kz_orani:.2f} Kâr):** Güzel kârdasınız! "
                            f"Stop seviyenizi maliyetinizin üzerine "
                            f"({iz_st:.2f} ₺) çekerek kârınızı garanti "
                            f"altına alabilirsiniz. İlk ana hedef: "
                            f"**{h1_f:.2f} ₺**."
                        )
                    elif kz_orani >= 0:
                        st.info(
                            f"💼 **Kişisel Pozisyon Yorumu "
                            f"({kisisel_maliyet:.2f} ₺ Maliyet | "
                            f"+%{kz_orani:.2f}):** Pozisyonunuz kârda ve "
                            f"trend korunuyor. Stop-loss seviyesi olarak "
                            f"**{t_stop:.2f} ₺**, ilk kâr al hedefi olarak "
                            f"**{h1_f:.2f} ₺** izlenebilir."
                        )
                    else:
                        stop_mesafe = (
                            ((g_fiyat - t_stop) / g_fiyat) * 100.0
                            if g_fiyat > 0
                            else 0.0
                        )
                        st.warning(
                            f"💼 **Kişisel Pozisyon Yorumu "
                            f"({kisisel_maliyet:.2f} ₺ Maliyet | "
                            f"%{kz_orani:.2f} Zarar):** Maliyetinizin "
                            f"altındasınız ancak ana destek "
                            f"(**{t_stop:.2f} ₺**, uzaklık %{stop_mesafe:.1f}) "
                            f"henüz kırılmadı. Bu seviye korundukça "
                            f"sabırlı olunabilir."
                        )

                satis_plani_tek = bilgi.get("Kademeli Satış Planı", "")
                if kisisel_maliyet > 0 and ("POZİSYONU TUT" in sinyal_durum or "RALLİ / TAVAN AKIŞI" in sinyal_durum):
                    st.success(
                        f"🛡️ **Pozisyon Koruma Planı:** Mevcut pozisyonunuzu koruyun; "
                        f"İz Süren Stop (**{bilgi.get('İz Süren Stop')} ₺**) kırılmadıkça satış önerilmez."
                    )
                elif satis_plani_tek and satis_plani_tek != "Pozisyon Önerilmiyor":
                    if "📥" in satis_plani_tek:
                        st.success(
                            f"📋 **Kademeli Alım Planı:** {satis_plani_tek}"
                        )
                    elif "📤" in satis_plani_tek:
                        st.error(
                            f"📋 **{satis_plani_tek}**"
                        )
                    else:
                        st.info(f"📋 **İşlem Durumu:** {satis_plani_tek}")

                onerilen_lot_sayi = int(bilgi.get("Önerilen Lot") or 0)
                if onerilen_lot_sayi > 0 and kisisel_maliyet <= 0:
                    if st.button(
                        f"➕ {temiz_tek} Hissesini Önerilen Lot "
                        f"({onerilen_lot_sayi} Lot) ile Portföye Ekle",
                        use_container_width=True,
                        key=f"tekil_portfoy_ekle_{temiz_tek}"
                    ):
                        ekle_msg = portfoye_hizli_ekle(
                            temiz_tek,
                            bilgi.get("Güncel Fiyat"),
                            onerilen_lot_sayi,
                            bilgi.get("Hedef 1"),
                            bilgi.get("Stop-Loss")
                        )
                        st.toast(ekle_msg)
                        st.success(ekle_msg)
# ==================== PARÇA 22 / 26 (KISIM 2B - GÜNCEL v14.9 - PC & MOBİL TAM UYUM) ====================
                m1, m2, m3, m4, m5, m6 = st.columns((1.1, 1.3, 0.85, 1.05, 0.95, 0.95))
                with m1:
                    fiyat_karti_goster(
                        "Güncel Fiyat",
                        bilgi.get('Güncel Fiyat'),
                        bilgi.get('Günlük (%)'),
                        bilgi.get('Önceki Fiyat')
                    )
                with m2:
                    sinyal_karti_goster(
                        "Net Karar",
                        bilgi.get('Karar / Sinyal')
                    )
                m3.metric(
                    "Önerilen Lot",
                    f"{bilgi.get('Önerilen Lot')} Lot"
                )
                bilanco_kisa = pc_simge_duzelt(
                    str(bilgi.get('Bilanço Durumu') or '-')
                    .replace("Normal", "Norm.")
                    .replace("Güçlü", "Güç.")
                )
                m4.metric(
                    "F/K | Bilanço",
                    f"{bilgi.get('F/K') or '-'} | {bilanco_kisa}"
                )
                m5.metric(
                    "Stop-Loss",
                    f"{bilgi.get('Stop-Loss')} ₺"
                )
                m6.metric(
                    "İz Süren Stop",
                    pc_simge_duzelt(bilgi.get("İz Süren Stop Metin", f"{bilgi.get('İz Süren Stop')} ₺"))
                )

                c1, c2, c3, c4 = st.columns(4)
                al_bolge_deger = pc_simge_duzelt(bilgi.get('Al Bölgesi', ''))

                if al_bolge_deger == "Alım Uygun Değil" or "Tekrar Kontrol" in str(al_bolge_deger):
                    c1.error(f"🚫 **Alım Yok** | {al_bolge_deger}")
                elif ("ALINABİLİR" in sinyal_durum or "DİREKT AL" in sinyal_durum or "GÜÇLÜ AL" in sinyal_durum) and "SATILABİLİR" not in sinyal_durum:
                    c1.success(f"● **Al Bölgesi:** {al_bolge_deger} ₺")
                else:
                    c1.warning(f"● **Destek İzleme Bölgesi:** {al_bolge_deger} ₺")

                c2.warning(
                    "🎯 **Hedef 1:** "
                    f"{bilgi.get('Hedef 1')} ₺ | "
                    f"R/Ö: {bilgi.get('Risk/Ödül')}"
                )
                c3.error(
                    "▲ **Hedef 2:** "
                    f"{bilgi.get('Hedef 2')} ₺"
                )

                sektor_str = str(bilgi.get('Sektör Gücü (%)', ''))
                uyum_str = pc_simge_duzelt(str(bilgi.get('Uyumsuzluk', '')))
                c4_metin = f"📊 **Sektör & Uyumsuzluk:** {sektor_str} | {uyum_str}"
                if "Negatif Uyumsuzluk" in uyum_str or (": -" in sektor_str and "Pozitif Uyumsuzluk" not in uyum_str):
                    c4.error(c4_metin)
                elif ": -" in sektor_str or "Veri Yok" in sektor_str:
                    c4.warning(c4_metin)
                else:
                    c4.success(c4_metin)

                kap_haberler = son_kap_haberleri_getir(temiz_tek, adet=2)
                with st.expander(f"📰 {temiz_tek} — Öne Çıkan Son 2 KAP Bildirimi", expanded=True):
                    if kap_haberler:
                        for hb in kap_haberler:
                            tarih_etiket = f"**[{hb['tarih']}]** " if hb.get("tarih") else ""
                            st.markdown(f"• {tarih_etiket}{hb['baslik']}")
                    else:
                        st.caption("Bu hisse için şu an öne çıkan güncel KAP bildirimi bulunamadı.")

                df_tek_tam = tablo_stil_uygula(
                    pd.DataFrame([bilgi])
                ).drop(columns=["Sıra"], errors="ignore")
                st.dataframe(
                    tablo_sade_gorunum_al(df_tek_tam),
                    use_container_width=True,
                    hide_index=True,
                    column_config=sutun_ayarlari_getir()
                )
                robot_yorumlari_genis_goster(
                    df_tek_tam,
                    baslik=f"🤖 {temiz_tek} — Sade Karar ve Yorum Kartı"
                )
                with st.expander("📊 27 İndikatörün Detaylı Rakamsal Tablosunu Göster (İsteğe Bağlı)", expanded=False):
                    st.dataframe(
                        df_tek_tam,
                        use_container_width=True,
                        hide_index=True,
                        column_config=sutun_ayarlari_getir()
                    )

                tek_haftalik_grafik = st.toggle(
                    "📅 Grafiği Haftalık Mum (1W) Olarak Göster",
                    value=(tek_vade in ("Orta Vade", "Uzun Vade")),
                    key="tekil_haftalik_grafik_toggle"
                )
                st.plotly_chart(
                    grafik_ciz(
                        sembol_tek,
                        islenmis_df,
                        bilgi,
                        1,
                        haftalik_mod=tek_haftalik_grafik
                    ),
                    use_container_width=True,
                    config={"scrollZoom": True, "displayModeBar": True},
                    key=f"tekil_ana_grafik_{temiz_tek}"
                )
            else:
                st.error(
                    f"'{temiz_tek}' için analiz verisi alınamadı veya "
                    "seçilen vade için yeterli geçmiş bulunamadı. "
                    "Kodu (IS olmadan) kontrol edin; yeni işlem görmeye başlayan "
                    "hisselerde 200 günlük veri henüz oluşmamış olabilir."
                )
# ==================== PARÇA 23 / 26 (GÜNCEL v14.9 - PC & MOBİL UYUMLU KIYASLAMA) ====================
with sekme4:
    st.subheader("⚖️ Çoklu Hisse Kıyaslama")
    col_k1, col_k2, col_k3 = st.columns((2.5, 1.5, 1))
    with col_k1:
        varsayilan_kiyas = [
            h for h in ("THYAO", "ASELS", "TUPRS")
            if h in hisse_secenekleri
        ]
        kiyas_secim = st.multiselect(
            "Kıyaslanacak Hisseleri Seçin (2 - 6 Hisse)",
            options=hisse_secenekleri,
            default=varsayilan_kiyas,
            max_selections=6,
            key="kiyas_hisse_sec"
        )
    with col_k2:
        kiyas_vade = st.selectbox(
            "Kıyaslama Vadesi",
            ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"],
            index=1,
            key="kiyas_vade_sec"
        )
    with col_k3:
        st.write("")
        st.write("")
        kiyas_btn = st.button(
            "⚖️ Kıyasla",
            use_container_width=True,
            key="kiyas_baslat_btn"
        )

    if kiyas_btn:
        if len(kiyas_secim) < 2:
            st.warning("Lütfen kıyaslamak için en az 2 hisse seçin.")
        else:
            with st.spinner("Seçilen hisseler güncel kaynaklar ve çoklu göstergelerle karşılaştırılıyor..."):
                _, temel_veriler = liste_getir()
                kiyas_periyot = (
                    "5y" if kiyas_vade == "Uzun Vade"
                    else ("3y" if kiyas_vade == "Orta Vade" else "2y")
                )

                def _tek_kiyas_islem(kod_k):
                    sembol_k = f"{kod_k}.IS"
                    veri_k = sembol_verisi_indir(kod_k, period=kiyas_periyot)
                    bilgi_k, df_k = hisse_analiz_et(
                        sembol_k,
                        veri_k,
                        temel_veriler,
                        filtre_uygula=False,
                        ayarlar={
                            'vade': kiyas_vade,
                            'toplam_sermaye': toplam_sermaye_input,
                            'risk_yuzde': risk_yuzde_input
                        },
                        tekil_mod=True,
                        endeks_degisim=xu_degisim,
                        sektor_degisimleri=sektor_degisim_haritasi,
                        api_url=harici_api_url
                    )
                    return sembol_k, bilgi_k, df_k

                kiyas_sonuclar = []
                kiyas_grafikler = {}
                with ThreadPoolExecutor(max_workers=4) as havuz_k:
                    for sembol_k, bilgi_k, df_k in havuz_k.map(_tek_kiyas_islem, kiyas_secim):
                        if bilgi_k is not None:
                            kiyas_sonuclar.append(bilgi_k)
                            if df_k is not None and not df_k.empty:
                                kiyas_grafikler[sembol_k] = df_k.tail(90).copy()

                if kiyas_sonuclar:
                    df_kiyas = (
                        pd.DataFrame(kiyas_sonuclar)
                        .sort_values(
                            by=["Kalite Endeksi", "Güven Puanı", "Skor"],
                            ascending=[False, False, False]
                        )
                        .reset_index(drop=True)
                    )
                    st.session_state["kiyas_son_df"] = df_kiyas
                    st.session_state["kiyas_son_grafikler"] = kiyas_grafikler
                else:
                    st.session_state.pop("kiyas_son_df", None)
                    st.session_state.pop("kiyas_son_grafikler", None)
                    st.error("Seçilen hisseler için veri alınamadı.")

    if "kiyas_son_df" in st.session_state and not st.session_state["kiyas_son_df"].empty:
        df_kiyas_goster = st.session_state["kiyas_son_df"]
        kiyas_grafik_goster = st.session_state.get("kiyas_son_grafikler", {})
        df_kiyas_hazir = tablo_stil_uygula(df_kiyas_goster)

        st.dataframe(
            tablo_sade_gorunum_al(df_kiyas_hazir),
            use_container_width=True,
            hide_index=True,
            column_config=sutun_ayarlari_getir()
        )
        robot_yorumlari_genis_goster(
            df_kiyas_goster,
            baslik="🤖 Kıyaslanan Hisseler — Genişletilmiş Robot Yorumu ve Kontrol Notları"
        )
        with st.expander("📊 Kıyaslama 27 İndikatör Detay Tablosu", expanded=False):
            st.dataframe(
                df_kiyas_hazir,
                use_container_width=True,
                hide_index=True,
                column_config=sutun_ayarlari_getir()
            )
        if kiyas_grafik_goster and PLOTLY_AKTIF:
            st.plotly_chart(
                kiyaslama_grafik_ciz(kiyas_grafik_goster),
                use_container_width=True,
                config={"scrollZoom": True, "displayModeBar": True},
                key="kiyaslama_dokunmatik_grafik"
            )
# ==================== PARÇA 24 / 26 (KISIM 1 - GÜNCEL v14.1) ====================
with sekme5:
    st.subheader("💼 Portföy Takip Listesi & CSV Yedekleme")
    st.caption("💡 Değişikliklerden sonra CSV yedeğinizi indirin.")

    def guvenli_sayi(deger):
        try:
            if deger is None or pd.isna(deger):
                return 0.0
            metin = str(deger).strip().replace(",", ".")
            return float(metin) if metin != "" else 0.0
        except Exception:
            return 0.0

    def lot_tam_sayi_str(deger):
        sayi = int(round(guvenli_sayi(deger)))
        return str(sayi) if sayi > 0 else "0"

    def portfoy_df_temizle(df_ham):
        temiz_df = df_ham.copy()
        temiz_df["Hisse"] = (
            temiz_df["Hisse"].fillna("").astype(str).str.strip()
            .str.upper().str.replace(".IS", "", regex=False)
        )
        temiz_df = temiz_df[
            ~temiz_df["Hisse"].isin(["", "NONE", "NAN"])
        ].reset_index(drop=True)
        if "Lot" in temiz_df.columns:
            temiz_df["Lot"] = temiz_df["Lot"].apply(lot_tam_sayi_str)
        for sutun in ("Maliyet", "Hedef_Satis", "Ozel_Stop"):
            if sutun in temiz_df.columns:
                temiz_df[sutun] = temiz_df[sutun].apply(
                    lambda x: str(guvenli_sayi(x))
                )
        return temiz_df

    kayit_dosyasi = "portfoy_kayit.csv"
    gecmis_dosyasi = "islem_gecmisi.csv"

    if "portfoy_df" not in st.session_state:
        try:
            okunan_df = pd.read_csv(kayit_dosyasi, dtype=str)
            st.session_state.portfoy_df = portfoy_df_temizle(okunan_df)
        except Exception:
            st.session_state.portfoy_df = pd.DataFrame(
                list(),
                columns=[
                    "Hisse", "Lot", "Maliyet",
                    "Hedef_Satis", "Ozel_Stop"
                ]
            )

    if "gecmis_df" not in st.session_state:
        try:
            st.session_state.gecmis_df = pd.read_csv(gecmis_dosyasi, dtype=str)
        except Exception:
            st.session_state.gecmis_df = pd.DataFrame(
                list(),
                columns=[
                    "Tarih", "Hisse", "Lot", "Alış Maliyeti",
                    "Satış Fiyatı", "Net K/Z (₺)", "Net K/Z (%)"
                ]
            )

    if "editor_sayac" not in st.session_state:
        st.session_state.editor_sayac = 0

    ust_c1, ust_c2, ust_c3 = st.columns((1.5, 1.5, 1.2))
    with ust_c1:
        st.write("")
        hafiza_kaydet = st.button(
            "💾 Tabloyu Düzenle & Kaydet",
            type="primary",
            use_container_width=True,
            key="portfoy_kaydet_btn"
        )
    with ust_c2:
        mevcut_kodlar = [
            str(h).strip().upper()
            for h in st.session_state.portfoy_df.get("Hisse", list())
            if pd.notna(h) and str(h).strip() != ""
        ]
        silinecek_hisse = st.selectbox(
            "Silinecek Hisseyi Seçin",
            options=["Seçiniz..."] + mevcut_kodlar,
            label_visibility="collapsed",
            key="portfoy_sil_sec"
        )
    with ust_c3:
        st.write("")
        sil_butonu = st.button(
            "🗑️ Seçili Hisseyi Sil",
            use_container_width=True,
            key="portfoy_sil_btn"
        )

    duzenlenen_portfoy = st.data_editor(
        st.session_state.portfoy_df.astype(str).replace("nan", ""),
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Hisse": st.column_config.SelectboxColumn(
                "Hisse", options=hisse_secenekleri, required=True
            )
        },
        key=f"portfoy_editor_{st.session_state.editor_sayac}"
    )

    if sil_butonu:
        if silinecek_hisse != "Seçiniz...":
            kalan_df = duzenlenen_portfoy[
                duzenlenen_portfoy["Hisse"]
                .astype(str).str.strip().str.upper()
                != silinecek_hisse
            ].reset_index(drop=True)
            kalan_df = portfoy_df_temizle(kalan_df)
            kalan_df.to_csv(kayit_dosyasi, index=False)
            st.session_state.portfoy_df = kalan_df
            st.session_state.editor_sayac += 1
            st.success(f"🗑️ **{silinecek_hisse}** silindi!")
            st.rerun()
        else:
            st.warning("Lütfen silinecek hisseyi seçin.")

    if hafiza_kaydet:
        temiz_df = portfoy_df_temizle(duzenlenen_portfoy)
        temiz_df.to_csv(kayit_dosyasi, index=False)
        st.session_state.portfoy_df = temiz_df
        st.session_state.editor_sayac += 1
        st.success("✅ Portföyünüz güncellendi!")
        st.rerun()
# ==================== PARÇA 24 / 26 (KISIM 2) ====================
    if mevcut_kodlar:
        with st.expander("📒 Pozisyon Kapat (Tam / Kısmi Satış) & İşlem Günlüğüne Kaydet", expanded=False):
            pk1, pk2, pk3, pk4 = st.columns((1.3, 1.1, 1.3, 1.3))
            with pk1:
                kapatilacak_hisse = st.selectbox(
                    "Satılan Hisse",
                    options=mevcut_kodlar,
                    key="kapat_hisse_sec"
                )
            aktif_onizleme = portfoy_df_temizle(duzenlenen_portfoy)
            secili_satir_on = aktif_onizleme[aktif_onizleme["Hisse"] == kapatilacak_hisse]
            mevcut_lot_sayi = int(guvenli_sayi(secili_satir_on.iloc[0].get("Lot"))) if not secili_satir_on.empty else 1
            mevcut_lot_sayi = max(1, mevcut_lot_sayi)

            with pk2:
                satilan_lot_input = st.number_input(
                    "Satılan Lot",
                    min_value=1,
                    max_value=mevcut_lot_sayi,
                    value=mevcut_lot_sayi,
                    step=1,
                    key=f"kapat_lot_{kapatilacak_hisse}_{mevcut_lot_sayi}"
                )
            with pk3:
                satis_fiyat_str = st.text_input(
                    "Gerçekleşen Satış Fiyatı (₺)",
                    value="",
                    placeholder="Örn: 185.40",
                    key="kapat_satis_fiyat"
                )
            with pk4:
                st.write("")
                st.write("")
                pozisyon_kapat_btn = st.button(
                    "✅ Satışı İşle & Günlüğe Yaz",
                    use_container_width=True,
                    key="pozisyon_kapat_btn"
                )

            if pozisyon_kapat_btn:
                satis_f = guvenli_sayi(satis_fiyat_str)
                if satis_f <= 0:
                    st.warning("Lütfen geçerli bir satış fiyatı girin.")
                else:
                    aktif_p = portfoy_df_temizle(duzenlenen_portfoy)
                    eslesen = aktif_p[aktif_p["Hisse"] == kapatilacak_hisse]
                    if not eslesen.empty:
                        satir_p = eslesen.iloc[0]
                        p_lot = int(guvenli_sayi(satir_p.get("Lot")))
                        sat_lot = min(int(satilan_lot_input), p_lot)
                        kalan_lot = max(0, p_lot - sat_lot)
                        p_mal = guvenli_sayi(satir_p.get("Maliyet"))
                        net_kz_tl = (satis_f - p_mal) * sat_lot
                        net_kz_yuzde = (
                            ((satis_f - p_mal) / p_mal) * 100.0
                            if p_mal > 0 else 0.0
                        )
                        tz = pytz.timezone("Europe/Istanbul")
                        tarih_str = datetime.now(tz).strftime("%d.%m.%Y %H:%M")

                        yeni_kayit = pd.DataFrame([{
                            "Tarih": tarih_str,
                            "Hisse": kapatilacak_hisse,
                            "Lot": str(sat_lot),
                            "Alış Maliyeti": f"{p_mal:.2f}",
                            "Satış Fiyatı": f"{satis_f:.2f}",
                            "Net K/Z (₺)": f"{net_kz_tl:+.2f}",
                            "Net K/Z (%)": f"{net_kz_yuzde:+.2f}%"
                        }])
                        st.session_state.gecmis_df = pd.concat(
                            [yeni_kayit, st.session_state.gecmis_df],
                            ignore_index=True
                        )
                        st.session_state.gecmis_df.to_csv(gecmis_dosyasi, index=False)

                        if kalan_lot > 0:
                            aktif_p.loc[aktif_p["Hisse"] == kapatilacak_hisse, "Lot"] = str(kalan_lot)
                            kalan_p = aktif_p.reset_index(drop=True)
                            bilgi_ek = f"Portföyde **{kalan_lot} Lot** kaldı."
                        else:
                            kalan_p = aktif_p[aktif_p["Hisse"] != kapatilacak_hisse].reset_index(drop=True)
                            bilgi_ek = "Pozisyon tamamen kapatıldı."

                        kalan_p.to_csv(kayit_dosyasi, index=False)
                        st.session_state.portfoy_df = kalan_p
                        st.session_state.editor_sayac += 1
                        st.success(
                            f"✅ **{kapatilacak_hisse}** ({sat_lot} Lot) {satis_f:.2f} ₺ fiyatla satıldı "
                            f"ve İşlem Günlüğüne işlendi! (Net K/Z: {net_kz_tl:+.2f} ₺) — {bilgi_ek}"
                        )
                        st.rerun()

    with st.expander(
        "📂 Yedek Dosya İndir / Geri Yükle (CSV)", expanded=True
    ):
        y1, y2 = st.columns(2)
        with y1:
            indirilecek_df = portfoy_df_temizle(duzenlenen_portfoy)
            csv_veri = indirilecek_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "📥 Güncel Portföyü İndir (CSV)",
                data=csv_veri,
                file_name="unalin_portfoy_yedek.csv",
                mime="text/csv",
                use_container_width=True,
                key="portfoy_csv_indir_btn"
            )
        with y2:
            yuklenen_dosya = st.file_uploader(
                "📤 Yedekten Geri Yükle (CSV)", key="csv_yukleyici"
            )
            if yuklenen_dosya is not None:
                if st.button(
                    "🔄 Seçili Dosyayı Tabloya Aktar",
                    type="primary",
                    use_container_width=True,
                    key="portfoy_csv_yukle_btn"
                ):
                    try:
                        yuklenen_dosya.seek(0)
                        okunan = pd.read_csv(
                            yuklenen_dosya, sep=None,
                            engine="python", dtype=str
                        )
                        okunan.columns = [
                            c.strip().replace("\ufeff", "")
                            for c in okunan.columns
                        ]
                        okunan = portfoy_df_temizle(okunan)
                        okunan.to_csv(kayit_dosyasi, index=False)
                        st.session_state.portfoy_df = okunan
                        st.session_state.editor_sayac += 1
                        st.success("✅ Yedek tabloya aktarıldı!")
                        st.rerun()
                    except Exception as hata:
                        st.error(f"Dosya okunamadı: {hata}")
# ==================== PARÇA 25 / 26 (GÜNCEL v26.6 - TELEFON +%4/+%8 KÂR KİLİDİ & -%2.5 ACİL STOP) ====================
    col_btn1, col_btn2 = st.columns((1.5, 2.5))
    with col_btn1:
        portfoy_vade = st.selectbox(
            "Teknik Alarm Vadesi",
            ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"],
            index=0,
            key="portfoy_vade"
        )
    with col_btn2:
        st.write("")
        st.write("")
        portfoy_tara = st.button(
            "🔔 Portföyü Analiz Et & Alarmları Kontrol Et",
            use_container_width=True,
            key="portfoy_analiz_btn"
        )

    if (portfoy_tara or canli_seans_modu) and not duzenlenen_portfoy.empty:
        temiz_kayit = portfoy_df_temizle(duzenlenen_portfoy)
        temiz_kayit.to_csv(kayit_dosyasi, index=False)
        st.session_state.portfoy_df = temiz_kayit

        detayli_sorgu_aktif = bool(portfoy_tara)

        with st.spinner(
            f"{len(temiz_kayit)} portföy hissesi güncel fiyat ve göstergelerle kontrol ediliyor..."
        ):
            _, temel_veriler = liste_getir()
            takip_listesi = list()
            alarmlar = list()
            toplam_maliyet_tl = 0.0
            toplam_guncel_tl = 0.0
            toplam_stop_riski_tl = 0.0
            portfoy_periyot = (
                "5y" if portfoy_vade == "Uzun Vade"
                else ("2y" if portfoy_vade == "Orta Vade" else "1y")
            )

            portfoy_semboller = tuple(sorted({
                f"{kod}.IS" for kod in temiz_kayit["Hisse"] if kod
            }))
            toplu_portfoy_veri = _piyasa_verisi_cek_önbellekli(
                portfoy_semboller, portfoy_periyot
            )

            def _tek_portfoy_satir_analiz(satir_dict):
                kod = str(satir_dict.get("Hisse", "")).strip().upper()
                if not kod or kod in ("NAN", "NONE"):
                    return None
                sembol_tam = f"{kod}.IS"
                veri = toplu_portfoy_veri.get(sembol_tam)
                if veri is None or veri.empty:
                    veri = sembol_verisi_indir(kod, period=portfoy_periyot)

                tr_son, tr_onc, _ = turk_kaynak_fiyat_getir(
                    kod, harici_api_url
                )
                canli_f = float(tr_son) if (tr_son and tr_son > 0) else 0.0

                bilgi, _ = hisse_analiz_et(
                    sembol_tam, veri, temel_veriler,
                    filtre_uygula=False,
                    ayarlar={
                        'vade': portfoy_vade,
                        'toplam_sermaye': toplam_sermaye_input,
                        'risk_yuzde': risk_yuzde_input
                    },
                    tekil_mod=detayli_sorgu_aktif,
                    manuel_fiyat=canli_f,
                    endeks_degisim=xu_degisim,
                    sektor_degisimleri=sektor_degisim_haritasi,
                    api_url=harici_api_url
                )
                if bilgi is None:
                    return None

                if tr_son and tr_son > 0:
                    bilgi["Güncel Fiyat"] = round(float(tr_son), 2)
                    if tr_onc and tr_onc > 0:
                        bilgi["Önceki Fiyat"] = round(float(tr_onc), 2)
                        bilgi["Günlük (%)"] = round(
                            ((tr_son - tr_onc) / tr_onc) * 100.0, 2
                        )
                return (satir_dict, bilgi)

            satir_listesi = temiz_kayit.to_dict("records")
            with ThreadPoolExecutor(max_workers=4) as havuz:
                analiz_sonuclari = list(
                    havuz.map(_tek_portfoy_satir_analiz, satir_listesi)
                )

            for sonuc_ikili in analiz_sonuclari:
                if sonuc_ikili is None:
                    continue
                satir, bilgi = sonuc_ikili
                kod = str(satir.get("Hisse", "")).strip().upper()
                lot = guvenli_sayi(satir.get("Lot"))
                maliyet = guvenli_sayi(satir.get("Maliyet"))
                hedef_sat = guvenli_sayi(satir.get("Hedef_Satis"))
                ozel_stop = guvenli_sayi(satir.get("Ozel_Stop"))

                if bilgi is not None:
                    fiyat = float(bilgi.get("Güncel Fiyat"))
                    onceki_f = float(bilgi.get("Önceki Fiyat"))
                    gunluk_yuzde = float(bilgi.get("Günlük (%)"))
                    teknik_stop = float(bilgi.get("Stop-Loss"))
                    iz_stop = float(bilgi.get("İz Süren Stop"))
                    teknik_hedef1 = float(bilgi.get("Hedef 1"))
                    sinyal = bilgi.get("Karar / Sinyal")

                    maliyet_tutar = lot * maliyet
                    guncel_tutar = lot * fiyat
                    kz_tl = guncel_tutar - maliyet_tutar
                    kz_yuzde = (
                        ((fiyat - maliyet) / maliyet * 100)
                        if maliyet > 0 else 0.0
                    )

                    acil_maliyet_stop = round(maliyet * 0.975, 2) if maliyet > 0 else 0.0
                    etkin_stop = ozel_stop if ozel_stop > 0 else teknik_stop
                    if portfoy_vade == "Günlük Al-Sat" and acil_maliyet_stop > etkin_stop:
                        etkin_stop = acil_maliyet_stop

                    kar_kilit_not = ""
                    if maliyet > 0 and kz_yuzde >= 8.0:
                        kilit_5 = round(maliyet * 1.05, 2)
                        if kilit_5 > etkin_stop:
                            etkin_stop = kilit_5
                            kar_kilit_not = f" [+%5 Kâr Kilidi: {kilit_5:.2f} ₺]"
                    elif maliyet > 0 and kz_yuzde >= 4.0:
                        if maliyet > etkin_stop:
                            etkin_stop = round(maliyet, 2)
                            kar_kilit_not = f" [Başabaş Stop: {maliyet:.2f} ₺]"

                    if fiyat > etkin_stop and etkin_stop > 0:
                        toplam_stop_riski_tl += (fiyat - etkin_stop) * lot

                    toplam_maliyet_tl += maliyet_tutar
                    toplam_guncel_tl += guncel_tutar
                    alarm_durumu = f"✅ Normal Seyir{kar_kilit_not}"
                    if "BÖLÜNME" in str(sinyal):
                        alarm_durumu = "⚠️ BÖLÜNME / TEMETTÜ DÜZELTME"
                        alarmlar.append(
                            f"**{kod}**: Fiyatta olağandışı boşluk (-%{abs(gunluk_yuzde):.1f}) var; "
                            "bedelsiz bölünme veya temettü düzeltmesi kontrol edilmeli."
                        )
                    elif ozel_stop > 0 and fiyat <= ozel_stop:
                        alarm_durumu = "🚨 ÖZEL STOP KIRILDI!"
                        alarmlar.append(
                            f"**{kod}**: Fiyat ({fiyat} ₺), "
                            f"özel stop ({ozel_stop} ₺) altında!"
                        )
                    elif portfoy_vade == "Günlük Al-Sat" and maliyet > 0 and kz_yuzde <= -2.50:
                        alarm_durumu = f"🚨 ACİL ZARAR KES (%{kz_yuzde:.2f})"
                        alarmlar.append(
                            f"**{kod}**: Fiyat ({fiyat} ₺), maliyetinizin ({maliyet:.2f} ₺) "
                            f"**%{abs(kz_yuzde):.2f}** altına indi! Derin düşüş riskine karşı acil stop değerlendirin."
                        )
                    elif fiyat <= teknik_stop:
                        alarm_durumu = "🛑 TEKNİK STOP KIRILDI!"
                        alarmlar.append(
                            f"**{kod}**: Fiyat ({fiyat} ₺), "
                            f"sabit stop ({teknik_stop} ₺) altında!"
                        )
                    elif fiyat <= iz_stop:
                        alarm_durumu = "🟠 İZ SÜREN STOP KIRILDI!"
                        alarmlar.append(
                            f"**{kod}**: Fiyat ({fiyat} ₺), "
                            f"iz süren stop ({iz_stop} ₺) altında!"
                        )
                    elif "AŞAĞI KIRILIM" in str(sinyal):
                        alarm_durumu = "⚠️ TREND BOZULDU"
                        alarmlar.append(
                            f"**{kod}**: Trend zayıfladı ve aşağı kırılım sinyali oluştu "
                            f"(Stop: {teknik_stop} ₺)."
                        )
                    elif hedef_sat > 0 and fiyat >= hedef_sat:
                        alarm_durumu = "🎯 HEDEF SATIŞA ULAŞTI!"
                        alarmlar.append(
                            f"**{kod}**: Fiyat ({fiyat} ₺), "
                            f"hedef satış ({hedef_sat} ₺) seviyesine ulaştı!"
                        )
                    elif fiyat >= teknik_hedef1:
                        alarm_durumu = "💰 HEDEF 1 GÖRÜLDÜ"
                        alarmlar.append(
                            f"**{kod}**: Fiyat ({fiyat} ₺), "
                            f"teknik Hedef 1 ({teknik_hedef1} ₺) seviyesine ulaştı!"
                        )

                    takip_listesi.append({
                        "Hisse": kod,
                        "Karar / Sinyal": sinyal,
                        "Güncel Fiyat": fiyat,
                        "Önceki Fiyat": onceki_f,
                        "Günlük (%)": gunluk_yuzde,
                        "Alarm Durumu": alarm_durumu,
                        "Lot": int(lot),
                        "Maliyet": maliyet,
                        "Kâr/Zarar (₺)": round(kz_tl, 2),
                        "Kâr/Zarar (%)": round(kz_yuzde, 2),
                        "Stop-Loss": etkin_stop,
                        "İz Süren Stop": iz_stop,
                        "Hedef 1": hedef_sat if hedef_sat > 0 else teknik_hedef1,
                        "Hedef 2": bilgi.get("Hedef 2"),
                        "Robot Özeti": bilgi.get("Robot Özeti")
                    })
# ==================== PARÇA 26 / 26 (KISIM 2A - GÜNCEL v14.0) ====================
            if takip_listesi:
                genel_kz_tl = toplam_guncel_tl - toplam_maliyet_tl
                genel_kz_yuzde = (
                    ((genel_kz_tl / toplam_maliyet_tl) * 100)
                    if toplam_maliyet_tl > 0
                    else 0.0
                )

                yogunlasma_uyarilari = list()
                if toplam_guncel_tl > 0:
                    sektor_toplamlari = {
                        "XBANK": 0.0, "XUTEK": 0.0, "XUMAL": 0.0, "XUHIZ": 0.0, "XUSIN": 0.0
                    }
                    for item in takip_listesi:
                        h_kod = item["Hisse"]
                        h_deger = (
                            float(item["Lot"]) * float(item["Güncel Fiyat"])
                        )
                        pay_yuzde = (h_deger / toplam_guncel_tl) * 100.0
                        if pay_yuzde >= 25.0:
                            yogunlasma_uyarilari.append(
                                f"⚠️ **Tek Hissede Yoğunlaşma ({h_kod}):** "
                                f"Portföy ağırlığı **%{pay_yuzde:.1f}**."
                            )
                        s_kod = sektor_endeks_kodu_bul(h_kod)
                        sektor_toplamlari[s_kod] = sektor_toplamlari.get(s_kod, 0.0) + h_deger

                    for s_kod, s_deger in sektor_toplamlari.items():
                        s_pay = (s_deger / toplam_guncel_tl) * 100.0
                        if s_pay >= 60.0 and len(takip_listesi) > 1:
                            yogunlasma_uyarilari.append(
                                f"⚠️ **Sektör Yoğunlaşma ({s_kod}):** "
                                f"Portföyün **%{s_pay:.1f}**'i tek sektörde."
                            )

                st.markdown("### 📊 Portföy Genel Özeti")
                pm1, pm2, pm3, pm4 = st.columns(4)
                pm1.metric("Toplam Maliyet", f"{toplam_maliyet_tl:,.2f} ₺")
                pm2.metric("Güncel Portföy Değeri", f"{toplam_guncel_tl:,.2f} ₺")
                with pm3:
                    fiyat_karti_goster("Toplam Net Kâr / Zarar", genel_kz_tl, genel_kz_yuzde)
                with pm4:
                    hisse_doluluk_yuzde = min((toplam_guncel_tl / max(toplam_sermaye_input, 1.0)) * 100.0, 100.0)
                    nakit_pay_yuzde = max(0.0, 100.0 - hisse_doluluk_yuzde)
                    sermaye_risk_yuzde = (toplam_stop_riski_tl / max(toplam_sermaye_input, 1.0)) * 100.0
                    pm4.metric(
                        "Hisse / Nakit Oranı",
                        f"%{hisse_doluluk_yuzde:.0f} / %{nakit_pay_yuzde:.0f}",
                        delta=f"Açık Stop Riski: %{sermaye_risk_yuzde:.2f}",
                        delta_color="inverse"
                    )

                for yu in yogunlasma_uyarilari:
                    st.error(yu)

                if alarmlar:
                    st.markdown("### 🔔 Aktif Uyarılar ve Alarmlar")
                    for u in alarmlar:
                        st.warning(u)
                else:
                    st.success("Portföyünüzdeki hisselerde şu an kritik bir stop veya hedef alarmı bulunmuyor.")

                st.markdown("### 📋 Portföy Takip Tablosu")
                df_portfoy_sonuc = pd.DataFrame(takip_listesi)
                st.dataframe(
                    tablo_stil_uygula(df_portfoy_sonuc, ["Günlük (%)", "Kâr/Zarar (%)"]),
                    use_container_width=True,
                    hide_index=True,
                    column_config=sutun_ayarlari_getir()
                )
                robot_yorumlari_genis_goster(df_portfoy_sonuc, baslik="🤖 Portföy Hisseleri — Robot Yorumu")

    if "gecmis_df" in st.session_state and not st.session_state.gecmis_df.empty:
        st.divider()
        with st.expander("📜 Kapatılan İşlemler / İşlem Günlüğü", expanded=True):
            df_g = st.session_state.gecmis_df.copy()
            kz_sayilar = list()
            kz_yuzdeler_kazanc = list()
            kz_yuzdeler_kayip = list()
            hisse_kazanc_sozluk = {}

            for _, r_g in df_g.iterrows():
                try:
                    tl_val = float(str(r_g.get("Net K/Z (₺)", 0)).replace("+", "").replace("₺", "").strip())
                    yz_val = float(str(r_g.get("Net K/Z (%)", 0)).replace("+", "").replace("%", "").strip())
                    h_ad = str(r_g.get("Hisse", "-")).strip()
                    kz_sayilar.append(tl_val)
                    hisse_kazanc_sozluk[h_ad] = hisse_kazanc_sozluk.get(h_ad, 0.0) + tl_val
                    if tl_val > 0:
                        kz_yuzdeler_kazanc.append(yz_val)
                    elif tl_val < 0:
                        kz_yuzdeler_kayip.append(yz_val)
                except Exception:
                    pass

            toplam_gerceklesen = sum(kz_sayilar)
            basarili_islem = sum(1 for x in kz_sayilar if x > 0)
            toplam_islem = len(kz_sayilar)
            basari_yuzde = (basarili_islem / toplam_islem * 100.0) if toplam_islem > 0 else 0.0
            ort_kazanc_yz = (sum(kz_yuzdeler_kazanc) / len(kz_yuzdeler_kazanc)) if kz_yuzdeler_kazanc else 0.0
            ort_kayip_yz = (sum(kz_yuzdeler_kayip) / len(kz_yuzdeler_kayip)) if kz_yuzdeler_kayip else 0.0
            lider_hisse = max(hisse_kazanc_sozluk, key=hisse_kazanc_sozluk.get) if hisse_kazanc_sozluk else "-"
            lider_tutar = hisse_kazanc_sozluk.get(lider_hisse, 0.0)

            gm1, gm2, gm3, gm4 = st.columns(4)
            gm1.metric("Toplam Kapatılan İşlem", f"{toplam_islem} Adet")
            gm2.metric("İşlem Başarı Oranı", f"%{basari_yuzde:.1f} ({basarili_islem}/{toplam_islem})")
            gm3.metric("Gerçekleşen Net Kâr/Zarar", f"{toplam_gerceklesen:+,.2f} ₺")
            gm4.metric(
                "Ort. Kazanç / Zarar",
                f"+%{ort_kazanc_yz:.1f} / %{ort_kayip_yz:.1f}",
                delta=f"Lider: {lider_hisse} ({lider_tutar:+.0f} ₺)"
            )

            st.dataframe(df_g, use_container_width=True, hide_index=True)

            g_btn1, g_btn2 = st.columns(2)
            with g_btn1:
                st.download_button(
                    "📥 İşlem Günlüğünü İndir (CSV)",
                    data=df_g.to_csv(index=False).encode("utf-8"),
                    file_name="unalin_islem_gunlugu.csv",
                    mime="text/csv",
                    use_container_width=True,
                    key="islem_gunlugu_indir_btn"
                )
            with g_btn2:
                if st.button("🧹 İşlem Günlüğünü Temizle", use_container_width=True, key="islem_gunlugu_sil_btn"):
                    bos_gecmis = pd.DataFrame(
                        list(),
                        columns=["Tarih", "Hisse", "Lot", "Alış Maliyeti", "Satış Fiyatı", "Net K/Z (₺)", "Net K/Z (%)"]
                    )
                    bos_gecmis.to_csv(gecmis_dosyasi, index=False)
                    st.session_state.gecmis_df = bos_gecmis
                    st.rerun()
# ==================== PARÇA 26 / 26 (KISIM 2B - YARIN AÇILIŞ TARAMA MOTORU v26.0 - ESNEK & GARANTİLİ ADAY) ====================
with sekme2:
    st.subheader("🌅 Yarın Pozitif Açılış Adayları & Başarı Takibi")
    st.warning(
        "⚠️ **Önemli Strateji Kuralı:** Bu listedeki hisseler **17:45 - 18:05 kapanış seansında** "
        "alınıp ertesi sabah **10:00 - 10:30 açılış boşluğunda (gap)** satılmak üzere hesaplanır. "
        "**Ertesi sabah 10:00'dan sonra yüksek açılan fiyattan kesinlikle yeni alım yapmayın!**"
    )

    yarin_kayit_dosyasi = "yarin_acilis_kayit.csv"
    yarin_kolonlar = [
        "Tahmin Tarihi", "Hisse", "Kapanış (₺)", "Günlük (%)",
        "Açılış Puanı", "Pozitif Açılış Olasılığı (%)", "Hacim Katı",
        "Tahmin Sebepleri", "Ertesi Gün Açılış (₺)", "Açılış Farkı (%)", "Sonuç"
    ]

    if "yarin_gecmis_df" not in st.session_state:
        try:
            st.session_state.yarin_gecmis_df = pd.read_csv(yarin_kayit_dosyasi, dtype=str)
        except Exception:
            st.session_state.yarin_gecmis_df = pd.DataFrame(columns=yarin_kolonlar)

    yc1, yc2, yc3 = st.columns((1.3, 1.3, 1.4))
    with yc1:
        yarin_bist100_sadece = st.checkbox(
            "🏛️ Sadece BIST 100 (Kapalı = Tüm BIST)",
            value=False,
            key="yarin_acilis_bist100_chk"
        )
    with yc2:
        yarin_min_tl = st.number_input(
            "Min. İşlem Hacmi (Milyon TL)",
            min_value=0.0,
            max_value=500.0,
            value=20.0,
            step=5.0,
            key="yarin_acilis_min_tl"
        )
    with yc3:
        yarin_aday_limit = st.slider(
            "Gösterilecek Aday Sayısı",
            min_value=8,
            max_value=15,
            value=10,
            step=1,
            key="yarin_acilis_limit"
        )

    yb1, yb2 = st.columns((1.6, 1.4))
    with yb1:
        yarin_tara_btn = st.button(
            "🌅 Yarın Açılış Adaylarını Tara (Tüm BIST)",
            type="primary",
            use_container_width=True,
            key="yarin_acilis_tara_btn"
        )
    with yb2:
        yarin_dogrula_btn = st.button(
            "📊 Ertesi Gün Gerçek Açılışları Doğrula",
            use_container_width=True,
            key="yarin_acilis_dogrula_btn"
        )

    def _yarin_acilis_hisse_puanla(sembol, df_h, tv_sozluk):
        if df_h is None or len(df_h) < 55:
            return None
        try:
            df_c = df_h.dropna(subset=["Open", "High", "Low", "Close", "Volume"]).copy()
            if len(df_c) < 55:
                return None

            kod = sembol.replace(".IS", "").upper()
            tv_k = tv_sozluk.get(kod, {}) if isinstance(tv_sozluk, dict) else {}

            kapanis = float(df_c["Close"].iat[-1])
            acilis = float(df_c["Open"].iat[-1])
            yuksek = float(df_c["High"].iat[-1])
            dusuk = float(df_c["Low"].iat[-1])
            onceki_kap = float(df_c["Close"].iat[-2])
            bugun_vol = float(df_c["Volume"].iat[-1])

            if tv_k.get("son_fiyat") and float(tv_k["son_fiyat"]) > 0:
                kapanis = float(tv_k["son_fiyat"])
                if kapanis > yuksek:
                    yuksek = kapanis
            if tv_k.get("onceki_fiyat") and float(tv_k["onceki_fiyat"]) > 0:
                onceki_kap = float(tv_k["onceki_fiyat"])
            if tv_k.get("hacim") and float(tv_k["hacim"]) > 0:
                bugun_vol = max(bugun_vol, float(tv_k["hacim"]))

            if kapanis <= 0 or onceki_kap <= 0:
                return None

            # 1. Esnetilmiş Günlük (%0.15 - %4.50) ve 5 Günlük (%13.5) Prim Aralığı
            gunluk_getiri = ((kapanis - onceki_kap) / onceki_kap) * 100.0
            if gunluk_getiri < 0.15 or gunluk_getiri > 4.50:
                return None

            bes_gun_once = float(df_c["Close"].iat[-6]) if len(df_c) >= 6 else onceki_kap
            getiri_5g = ((kapanis - bes_gun_once) / bes_gun_once) * 100.0 if bes_gun_once > 0 else gunluk_getiri
            if getiri_5g > 13.5:
                return None

            # 2. Yatay Kapanışlara Uyumlu CLV (>= 0.62) ve Zirve Yakınlığı (<= %1.85)
            gun_aralik = max(yuksek - dusuk, 1e-9)
            clv_oran = (kapanis - dusuk) / gun_aralik if (yuksek - dusuk) > 0 else 0.50
            zirve_uzaklik = ((yuksek - kapanis) / yuksek) * 100.0 if yuksek > 0 else 99.0
            if clv_oran < 0.62 or zirve_uzaklik > 1.85:
                return None

            ort_vol20 = float(df_c["Volume"].iloc[:-1].tail(20).mean())
            if ort_vol20 <= 0:
                return None
            hacim_kat = seans_hacim_carpani_hesapla(bugun_vol, ort_vol20)
            if hacim_kat < 0.85:
                return None

            islem_hacmi_tl = kapanis * max(bugun_vol, ort_vol20)
            if not yarin_bist100_sadece and (islem_hacmi_tl < yarin_min_tl * 1_000_000):
                return None

            ema9 = float(df_c["Close"].ewm(span=9, adjust=False).mean().iat[-1])
            ema21 = float(df_c["Close"].ewm(span=21, adjust=False).mean().iat[-1])
            sma50 = float(df_c["Close"].rolling(50).mean().iat[-1])
            if kapanis <= ema9 * 0.996 or kapanis <= ema21 * 0.995:
                return None

            rsi_val = float(hesapla_rsi(df_c["Close"], 14).iat[-1])
            if np.isnan(rsi_val) or rsi_val < 42.0 or rsi_val > 71.0:
                return None

            cmf_val = float(hesapla_cmf(df_c["High"], df_c["Low"], df_c["Close"], df_c["Volume"], 20).iat[-1])
            if np.isnan(cmf_val) or cmf_val < 0.005:
                return None

            sikisma_s, sqz_mom_s = hesapla_squeeze_pro(df_c["High"], df_c["Low"], df_c["Close"], 20)
            son_sikisma = bool(sikisma_s.tail(3).any()) and float(sqz_mom_s.iat[-1]) > 0

            puan = 35
            sebepler = []

            if 0.60 <= gunluk_getiri <= 2.90:
                puan += 16
                sebepler.append(f"Dengeli kapanış ivmesi (%{gunluk_getiri:+.2f}, 5G: %{getiri_5g:+.1f})")
            else:
                puan += 9
                sebepler.append(f"Pozitif kapanış (%{gunluk_getiri:+.2f})")

            if kod in BIST100_DERINLIKLI and islem_hacmi_tl >= 80_000_000:
                puan += 14
                sebepler.append("BIST 100 & yüksek derinlik")
            elif islem_hacmi_tl >= 45_000_000:
                puan += 9
                sebepler.append("Güçlü işlem hacmi")

            if ema9 > ema21 > sma50:
                puan += 10
                sebepler.append("Yükseliş trendi sıralı")
            elif kapanis > sma50:
                puan += 5
                sebepler.append("50G ortalama üzerinde")

            if zirve_uzaklik <= 0.55:
                puan += 15
                sebepler.append(f"Tam zirvede kapanış (%{zirve_uzaklik:.2f} fark)")
            elif zirve_uzaklik <= 1.20:
                puan += 10
                sebepler.append(f"Alıcılı kapanış (zirveye %{zirve_uzaklik:.2f})")
            else:
                puan += 5
                sebepler.append(f"Destek üstü kapanış (zirveye %{zirve_uzaklik:.2f})")

            if hacim_kat >= 1.6:
                puan += 12
                sebepler.append(f"Güçlü hacim artışı ({hacim_kat:.1f}x)")
            elif hacim_kat >= 1.15:
                puan += 8
                sebepler.append(f"Ortalamanın üzerinde hacim ({hacim_kat:.1f}x)")
            else:
                puan += 3
                sebepler.append(f"Dengeli hacim ({hacim_kat:.1f}x)")

            if cmf_val >= 0.07:
                puan += 10
                sebepler.append(f"Net para girişi (CMF: {cmf_val:.2f})")
            elif cmf_val >= 0.02:
                puan += 6
                sebepler.append(f"Pozitif para akışı (CMF: {cmf_val:.2f})")

            if son_sikisma:
                puan += 8
                sebepler.append("Yatay sıkışma yukarı kırılıyor")

            nihai_puan = int(np.clip(puan, 0, 100))
            if nihai_puan < 48:
                return None

            olasilik = round(min(84.0, max(53.0, 44.0 + (nihai_puan * 0.38))), 1)
            return {
                "Hisse": kod,
                "Kapanış (₺)": round(kapanis, 2),
                "Günlük (%)": round(gunluk_getiri, 2),
                "Açılış Puanı": nihai_puan,
                "Pozitif Açılış Olasılığı (%)": olasilik,
                "Hacim Katı": round(hacim_kat, 2),
                "Tahmin Sebepleri": " • ".join(sebepler[:4])
            }
        except Exception:
            return None
# ==================== PARÇA 26 / 26 (KISIM 2C-1 - 1. YARI - GÜNCEL v25.9) ====================
    if yarin_tara_btn:
        st.session_state.pop("yarin_acilis_df", None)
        gc.collect()
        yarin_durum = st.status("🌅 Tüm BIST hisseleri yarın açılış potansiyeli için taranıyor...", expanded=True)
        with yarin_durum:
            tum_liste, tv_temel = liste_getir()
            hedef_havuz = sorted([f"{k}.IS" for k in BIST100_DERINLIKLI]) if yarin_bist100_sadece else tum_liste

            if tv_temel:
                on_secili = []
                for s in hedef_havuz:
                    k_temiz = s.replace(".IS", "")
                    kayit = tv_temel.get(k_temiz)
                    if not kayit:
                        on_secili.append(s)
                        continue
                    sf = kayit.get("son_fiyat")
                    of = kayit.get("onceki_fiyat")
                    hc = kayit.get("hacim") or 0.0
                    if not yarin_bist100_sadece and yarin_min_tl > 0 and sf and hc > 0:
                        if (float(sf) * float(hc)) < (yarin_min_tl * 1_000_000 * 0.55):
                            continue
                    if sf and of and float(of) > 0:
                        g_tv = ((float(sf) - float(of)) / float(of)) * 100.0
                        if g_tv < 0.0 or g_tv > 9.0:
                            continue
                    on_secili.append(s)
                if on_secili:
                    hedef_havuz = on_secili

            st.write(f"📡 **{len(hedef_havuz)}** aday hisse 45'erli paketler halinde inceleniyor...")
            y_prog = st.progress(0)
            y_adaylar = []
            toplam_y = max(len(hedef_havuz), 1)

            for idx_p in range(0, len(hedef_havuz), 45):
                paket = hedef_havuz[idx_p:idx_p + 45]
                paket_map = _piyasa_verisi_cek_önbellekli(tuple(paket), "3mo")

                for s_kod, d_veri in paket_map.items():
                    sonuc_y = _yarin_acilis_hisse_puanla(s_kod, d_veri, tv_temel)
                    if sonuc_y is not None:
                        y_adaylar.append(sonuc_y)

                y_prog.progress(min((idx_p + len(paket)) / toplam_y, 1.0))
                gc.collect()

            if y_adaylar:
                df_gecmis_kal = st.session_state.get("yarin_gecmis_df", pd.DataFrame())
                dilim_gercek_oranlar = {}
                if not df_gecmis_kal.empty and "Sonuç" in df_gecmis_kal.columns and "Açılış Puanı" in df_gecmis_kal.columns:
                    tamamlanan_k = df_gecmis_kal[df_gecmis_kal["Sonuç"].astype(str).str.contains("Açıldı")].copy()
                    if len(tamamlanan_k) >= 8:
                        tamamlanan_k["_puan_num"] = pd.to_numeric(tamamlanan_k["Açılış Puanı"], errors="coerce")
                        for d_ad, alt_s, ust_s in (("dusuk", 50, 64), ("orta", 65, 74), ("yuksek", 75, 100)):
                            grup = tamamlanan_k[(tamamlanan_k["_puan_num"] >= alt_s) & (tamamlanan_k["_puan_num"] <= ust_s)]
                            if len(grup) >= 4:
                                poz_g = grup[grup["Sonuç"].astype(str).str.contains("Pozitif Açıldı")]
                                dilim_gercek_oranlar[d_ad] = (len(poz_g) / len(grup)) * 100.0

                on_adaylar = sorted(
                    y_adaylar,
                    key=lambda x: (x["Açılış Puanı"], x["Hacim Katı"], x["Günlük (%)"]),
                    reverse=True
                )[:35]
# ==================== PARÇA 26 / 26 (KISIM 2C-1 - 2. YARI - GÜNCEL v25.9) ====================
                def _yarin_kap_denetle(aday_item):
                    kod_k = aday_item["Hisse"]
                    p_mevcut = int(aday_item["Açılış Puanı"])
                    gun_getiri_k = float(aday_item.get("Günlük (%)", 0.0))

                    if xu_degisim >= 0.80:
                        p_mevcut += 3
                    elif xu_degisim <= -1.20:
                        p_mevcut -= 4

                    sek_k = sektor_endeks_kodu_bul(kod_k)
                    sek_d = sektor_degisim_haritasi.get(sek_k) if isinstance(sektor_degisim_haritasi, dict) else None
                    if sek_d is not None and float(sek_d) >= 1.00:
                        p_mevcut += 2

                    haberler_kap = son_kap_haberleri_getir(kod_k, adet=2)
                    risk_kelimeler = (
                        "tedbir", "brüt takas", "işlem yasağı",
                        "kredili işlem", "sermaye azaltımı", "iflas", "konkordato"
                    )
                    poz_kelimeler = ("ihale", "sözleşme", "iş ilişkisi", "sipariş", "geri alım", "bedelsiz")
                    for hb in haberler_kap:
                        b_kucuk = hb.get("baslik", "").lower()
                        if any(rk in b_kucuk for rk in risk_kelimeler):
                            return None
                        if "devre kesici" in b_kucuk and gun_getiri_k <= -1.0:
                            return None
                        if any(pk in b_kucuk for pk in poz_kelimeler):
                            p_mevcut = min(100, p_mevcut + 4)
                            aday_item["Tahmin Sebepleri"] = (
                                "📰 KAP Pozitif Haber • " + aday_item["Tahmin Sebepleri"]
                            )
                            break

                    nihai_p = int(np.clip(p_mevcut, 0, 100))
                    aday_item["Açılış Puanı"] = nihai_p
                    if nihai_p < 52:
                        return None

                    ham_olasilik = 46.0 + (nihai_p * 0.37)
                    d_anahtar = "yuksek" if nihai_p >= 75 else ("orta" if nihai_p >= 65 else "dusuk")
                    if d_anahtar in dilim_gercek_oranlar:
                        ham_olasilik = (ham_olasilik * 0.50) + (dilim_gercek_oranlar[d_anahtar] * 0.50)

                    aday_item["Pozitif Açılış Olasılığı (%)"] = round(
                        min(86.0, max(50.0, ham_olasilik)), 1
                    )
                    return aday_item

                with ThreadPoolExecutor(max_workers=4) as kap_havuzu:
                    temiz_adaylar = [
                        x for x in kap_havuzu.map(_yarin_kap_denetle, on_adaylar)
                        if x is not None
                    ]

                if temiz_adaylar:
                    df_yarin_sonuc = (
                        pd.DataFrame(temiz_adaylar)
                        .sort_values(by=["Açılış Puanı", "Hacim Katı", "Günlük (%)"], ascending=[False, False, False])
                        .head(yarin_aday_limit)
                        .reset_index(drop=True)
                    )
                    df_yarin_sonuc.insert(0, "Sıra", range(1, len(df_yarin_sonuc) + 1))
                    st.session_state["yarin_acilis_df"] = df_yarin_sonuc

                    tz_ist = pytz.timezone("Europe/Istanbul")
                    simdi_ist = datetime.now(tz_ist)
                    seans_ts = pd.Timestamp(simdi_ist.date())
                    if simdi_ist.weekday() >= 5 or simdi_ist.hour < 10:
                        if simdi_ist.weekday() < 5 and simdi_ist.hour < 10:
                            seans_ts -= pd.Timedelta(days=1)
                        while seans_ts.weekday() >= 5:
                            seans_ts -= pd.Timedelta(days=1)
                    tarih_bugun = seans_ts.strftime("%Y-%m-%d")

                    mevcut_kayit = st.session_state.yarin_gecmis_df.copy()
                    if not mevcut_kayit.empty and "Tahmin Tarihi" in mevcut_kayit.columns:
                        mevcut_kayit = mevcut_kayit[mevcut_kayit["Tahmin Tarihi"] != tarih_bugun].reset_index(drop=True)

                    yeni_satirlar = []
                    for _, r_y in df_yarin_sonuc.iterrows():
                        yeni_satirlar.append({
                            "Tahmin Tarihi": tarih_bugun,
                            "Hisse": str(r_y["Hisse"]),
                            "Kapanış (₺)": f"{float(r_y['Kapanış (₺)']):.2f}",
                            "Günlük (%)": f"{float(r_y['Günlük (%)']):+.2f}",
                            "Açılış Puanı": str(int(r_y["Açılış Puanı"])),
                            "Pozitif Açılış Olasılığı (%)": f"{float(r_y['Pozitif Açılış Olasılığı (%)']):.1f}",
                            "Hacim Katı": f"{float(r_y['Hacim Katı']):.2f}",
                            "Tahmin Sebepleri": str(r_y["Tahmin Sebepleri"]),
                            "Ertesi Gün Açılış (₺)": "Bekleniyor",
                            "Açılış Farkı (%)": "-",
                            "Sonuç": "⏳ Bekleniyor"
                        })

                    guncel_kayit = pd.concat([pd.DataFrame(yeni_satirlar), mevcut_kayit], ignore_index=True)
                    guncel_kayit.to_csv(yarin_kayit_dosyasi, index=False)
                    st.session_state.yarin_gecmis_df = guncel_kayit
                    yarin_durum.update(
                        label=f"✅ Yarın açılış için KAP onaylı en güçlü {len(df_yarin_sonuc)} aday belirlendi ({tarih_bugun} kapanış bazlı)!",
                        state="complete", expanded=False
                    )
                else:
                    yarin_durum.update(label="⚠️ KAP filtresi sonrası güçlü aday kalmadı", state="complete", expanded=False)
                    st.warning("Teknik adaylar bulunsa da KAP risk filtresini geçen güçlü hisse kalmadı.")
            else:
                yarin_durum.update(label="⚠️ Güçlü açılış adayı bulunamadı", state="complete", expanded=False)
                st.warning("Bugün kapanış gücü ve hacim şartlarını sağlayan aday çıkmadı.")
# ==================== PARÇA 26 / 26 (KISIM 2C-2 - GERÇEK SABAH 10:00 AÇILIŞ DOĞRULAMA) ====================
    def _gercek_sabah_acilis_getir(h_kod):
        """borsapy 1 dakikalık seans verisinden o günkü gerçek sabah 10:00 açılış fiyatını döner."""
        def _cek_1m():
            t = bp.Ticker(h_kod)
            d1m = t.history(period="1d", interval="1m")
            if d1m is not None and not d1m.empty:
                d1m.columns = [str(c).title() for c in d1m.columns]
                if "Open" in d1m.columns:
                    d1m = d1m.dropna(subset=["Open"])
                    if not d1m.empty:
                        ilk_acilis = float(d1m["Open"].iat[0])
                        if ilk_acilis > 0:
                            return ilk_acilis
            return None
        return _zaman_asimli_calistir(_cek_1m, sure=3.0, varsayilan=None)

    if yarin_dogrula_btn:
        df_kontrol = st.session_state.yarin_gecmis_df.copy()
        if df_kontrol.empty:
            st.warning("Henüz doğrulanacak kayıtlı bir tahmin bulunmuyor.")
        else:
            bekleyenler = df_kontrol[df_kontrol["Sonuç"].astype(str).str.contains("Bekleniyor")]
            if bekleyenler.empty:
                st.info("Tüm kayıtlı tahminlerin ertesi gün açılış sonuçları zaten doğrulanmış.")
            else:
                with st.spinner("📊 Ertesi gün gerçek sabah 10:00 açılış fiyatları kontrol ediliyor..."):
                    turk_kaynak_fiyat_getir.clear()
                    bekleyen_kodlar = sorted({f"{h}.IS" for h in bekleyenler["Hisse"].dropna()})
                    veri_dogrula = None
                    try:
                        veri_dogrula = yf.download(
                            bekleyen_kodlar, period="10d", group_by="ticker",
                            auto_adjust=True, progress=False, threads=True, timeout=10
                        )
                    except Exception:
                        veri_dogrula = None

                    tz_ist_d = pytz.timezone("Europe/Istanbul")
                    simdi_d = datetime.now(tz_ist_d)
                    bugun_str = simdi_d.strftime("%Y-%m-%d")
                    seans_acik_mi_d = (simdi_d.weekday() < 5) and (simdi_d.hour >= 10)
                    guncellenen_sayac = 0

                    for idx_r, row_k in df_kontrol.iterrows():
                        if "Bekleniyor" not in str(row_k.get("Sonuç", "")):
                            continue
                        h_kod = str(row_k.get("Hisse", "")).strip()
                        s_tam = f"{h_kod}.IS"
                        t_tarih = str(row_k.get("Tahmin Tarihi", "")).strip()
                        try:
                            kap_f = float(str(row_k.get("Kapanış (₺)", 0)).replace(",", "."))
                            if kap_f <= 0:
                                continue

                            gercek_fiyat = None
                            if veri_dogrula is not None and not veri_dogrula.empty:
                                if len(bekleyen_kodlar) == 1:
                                    d_h = veri_dogrula
                                elif isinstance(veri_dogrula.columns, pd.MultiIndex) and s_tam in veri_dogrula.columns.get_level_values(0):
                                    d_h = veri_dogrula[s_tam]
                                else:
                                    d_h = None

                                if d_h is not None and not d_h.empty and isinstance(d_h.index, pd.DatetimeIndex):
                                    d_h = d_h.dropna(subset=["Open"])
                                    tarih_str_idx = d_h.index.strftime("%Y-%m-%d")
                                    sonraki_gunler = d_h[tarih_str_idx > t_tarih]
                                    if not sonraki_gunler.empty:
                                        gercek_fiyat = float(sonraki_gunler["Open"].iat[0])

                            if gercek_fiyat is None and seans_acik_mi_d and t_tarih < bugun_str:
                                gercek_fiyat = _gercek_sabah_acilis_getir(h_kod)

                            if gercek_fiyat is not None and gercek_fiyat > 0:
                                fark_yz = ((gercek_fiyat - kap_f) / kap_f) * 100.0
                                df_kontrol.at[idx_r, "Ertesi Gün Açılış (₺)"] = f"{gercek_fiyat:.2f}"
                                df_kontrol.at[idx_r, "Açılış Farkı (%)"] = f"{fark_yz:+.2f}%"
                                if fark_yz > 0:
                                    df_kontrol.at[idx_r, "Sonuç"] = "✅ Pozitif Açıldı"
                                elif fark_yz == 0:
                                    df_kontrol.at[idx_r, "Sonuç"] = "➖ Yatay Açıldı"
                                else:
                                    df_kontrol.at[idx_r, "Sonuç"] = "❌ Negatif Açıldı"
                                guncellenen_sayac += 1
                        except Exception:
                            pass

                    df_kontrol.to_csv(yarin_kayit_dosyasi, index=False)
                    st.session_state.yarin_gecmis_df = df_kontrol
                    if guncellenen_sayac > 0:
                        st.success(f"✅ **{guncellenen_sayac}** hissenin ertesi gün gerçek açılış sonucu doğrulandı!")
                    else:
                        st.info("Ertesi işlem günü henüz açılmadığı için yeni açılış verisi oluşmamış.")
# ==================== PARÇA 26 / 26 (KISIM 2C-3 - v25.3 - TAM METİN KARTI & CANLI İZLEYİCİ) ====================
    if "yarin_acilis_df" in st.session_state and not st.session_state["yarin_acilis_df"].empty:
        df_ya = st.session_state["yarin_acilis_df"].copy()
        st.success(f"🌅 Ertesi sabah pozitif açılış ihtimali en yüksek **{len(df_ya)}** hisse sıralandı:")
        st.dataframe(
            df_ya,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Sıra": st.column_config.NumberColumn("#", format="%d", width=32),
                "Hisse": st.column_config.TextColumn("Hisse", width=65),
                "Kapanış (₺)": st.column_config.NumberColumn("Kapanış", format="%.2f ₺", width=80),
                "Günlük (%)": st.column_config.NumberColumn("Günlük (%)", format="%.2f%%", width=80),
                "Açılış Puanı": st.column_config.ProgressColumn("🏆 Açılış Puanı", min_value=0, max_value=100, format="%d", width=110),
                "Pozitif Açılış Olasılığı (%)": st.column_config.NumberColumn("🎯 Olasılık", format="%.1f%%", width=80),
                "Hacim Katı": st.column_config.NumberColumn("Hacim", format="%.2fx", width=68),
                "Tahmin Sebepleri": st.column_config.TextColumn("📋 Neden Pozitif Açılabilir?", width="large")
            }
        )
        with st.expander("📋 Yarın Açılış Adayları — Tam Metin Analiz Kartları", expanded=True):
            for _, r_ya in df_ya.iterrows():
                st.markdown(
                    f"""
                    <div style="background-color:#13291e;border-left:5px solid #00e676;padding:10px 14px;border-radius:6px;margin-bottom:8px;">
                        <div style="font-size:1.0rem;font-weight:700;color:#ffffff;">
                            #{int(r_ya['Sıra'])} • {r_ya['Hisse']} | Kapanış: {float(r_ya['Kapanış (₺)']):.2f} ₺ (%{float(r_ya['Günlük (%)']):+.2f}) | Puan: {int(r_ya['Açılış Puanı'])}/100 | Olasılık: %{float(r_ya['Pozitif Açılış Olasılığı (%)']):.1f}
                        </div>
                        <div style="color:#e2e8f0;font-size:0.92rem;margin-top:5px;line-height:1.45;">
                            {pc_simge_duzelt(r_ya['Tahmin Sebepleri'])}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

    if not st.session_state.yarin_gecmis_df.empty:
        st.divider()
        df_yg = st.session_state.yarin_gecmis_df
        tamamlanan_yg = df_yg[df_yg["Sonuç"].astype(str).str.contains("Açıldı")]
        pozitif_yg = df_yg[df_yg["Sonuç"].astype(str).str.contains("Pozitif Açıldı")]
        top_tamam = len(tamamlanan_yg)
        basari_yg_oran = (len(pozitif_yg) / top_tamam * 100.0) if top_tamam > 0 else 0.0

        ym1, ym2, ym3 = st.columns(3)
        ym1.metric("Toplam Kayıtlı Tahmin", f"{len(df_yg)} Adet")
        ym2.metric("Doğrulanan Açılış", f"{top_tamam} Adet")
        ym3.metric("Pozitif Açılış Başarı Oranı", f"%{basari_yg_oran:.1f}" if top_tamam > 0 else "Ertesi Gün Bekleniyor")

        with st.expander("📜 Yarın Açılış Tahmin Geçmişi & Doğrulama Tablosu", expanded=True):
            st.dataframe(
                df_yg,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Tahmin Sebepleri": st.column_config.TextColumn("Tahmin Sebepleri", width="large")
                }
            )
            yd1, yd2 = st.columns(2)
            with yd1:
                st.download_button(
                    "📥 Tahmin Geçmişini İndir (CSV)",
                    data=df_yg.to_csv(index=False).encode("utf-8"),
                    file_name="yunus_yarin_acilis_gecmisi.csv",
                    mime="text/csv",
                    use_container_width=True,
                    key="yarin_acilis_csv_indir"
                )
            with yd2:
                if st.button("🧹 Tahmin Geçmişini Temizle", use_container_width=True, key="yarin_acilis_sil_btn"):
                    bos_yg = pd.DataFrame(columns=yarin_kolonlar)
                    bos_yg.to_csv(yarin_kayit_dosyasi, index=False)
                    st.session_state.yarin_gecmis_df = bos_yg
                    st.rerun()

if canli_seans_modu:
    tz_canli = pytz.timezone("Europe/Istanbul")
    simdi_canli = datetime.now(tz_canli)
    seans_aktif_mi = (simdi_canli.weekday() < 5) and (9 <= simdi_canli.hour <= 18)

    @st.fragment(run_every=60)
    def _canli_seans_izleyici():
        simdi_f = datetime.now(pytz.timezone("Europe/Istanbul"))
        saat_bilgi = simdi_f.strftime("%H:%M:%S")
        now_ts = time.time()
        son_ts = st.session_state.get("canli_son_yenileme_ts", 0.0)
        if now_ts - son_ts < 55:
            st.session_state["canli_son_yenileme_ts"] = now_ts
            return

        if not (simdi_f.weekday() < 5 and 9 <= simdi_f.hour <= 18):
            st.session_state["canli_son_yenileme_ts"] = now_ts
            st.toast(f"🌙 Borsa Kapalı ({saat_bilgi}) — Gereksiz veri çekimi duraklatıldı.")
            return

        aktif_tekil = bool(st.session_state.get("tekil_aktif_kod", "").strip())
        aktif_portfoy = "portfoy_df" in st.session_state and not st.session_state.portfoy_df.empty
        if not (aktif_tekil or aktif_portfoy):
            return

        st.session_state["canli_son_yenileme_ts"] = now_ts
        turk_kaynak_fiyat_getir.clear()
        endeks_durumu_getir.clear()
        sektor_endeksleri_ozet_getir.clear()
        intraday_veri_getir.clear()
        gc.collect()
        st.toast(f"⏱️ Canlı Seans Güncellendi ({saat_bilgi})")
        st.rerun(scope="app")

    if seans_aktif_mi:
        _canli_seans_izleyici()
    else:
        st.caption("🌙 BIST seans saatleri (09:00 - 18:59) dışında olduğu için canlı oto-yenileme beklemede.")
