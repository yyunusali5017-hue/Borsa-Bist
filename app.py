import streamlit as st
import borsapy as bp
import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import requests
from bs4 import BeautifulSoup
import time
import io
import warnings

warnings.filterwarnings("ignore")

st.set_page_config(
    page_title="Ünalın BIST Robotu",
    layout="wide"
)
st.title("📈 Ünalın BIST Robotu")

def fiyat_karti_goster(baslik, fiyat, yuzde, onceki=None):
    if yuzde > 0:
        renk = "#00e676"
        arka = "rgba(0, 230, 118, 0.15)"
        isaret = f"▲ +%{yuzde:.2f}"
    elif yuzde < 0:
        renk = "#ff5252"
        arka = "rgba(255, 82, 82, 0.15)"
        isaret = f"▼ %{yuzde:.2f}"
    else:
        renk = "#d0d0d0"
        arka = "rgba(208, 208, 208, 0.15)"
        isaret = f"• %{yuzde:.2f}"

    onceki_html = ""
    if onceki is not None:
        onceki_html = (
            "<div style='color:#e2e8f0;font-size:0.85rem;"
            "margin-top:6px;'>Önceki Kapanış: "
            f"<b>{onceki:.2f} ₺</b></div>"
        )

    st.markdown(f"""
    <div style="padding: 6px 0;">
        <div style="font-size:0.88rem;color:#a0aec0;
            margin-bottom:4px;">{baslik}</div>
        <div style="font-size:2.1rem;font-weight:700;
            color:#ffffff;line-height:1.15;">
            {fiyat:.2f} ₺</div>
        <div style="display:inline-block;
            background-color:{arka};color:{renk};
            padding:3px 10px;border-radius:14px;
            font-size:0.9rem;font-weight:600;
            margin-top:6px;">{isaret}</div>
        {onceki_html}
    </div>
    """, unsafe_allow_html=True)

def degisim_renklendir(val):
    try:
        sayi = float(val)
        if sayi > 0:
            return 'color: #00e676; font-weight: bold;'
        elif sayi < 0:
            return 'color: #ff5252; font-weight: bold;'
        return 'color: #e2e8f0;'
    except Exception:
        return ''

def yuzde_formatla(val):
    try:
        if val is None or pd.isna(val):
            return "-"
        sayi = float(val)
        if sayi > 0:
            return f"+%{sayi:.2f}"
        return f"%{sayi:.2f}"
    except Exception:
        return val
@st.cache_data(ttl=120, show_spinner=False)
def turk_kaynak_fiyat_getir(sembol, api_url=""):
    temiz = sembol.replace(".IS", "").strip().upper()
    bp_ana = "https://bigpara." + "hurriyet.com.tr"
    is_ana = "https://www." + "isyatirim.com.tr"

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": bp_ana + "/"
    }

    if api_url and api_url.strip():
        try:
            hedef = api_url.strip().replace("{SEMBOL}", temiz)
            r = requests.get(hedef, headers=headers, timeout=5)
            if r.status_code == 200:
                j = r.json()
                son = float(j.get("son") or j.get("last") or 0)
                onc = float(j.get("onceki") or j.get("prev") or 0)
                if son > 0 and onc > 0:
                    return son, onc
        except Exception:
            pass

    try:
        df_bp = bp.Ticker(temiz).history(period="5d")
        if df_bp is not None and not df_bp.empty:
            df_bp = df_bp.dropna(subset=["Close"])
            if len(df_bp) >= 2:
                son = float(df_bp["Close"].iat[-1])
                onc = float(df_bp["Close"].iat[-2])
                if son > 0 and onc > 0:
                    return son, onc
    except Exception:
        pass

    try:
        fi = bp.Ticker(temiz).fast_info
        c_son = fi.get("last_price") or fi.get("lastPrice")
        c_onc = fi.get("previous_close") or fi.get("previousClose")
        if c_son and c_onc and float(c_son) > 0 and float(c_onc) > 0:
            return float(c_son), float(c_onc)
    except Exception:
        pass

    try:
        bp_url = bp_ana + "/api/v1/borsa/hisseyuzeysel/" + temiz
        r = requests.get(bp_url, headers=headers, timeout=5)
        if r.status_code == 200:
            veri = r.json().get("data", {}).get("hisseYuzeysel", {})
            son = float(veri.get("son") or veri.get("alis") or 0)
            onc = float(veri.get("oncekiKapanis") or 0)
            if son > 0 and onc > 0:
                return son, onc
    except Exception:
        pass

    try:
        is_url = (
            is_ana
            + "/_layouts/15/Isyatirim.Website/Common/Data.aspx/OneEndeks?endeks="
            + temiz
        )
        r = requests.get(is_url, headers=headers, timeout=5)
        if r.status_code == 200:
            liste = r.json()
            if isinstance(liste, list) and len(liste) > 0:
                son = float(liste[0].get("last") or 0)
                yuzde = float(liste[0].get("dailyChangePercentage") or 0)
                if son > 0:
                    onc = son / (1 + (yuzde / 100.0))
                    return son, round(onc, 4)
    except Exception:
        pass

    return None, None

@st.cache_data(ttl=120, show_spinner=False)
def endeks_durumu_getir(api_url=""):
    try:
        xu100 = None
        try:
            xu100 = bp.Ticker("XU100").history(period="3mo")
        except Exception:
            pass

        if xu100 is None or xu100.empty or len(xu100) < 2:
            xu100 = yf.download(
                "XU100.IS",
                period="3mo",
                auto_adjust=False,
                progress=False
            )

        if isinstance(xu100.columns, pd.MultiIndex):
            xu100.columns = xu100.columns.get_level_values(0)
        xu100 = xu100.dropna(subset=["Close"])

        son = float(xu100["Close"].iat[-1]) if len(xu100) >= 2 else 0.0
        onceki = float(xu100["Close"].iat[-2]) if len(xu100) >= 2 else 0.0
        ema21 = (
            float(xu100["Close"].ewm(span=21).mean().iat[-1])
            if len(xu100) >= 21 else son
        )

        tr_son, tr_onc = turk_kaynak_fiyat_getir("XU100", api_url)
        if tr_son and tr_son > 0 and tr_onc and tr_onc > 0:
            son = tr_son
            onceki = tr_onc

        if son <= 0 or onceki <= 0:
            return 0.0, 0.0, True, "Normal"

        degisim = ((son - onceki) / onceki) * 100
        trend_pozitif = son >= ema21

        if degisim <= -1.5:
            durum = "SERT SATICILI"
        elif degisim < -0.4 and not trend_pozitif:
            durum = "ZAYIF / BASKILI"
        elif degisim >= 0.8 and trend_pozitif:
            durum = "GÜÇLÜ YÜKSELİŞ"
        else:
            durum = "YATAY / DENGELİ"

        return round(son, 2), round(degisim, 2), trend_pozitif, durum
    except Exception:
        return 0.0, 0.0, True, "Normal"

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
        alpha=1/periyot, min_periods=periyot, adjust=False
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
        plus_dm.ewm(alpha=1/periyot, adjust=False).mean() / atr
    )
    minus_di = 100 * (
        minus_dm.ewm(alpha=1/periyot, adjust=False).mean() / atr
    )
    dx_payda = (plus_di + minus_di).replace(0, 1e-9)
    dx = (abs(plus_di - minus_di) / dx_payda) * 100
    return dx.ewm(alpha=1/periyot, adjust=False).mean()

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
    kc_alt = sma - (1.5 * atr)
    kc_ust = sma + (1.5 * atr)

    sikisma = (bb_alt > kc_alt) & (bb_ust < kc_ust)
    orta_hat = (
        (yuksek.rolling(periyot).max() + dusuk.rolling(periyot).min()) / 2
        + sma
    ) / 2
    momentum = kapanis - orta_hat
    return sikisma, momentum

def hesapla_williams_r(yuksek, dusuk, kapanis, periyot=14):
    en_yuksek = yuksek.rolling(window=periyot).max()
    en_dusuk = dusuk.rolling(window=periyot).min()
    payda = (en_yuksek - en_dusuk).replace(0, 1e-9)
    return -100 * ((en_yuksek - kapanis) / payda)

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


def hesapla_fibonacci_ve_pivot(yuksek, dusuk, kapanis, periyot=60):
    tepe = float(yuksek.tail(periyot).max())
    dip = float(dusuk.tail(periyot).min())
    fark = tepe - dip
    fib_618 = tepe - (0.618 * fark)
    fib_382 = tepe - (0.382 * fark)

    son_y = float(yuksek.iloc[-2])
    son_d = float(dusuk.iloc[-2])
    son_k = float(kapanis.iloc[-2])
    pivot = (son_y + son_d + son_k) / 3
    r1 = (2 * pivot) - son_d
    s1 = (2 * pivot) - son_y
    return dip, fib_618, fib_382, tepe, r1, s1

def gecmis_sinyal_karnesi_hesapla(df, vade="Orta Vade"):
    if len(df) < 100:
        return 0, 0.0, 0.0, "Yetersiz Veri"

    if vade == "Günlük Al-Sat":
        tutma_gun, atr_stop_c, atr_hedef_c = 5, 1.35, 1.80
    elif vade == "Orta Vade":
        tutma_gun, atr_stop_c, atr_hedef_c = 15, 1.65, 2.50
    else:
        tutma_gun, atr_stop_c, atr_hedef_c = 30, 2.20, 3.50

    kap = df["Close"].to_numpy()
    yuk = df["High"].to_numpy()
    dus = df["Low"].to_numpy()
    atr = df["ATR"].to_numpy()
    st_yon = df["ST_YON"].to_numpy()
    rsi = df["RSI"].to_numpy()
    cmf = df["CMF"].to_numpy()
    adx = df["ADX"].to_numpy()
    vwap = df["VWAP"].to_numpy()
    psar = df["PSAR"].to_numpy()

    basarili, basarisiz = 0, 0
    getiriler = []
    son_sinyal_idx = -999
    bitis = len(df) - tutma_gun

    for i in range(60, bitis):
        if i - son_sinyal_idx < max(4, tutma_gun // 2):
            continue
        if np.isnan(atr[i]) or np.isnan(rsi[i]) or atr[i] <= 0:
            continue

        sinyal_kosulu = (
            st_yon[i] == 1
            and kap[i] > vwap[i]
            and kap[i] > psar[i]
            and cmf[i] > 0.05
            and adx[i] >= 20
            and 40 <= rsi[i] <= 68
        )
        if not sinyal_kosulu:
            continue

        son_sinyal_idx = i
        giris = kap[i]
        hedef = giris + (atr[i] * atr_hedef_c)
        stop = giris - (atr[i] * atr_stop_c)

        sonuc_bulundu = False
        for j in range(i + 1, i + tutma_gun + 1):
            if dus[j] <= stop:
                basarisiz += 1
                getiriler.append(((stop - giris) / giris) * 100)
                sonuc_bulundu = True
                break
            elif yuk[j] >= hedef:
                basarili += 1
                getiriler.append(((hedef - giris) / giris) * 100)
                sonuc_bulundu = True
                break

        if not sonuc_bulundu:
            degisim_y = ((kap[i + tutma_gun] - giris) / giris) * 100
            getiriler.append(degisim_y)
            if degisim_y > 0:
                basarili += 1
            else:
                basarisiz += 1

    toplam = basarili + basarisiz
    if toplam == 0:
        return 0, 0.0, 0.0, "Sinyal Yok"

    oran = round((basarili / toplam) * 100, 1)
    ort_getiri = round(float(np.mean(getiriler)), 2)
    karne_ozet = f"%{oran:.0f} ({basarili}/{toplam})"
    return toplam, oran, ort_getiri, karne_ozet
@st.cache_data(ttl=3600, show_spinner=False)
def liste_getir():
    temel_sozluk, hisseler = {}, set()
    try:
        df_scr = bp.screen_stocks()
        for _, s in df_scr.iterrows():
            kod = str(s.get('symbol', s.get('Hisse', ''))).strip().upper()
            if kod:
                hisseler.add(f"{kod}.IS")
                temel_sozluk.update({kod: {
                    'fk': (
                        s.get('pe') or s.get('fk') or s.get('F/K')
                        or s.get('price_earnings') or s.get('criteria_7')
                    ),
                    'pddd': (
                        s.get('pb') or s.get('pddd') or s.get('PD/DD')
                        or s.get('price_to_book') or s.get('criteria_8')
                    ),
                    'piyasa_degeri': (
                        s.get('market_cap') or s.get('piyasa_degeri')
                        or s.get('criteria_10')
                    ),
                    'temettu': (
                        s.get('dividend_yield') or s.get('temettu')
                        or s.get('criteria_9')
                    )
                }})
    except Exception:
        pass

    if not hisseler:
        try:
            url = (
                "https://www."
                + "isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/default.aspx"
            )
            yanit = requests.get(url, timeout=10).text
            soup = BeautifulSoup(yanit, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a.get("href", "")
                if "hisse=" in href:
                    parca = href.partition("hisse=")[-1]
                    kod = parca.split("&").pop(0).strip().upper()
                    if len(kod) in (4, 5) and kod.isalpha():
                        hisseler.add(f"{kod}.IS")
        except Exception:
            pass

    if not hisseler:
        yedek = (
            "THYAO", "ASELS", "KCHOL", "SAHOL", "AKBNK",
            "GARAN", "ISCTR", "YKBNK", "TUPRS", "EREGL",
            "BIMAS", "SISE", "FROTO", "TOASO", "TCELL"
        )
        hisseler = {f"{k}.IS" for k in yedek}

    return sorted(list(hisseler)), temel_sozluk

def hisse_analiz_et(
    sembol,
    df,
    temel_veriler,
    filtre_uygula=True,
    ayarlar=None,
    tekil_mod=False,
    manuel_fiyat=0.0,
    endeks_degisim=0.0,
    api_url=""
):
    if ayarlar is None:
        ayarlar = {
            'vade': 'Orta Vade',
            'min_rsi': 35,
            'max_rsi': 75,
            'min_hacim': 0.80,
            'min_tl_hacim': 10_000_000,
            'fk_aktif': False,
            'max_fk': 20.0,
            'trend_sarti': True,
            'sadece_sikisma': False,
            'sadece_patlama': False
        }

    temiz = sembol.replace(".IS", "")
    tv = temel_veriler.get(temiz, {})

    if df is None or df.empty or len(df) < 205:
        try:
            df_bp = bp.Ticker(temiz).history(period="1y")
            if (
                df_bp is not None
                and not df_bp.empty
                and len(df_bp) >= 205
            ):
                df = df_bp.copy()
        except Exception:
            pass

    if df is None or df.empty:
        return None, None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    gerekli = ('Close', 'High', 'Low', 'Open', 'Volume')
    df = df.dropna(subset=gerekli).copy()
    if len(df) < 205:
        return None, None

    oranlar = df["Close"] / df["Close"].shift(1)
    bolunme_noktalari = df.index[oranlar < 0.65]
    for b_tarih in bolunme_noktalari:
        konum = df.index.get_loc(b_tarih)
        if isinstance(konum, slice):
            konum = konum.start
        if konum > 0:
            carpan = float(oranlar.iloc[konum])
            if 0.01 < carpan < 0.65:
                for sutun in ("Open", "High", "Low", "Close"):
                    df.iloc[:konum, df.columns.get_loc(sutun)] *= carpan

    canli_fiyat = None
    resmi_onceki = None

    if tekil_mod:
        tr_son, tr_onc = turk_kaynak_fiyat_getir(temiz, api_url)
        if tr_son and tr_son > 0:
            canli_fiyat = tr_son
        if tr_onc and tr_onc > 0 and tr_son and abs(tr_son - tr_onc) > 0.001:
            resmi_onceki = tr_onc

    if manuel_fiyat is not None and float(manuel_fiyat) > 0:
        canli_fiyat = float(manuel_fiyat)

    tablo_son = float(df.get("Close").iat[-1])
    if (
        canli_fiyat is not None
        and abs(canli_fiyat - tablo_son) > 0.001
    ):
        son_idx = df.index.max()
        df.loc[son_idx, "Close"] = canli_fiyat
        if canli_fiyat > float(df.loc[son_idx, "High"]):
            df.loc[son_idx, "High"] = canli_fiyat
        if canli_fiyat < float(df.loc[son_idx, "Low"]):
            df.loc[son_idx, "Low"] = canli_fiyat

    kapanis = float(df.get("Close").iat[-1])
    acilis = float(df.get("Open").iat[-1])
    en_yuksek_gun = float(df.get("High").iat[-1])

    if (
        resmi_onceki is not None
        and resmi_onceki > 0
        and manuel_fiyat == 0.0
    ):
        onceki_kapanis = resmi_onceki
    else:
        onceki_kapanis = float(df.get("Close").iat[-2])

    getiri = ((kapanis - onceki_kapanis) / onceki_kapanis) * 100
    rolatif_guc = getiri - endeks_degisim

    bugun_h = float(df.get("Volume").iat[-1])
    ort_h20 = float(df.get("Volume").iloc[:-1].tail(20).mean())
    if tekil_mod and bugun_h < (ort_h20 * 0.25) and len(df) >= 2:
        onceki_h = float(df.get("Volume").iat[-2])
        hacim_x = max(bugun_h, onceki_h * 0.8) / ort_h20 if ort_h20 > 0 else 1.0
    else:
        hacim_x = bugun_h / ort_h20 if ort_h20 > 0 else 1.0
@st.cache_data(ttl=3600, show_spinner=False)
def liste_getir():
    temel_sozluk, hisseler = {}, set()
    try:
        df_scr = bp.screen_stocks()
        for _, s in df_scr.iterrows():
            kod = str(s.get('symbol', s.get('Hisse', ''))).strip().upper()
            if kod:
                hisseler.add(f"{kod}.IS")
                temel_sozluk.update({kod: {
                    'fk': (
                        s.get('pe') or s.get('fk') or s.get('F/K')
                        or s.get('price_earnings') or s.get('criteria_7')
                    ),
                    'pddd': (
                        s.get('pb') or s.get('pddd') or s.get('PD/DD')
                        or s.get('price_to_book') or s.get('criteria_8')
                    ),
                    'piyasa_degeri': (
                        s.get('market_cap') or s.get('piyasa_degeri')
                        or s.get('criteria_10')
                    ),
                    'temettu': (
                        s.get('dividend_yield') or s.get('temettu')
                        or s.get('criteria_9')
                    )
                }})
    except Exception:
        pass

    if not hisseler:
        try:
            url = (
                "https://www."
                + "isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/default.aspx"
            )
            yanit = requests.get(url, timeout=10).text
            soup = BeautifulSoup(yanit, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a.get("href", "")
                if "hisse=" in href:
                    parca = href.partition("hisse=")[-1]
                    kod = parca.split("&").pop(0).strip().upper()
                    if len(kod) in (4, 5) and kod.isalpha():
                        hisseler.add(f"{kod}.IS")
        except Exception:
            pass

    if not hisseler:
        yedek = (
            "THYAO", "ASELS", "KCHOL", "SAHOL", "AKBNK",
            "GARAN", "ISCTR", "YKBNK", "TUPRS", "EREGL",
            "BIMAS", "SISE", "FROTO", "TOASO", "TCELL"
        )
        hisseler = {f"{k}.IS" for k in yedek}

    return sorted(list(hisseler)), temel_sozluk

def hisse_analiz_et(
    sembol,
    df,
    temel_veriler,
    filtre_uygula=True,
    ayarlar=None,
    tekil_mod=False,
    manuel_fiyat=0.0,
    endeks_degisim=0.0,
    api_url=""
):
    if ayarlar is None:
        ayarlar = {
            'vade': 'Orta Vade',
            'min_rsi': 35,
            'max_rsi': 75,
            'min_hacim': 0.80,
            'min_tl_hacim': 10_000_000,
            'fk_aktif': False,
            'max_fk': 20.0,
            'trend_sarti': True,
            'sadece_sikisma': False,
            'sadece_patlama': False
        }

    temiz = sembol.replace(".IS", "")
    tv = temel_veriler.get(temiz, {})

    if df is None or df.empty or len(df) < 205:
        try:
            df_bp = bp.Ticker(temiz).history(period="1y")
            if (
                df_bp is not None
                and not df_bp.empty
                and len(df_bp) >= 205
            ):
                df = df_bp.copy()
        except Exception:
            pass

    if df is None or df.empty:
        return None, None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    gerekli = ('Close', 'High', 'Low', 'Open', 'Volume')
    df = df.dropna(subset=gerekli).copy()
    if len(df) < 205:
        return None, None

    oranlar = df["Close"] / df["Close"].shift(1)
    bolunme_noktalari = df.index[oranlar < 0.65]
    for b_tarih in bolunme_noktalari:
        konum = df.index.get_loc(b_tarih)
        if isinstance(konum, slice):
            konum = konum.start
        if konum > 0:
            carpan = float(oranlar.iloc[konum])
            if 0.01 < carpan < 0.65:
                for sutun in ("Open", "High", "Low", "Close"):
                    df.iloc[:konum, df.columns.get_loc(sutun)] *= carpan

    canli_fiyat = None
    resmi_onceki = None

    if tekil_mod:
        tr_son, tr_onc = turk_kaynak_fiyat_getir(temiz, api_url)
        if tr_son and tr_son > 0:
            canli_fiyat = tr_son
        if tr_onc and tr_onc > 0 and tr_son and abs(tr_son - tr_onc) > 0.001:
            resmi_onceki = tr_onc

    if manuel_fiyat is not None and float(manuel_fiyat) > 0:
        canli_fiyat = float(manuel_fiyat)

    tablo_son = float(df.get("Close").iat[-1])
    if (
        canli_fiyat is not None
        and abs(canli_fiyat - tablo_son) > 0.001
    ):
        son_idx = df.index.max()
        df.loc[son_idx, "Close"] = canli_fiyat
        if canli_fiyat > float(df.loc[son_idx, "High"]):
            df.loc[son_idx, "High"] = canli_fiyat
        if canli_fiyat < float(df.loc[son_idx, "Low"]):
            df.loc[son_idx, "Low"] = canli_fiyat

    kapanis = float(df.get("Close").iat[-1])
    acilis = float(df.get("Open").iat[-1])
    en_yuksek_gun = float(df.get("High").iat[-1])

    if (
        resmi_onceki is not None
        and resmi_onceki > 0
        and manuel_fiyat == 0.0
    ):
        onceki_kapanis = resmi_onceki
    else:
        onceki_kapanis = float(df.get("Close").iat[-2])

    getiri = ((kapanis - onceki_kapanis) / onceki_kapanis) * 100
    rolatif_guc = getiri - endeks_degisim

    bugun_h = float(df.get("Volume").iat[-1])
    ort_h20 = float(df.get("Volume").iloc[:-1].tail(20).mean())
    if tekil_mod and bugun_h < (ort_h20 * 0.25) and len(df) >= 2:
        onceki_h = float(df.get("Volume").iat[-2])
        hacim_x = max(bugun_h, onceki_h * 0.8) / ort_h20 if ort_h20 > 0 else 1.0
    else:
        hacim_x = bugun_h / ort_h20 if ort_h20 > 0 else 1.0
    st_cizgi, st_yon = hesapla_supertrend(
        df.get("High"), df.get("Low"), df.get("Close")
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
    will_r = hesapla_williams_r(
        df.get("High"), df.get("Low"), df.get("Close")
    )
    psar_seri = hesapla_psar(
        df.get("High"), df.get("Low"), df.get("Close")
    )

    df = df.assign(
        RSI=hesapla_rsi(df.get("Close"), 14),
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
        WILL_R=will_r,
        PSAR=psar_seri
    )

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
    will_r_son = float(df.get("WILL_R").iat[-1])
    psar_pozitif = kapanis > float(df.get("PSAR").iat[-1])

    govde = abs(kapanis - acilis)
    ust_fitil = en_yuksek_gun - max(kapanis, acilis)
    onceki_yuksek = float(df.get("High").iat[-2])
    temiz_mum = (
        (kapanis > acilis)
        and (ust_fitil <= govde * 1.1)
        and (kapanis > onceki_yuksek)
    )

    son_3_sikisma = bool(df.get("SIKISMA").tail(3).any())
    bugun_sikisma = bool(df.get("SIKISMA").iat[-1])

    patlama_var = bool(
        son_3_sikisma
        and hacim_x >= 1.75
        and getiri >= 1.5
        and cmf_son > 0.05
        and adx_son >= 20
        and adx_son > adx_onceki
        and st_son_yon == 1
        and psar_pozitif
        and temiz_mum
        and will_r_son > -80
    )

    if patlama_var:
        sikisma_etiket = "🚀 ONAYLI PATLAMA"
    elif bugun_sikisma and sqz_mom_son > 0:
        sikisma_etiket = "🔥 POZİTİF SIKIŞMA"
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
    temettu_val = _temel_sayi(tv.get('temettu'))

    if tekil_mod and (fk is None or pddd is None):
        try:
            info_veri = bp.Ticker(temiz).info
            if fk is None:
                fk = _temel_sayi(
                    info_veri.get("trailingPE")
                    or info_veri.get("forwardPE")
                    or info_veri.get("pe")
                )
            if pddd is None:
                pddd = _temel_sayi(
                    info_veri.get("priceToBook")
                    or info_veri.get("pb")
                )
            if temettu_val is None:
                t_ham = info_veri.get("dividendYield")
                if t_ham is not None and float(t_ham) > 0:
                    t_yuzde = (
                        float(t_ham) * 100
                        if float(t_ham) < 1
                        else float(t_ham)
                    )
                    temettu_val = round(t_yuzde, 2)
        except Exception:
            pass

    vade = ayarlar.get('vade', 'Orta Vade')

    if filtre_uygula:
        if ayarlar.get('sadece_patlama', False) and not patlama_var:
            return None, None
        if (
            ayarlar.get('sadece_sikisma', False)
            and not ((bugun_sikisma and sqz_mom_son > 0) or patlama_var)
        ):
            return None, None
        if (kapanis * ort_h20) < ayarlar.get('min_tl_hacim', 10_000_000):
            return None, None
        if hacim_x < ayarlar.get('min_hacim', 0.80):
            return None, None
        min_r = ayarlar.get('min_rsi', 35)
        max_r = ayarlar.get('max_rsi', 75)
        if pd.isna(rsi) or rsi < min_r or rsi > max_r:
            return None, None

        if ayarlar.get('trend_sarti', True):
            if vade == "Günlük Al-Sat":
                if not (kapanis > ema9 and kapanis > vwap and psar_pozitif):
                    return None, None
            elif vade == "Orta Vade":
                if not (kapanis > ema21 and st_son_yon == 1):
                    return None, None
            elif vade == "Uzun Vade":
                if not (kapanis > sma200 and kapanis > ichi_ust):
                    return None, None

        if ayarlar.get('fk_aktif', False):
            max_fk = ayarlar.get('max_fk', 20.0)
            if fk is None or fk > max_fk:
                return None, None

    macd, sig, _ = hesapla_macd(df.get("Close"))
    bbl, bbu_seri = hesapla_bollinger(df.get("Close"))
    df = df.assign(BBL=bbl, BBU=bbu_seri)
    bbu = float(df.get("BBU").iat[-1])
    macd_son = float(macd.iat[-1])
    sig_son = float(sig.iat[-1])

    _, fib_618, fib_382, fib_tepe, piv_r1, piv_s1 = (
        hesapla_fibonacci_ve_pivot(
            df.get("High"), df.get("Low"), df.get("Close"), 60
        )
    )

    if vade == "Günlük Al-Sat":
        al_alt = round(min(ema9, vwap) * 0.995, 2)
        al_ust = round(max(ema9, kapanis) * 1.003, 2)
        stop_loss = round(
            max(kapanis - (atr * 1.35), piv_s1 * 0.995)
            if piv_s1 < kapanis else kapanis - (atr * 1.35), 2
        )
        hedef_1 = round(
            max(kapanis + (atr * 1.8), piv_r1)
            if piv_r1 > kapanis else kapanis + (atr * 1.8), 2
        )
        hedef_2 = round(max(bbu, kapanis + (atr * 2.6)), 2)
    elif vade == "Orta Vade":
        al_alt = round(min(ema21, sma50) * 0.99, 2)
        al_ust = round(kapanis + (atr * 0.4), 2)
        atr_stop = kapanis - (atr * 1.65)
        stop_loss = round(
            max(atr_stop, fib_618 * 0.99) if fib_618 < kapanis else atr_stop, 2
        )
        atr_h1 = kapanis + (atr * 2.5)
        fibo_h1 = fib_382 if (kapanis < fib_382 < kapanis * 1.35) else atr_h1
        hedef_1 = round(max(atr_h1, fibo_h1), 2)
        fibo_h2 = fib_tepe if (kapanis < fib_tepe < kapanis * 1.65) else (kapanis + atr * 3.8)
        hedef_2 = round(max(bbu, fibo_h2, kapanis + (atr * 3.6)), 2)
    else:
        al_alt = round(max(sma50 * 0.98, sma200), 2)
        al_ust = round(kapanis + (atr * 0.6), 2)
        stop_loss = round(kapanis - (atr * 2.2), 2)
        hedef_1 = round(kapanis + (atr * 3.5), 2)
        hedef_2 = round(max(bbu * 1.05, kapanis + (atr * 5.0)), 2)

    risk = max(kapanis - stop_loss, 0.01)
    odul = max(hedef_1 - kapanis, 0.0)
    rr_oran = round(odul / risk, 2)
    gecmis_adet, gecmis_oran, gecmis_getiri, karne_ozet = (
        gecmis_sinyal_karnesi_hesapla(df, vade=vade)
    )

    al_onay = sum([
        kapanis > vwap,
        st_son_yon == 1,
        kapanis > ichi_ust,
        obv_pozitif,
        macd_son > sig_son,
        40 <= rsi <= 68,
        cmf_son > 0.05,
        psar_pozitif,
        adx_son >= 20
    ])

    endeks_baskili = endeks_degisim <= -1.5

    if (
        kapanis < stop_loss
        or (st_son_yon == -1 and macd_son < sig_son)
    ):
        karar = "🛑 STOP / SAT"
        ozet = "Trend bozuldu, stop seviyesine dikkat edilmeli."
    elif getiri <= -3.0:
        karar = "⚠️ SERT DÜŞÜŞ / BEKLE"
        ozet = (
            "Hissede bugün sert satış var; taban oluşumu ve "
            "stop seviyesi yakından izlenmeli."
        )
    elif rsi >= 75 or mfi >= 82 or will_r_son > -10:
        karar = "🔴 KAR AL / AŞIRI ALIM"
        ozet = "Fiyat aşırı alım bölgesinde, kâr realizasyonu düşünülebilir."
    elif endeks_baskili and al_onay >= 6:
        karar = "⚠️ ENDEKS BASKILI (DİKKAT)"
        ozet = "Hisse güçlü ancak BIST100 sert satıcılı; temkinli olunmalı."
    elif patlama_var and al_onay >= 6:
        karar = "🟢 GÜÇLÜ AL (ZIRHLI PATLAMA)"
        ozet = f"Onaylı kırılım başladı! (Geçmiş sinyal başarısı: {karne_ozet})"
    elif al_onay >= 6:
        karar = "🟢 GÜÇLÜ AL"
        ozet = f"Trend ve para girişi onaylı. (Geçmiş sinyal başarısı: {karne_ozet})"
    elif st_son_yon == 1 or kapanis > ema21:
        karar = "🟡 TUT / TREND POZİTİF"
        ozet = "Ana trend yukarı yönlü, pozisyon korunabilir."
    else:
        karar = "⚪ İZLE / NÖTR"
        ozet = "Net alım sinyali için hacim ve direnç kırılımı beklenmeli."

    skor = 0
    skor += 10 if st_son_yon == 1 else 0
    skor += 9 if kapanis > vwap else 0
    skor += 9 if kapanis > ichi_ust else 0
    skor += 8 if psar_pozitif else 0
    skor += 10 if cmf_son > 0.05 else (5 if cmf_son > 0 else 0)
    skor += 8 if adx_son >= 22 else (4 if adx_son >= 18 else 0)
    skor += 10 if patlama_var else (5 if (bugun_sikisma and sqz_mom_son > 0) else 0)
    skor += 7 if rolatif_guc >= 1.0 else (3 if rolatif_guc > 0 else 0)
    skor += (
        7 if hacim_x >= 1.75
        else (4 if hacim_x >= 1.1 else 2)
    )
    skor += (
        7 if (kapanis > ema21 > sma50 > sma200)
        else (4 if kapanis > sma50 else 1)
    )
    skor += 6 if macd_son > sig_son else 0
    if 45 <= rsi <= 66:
        skor += 5
    elif 35 <= rsi < 45:
        skor += 3

    if fk is not None and 0 < fk <= 12.0:
        skor += 3
    if pddd is not None and 0 < pddd <= 2.0:
        skor += 3
    if temettu_val is not None and temettu_val >= 3.0:
        skor += 2

    if gecmis_adet >= 3:
        if gecmis_oran >= 70:
            skor += 8
        elif gecmis_oran >= 55:
            skor += 4

    if getiri <= -3.0:
        skor = max(skor - 15, 0)

    sonuc_dict = {
        "Hisse": temiz,
        "Karar / Sinyal": karar,
        "Skor": min(skor, 100),
        "Geçmiş Başarı": karne_ozet,
        "Ort. Sinyal Getiri (%)": gecmis_getiri,
        "Sıkışma / Patlama": sikisma_etiket,
        "F/K": fk,
        "PD/DD": pddd,
        "Temettü (%)": temettu_val,
        "Rölatif Güç (%)": round(rolatif_guc, 2),
        "Oynaklık (%)": round(oynaklik_yuzde, 2),
        "Risk/Ödül": f"1 : {rr_oran}",
        "Trend Gücü (ADX)": round(adx_son, 1),
        "CMF Para Girişi": round(cmf_son, 2),
        "Önceki Fiyat": round(onceki_kapanis, 2),
        "Güncel Fiyat": round(kapanis, 2),
        "Günlük (%)": round(getiri, 2),
        "Al Bölgesi": f"{al_alt} - {al_ust}",
        "Stop-Loss": stop_loss,
        "Hedef 1": hedef_1,
        "Hedef 2": hedef_2,
        "Robot Özeti": ozet
    }
    return sonuc_dict, df

def grafik_ciz(sembol, df, satir_bilgi, sira_no):
    son_60 = df.tail(60).copy()
    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(11, 6.5),
        gridspec_kw={'height_ratios': (3.5, 1)},
        sharex=True
    )
    fig.patch.set_facecolor('#121212')

    ax1.set_facecolor('#1e1e1e')
    ax1.plot(
        son_60.index, son_60.get('Close'),
        label='Fiyat', color='white', linewidth=1.8
    )
    ax1.plot(
        son_60.index, son_60.get('ST'),
        label='SuperTrend', color='#00e676', linewidth=1.3
    )
    ax1.scatter(
        son_60.index, son_60.get('PSAR'),
        label='Parabolic SAR', color='#00e5ff', s=12, alpha=0.8
    )
    ax1.plot(
        son_60.index, son_60.get('SMA50'),
        label='Orta Vade Ort.', color='#ffab00', linewidth=1
    )
    ax1.plot(
        son_60.index, son_60.get('SMA200'),
        label='Uzun Vade Ort.', color='#ff5252', linewidth=1.1
    )

    h1 = satir_bilgi.get('Hedef 1')
    h2 = satir_bilgi.get('Hedef 2')
    sl = satir_bilgi.get('Stop-Loss')

    ax1.axhline(
        h1, color='#69f0ae', linestyle='--',
        linewidth=1.1, label=f"Hedef 1: {h1}"
    )
    ax1.axhline(
        h2, color='#ff4444', linestyle='--',
        linewidth=1.1, label=f"Hedef 2: {h2}"
    )
    ax1.axhline(
        sl, color='#ff9800', linestyle=':',
        linewidth=1.3, label=f"Stop-Loss: {sl}"
    )

    hisse_adi = satir_bilgi.get('Hisse')
    sinyal_adi = satir_bilgi.get('Karar / Sinyal')
    skor_deger = satir_bilgi.get('Skor')
    sp_durum = satir_bilgi.get('Sıkışma / Patlama', '')
    ek_etiket = (
        f" | {sp_durum}" if sp_durum != "Normal" else ""
    )

    ax1.set_title(
        f"#{sira_no} - {hisse_adi} | {sinyal_adi} | "
        f"Skor: {skor_deger}/100{ek_etiket}",
        color='white',
        fontsize=11.5
    )
    ax1.legend(
        loc='upper left', facecolor='#1e1e1e',
        labelcolor='white', fontsize=8.5, ncol=2
    )
    ax1.tick_params(colors='white')

    ax2.set_facecolor('#1e1e1e')
    renkler = (
        '#00cc66' if c >= o else '#ff4444'
        for c, o in zip(son_60.get('Close'), son_60.get('Open'))
    )
    ax2.bar(
        son_60.index, son_60.get('Volume'),
        color=list(renkler), alpha=0.8
    )
    ax2.set_ylabel("Hacim", color='white', fontsize=9)
    ax2.tick_params(colors='white')

    plt.tight_layout()
    return fig

def kiyaslama_grafik_ciz(grafik_sozluk):
    fig, ax = plt.subplots(figsize=(11, 5))
    fig.patch.set_facecolor('#121212')
    ax.set_facecolor('#1e1e1e')
    palet = (
        '#00e5ff', '#00cc66', '#ffab00',
        '#bb86fc', '#ff5252', '#03dac6'
    )

    for idx, (sembol, df) in enumerate(grafik_sozluk.items()):
        son_60 = df.tail(60).copy()
        ilk_fiyat = float(son_60.get('Close').iat[0])
        if ilk_fiyat > 0:
            yuzde_seri = (
                (son_60.get('Close') - ilk_fiyat) / ilk_fiyat
            ) * 100
            renk = palet[idx % len(palet)]
            ax.plot(
                son_60.index,
                yuzde_seri,
                label=sembol.replace(".IS", ""),
                color=renk,
                linewidth=2
            )

    ax.axhline(0, color='#888888', linestyle='--', linewidth=0.9)
    ax.set_title(
        "Son 60 İşlem Günü Yüzdesel Getiri Kıyaslaması (%)",
        color='white',
        fontsize=12
    )
    ax.set_ylabel("Getiri (%)", color='white')
    ax.legend(
        loc='upper left', facecolor='#1e1e1e',
        labelcolor='white', fontsize=9
    )
    ax.tick_params(colors='white')
    plt.tight_layout()
    return fig
def tablo_stil_uygula(df, yuzde_sutunlar):
    df_temiz = df.copy()
    iki_hane = (
        "Önceki Fiyat", "Güncel Fiyat", "Stop-Loss",
        "Hedef 1", "Hedef 2", "Maliyet",
        "Kâr/Zarar (₺)", "CMF Para Girişi",
        "Oynaklık (%)", "Günlük (%)",
        "Rölatif Güç (%)", "Kâr/Zarar (%)",
        "Ort. Sinyal Getiri (%)", "F/K", "PD/DD", "Temettü (%)"
    )
    for col in iki_hane:
        if col in df_temiz.columns:
            df_temiz[col] = pd.to_numeric(
                df_temiz[col], errors="coerce"
            ).round(2)

    if "Trend Gücü (ADX)" in df_temiz.columns:
        df_temiz["Trend Gücü (ADX)"] = pd.to_numeric(
            df_temiz["Trend Gücü (ADX)"], errors="coerce"
        ).round(1)

    format_sozluk = {
        "Önceki Fiyat": "{:.2f} ₺",
        "Güncel Fiyat": "{:.2f} ₺",
        "Stop-Loss": "{:.2f} ₺",
        "Hedef 1": "{:.2f} ₺",
        "Hedef 2": "{:.2f} ₺",
        "Maliyet": "{:.2f} ₺",
        "Kâr/Zarar (₺)": "{:+.2f} ₺",
        "CMF Para Girişi": "{:+.2f}",
        "Trend Gücü (ADX)": "{:.1f}",
        "Oynaklık (%)": "%{:.2f}",
        "F/K": "{:.2f}",
        "PD/DD": "{:.2f}",
        "Temettü (%)": "%{:.2f}"
    }
    aktif_format = {
        k: v for k, v in format_sozluk.items()
        if k in df_temiz.columns
    }
    styler = df_temiz.style.format(aktif_format, na_rep="-")

    tum_yuzdeler = list(yuzde_sutunlar) + ["Ort. Sinyal Getiri (%)"]
    for col in tum_yuzdeler:
        if col in df_temiz.columns:
            styler = styler.format(
                {col: yuzde_formatla}, na_rep="-"
            ).map(degisim_renklendir, subset=[col])

    for col in ("Kâr/Zarar (₺)", "CMF Para Girişi"):
        if col in df_temiz.columns:
            styler = styler.map(degisim_renklendir, subset=[col])

    if "Önceki Fiyat" in df_temiz.columns:
        styler = styler.map(
            lambda _: 'color: #e2e8f0;',
            subset=["Önceki Fiyat"]
        )

    return styler

def sutun_ayarlari_getir():
    return {
        "Skor": st.column_config.ProgressColumn(
            "Skor (0-100 | ≥70 Güçlü)",
            help="0-100 arası toplam teknik ve temel puan. 70 ve üzeri güçlü görünümü ifade eder.",
            min_value=0,
            max_value=100,
            format="%d"
        ),
        "Geçmiş Başarı": st.column_config.TextColumn(
            "Geçmiş Başarı (>%55 İdeal)",
            help="Geçmiş benzer sinyallerin kârla sonuçlanma oranı (%55 üzeri daha güvenilirdir)."
        ),
        "Ort. Sinyal Getiri (%)": st.column_config.NumberColumn(
            "Ort. Sinyal Getiri (% >0)",
            help="Geçmiş sinyallerin ortalama yüzdesel getirisi (0'dan büyük olması pozitif beklenti sunar).",
            format="%.2f%%"
        ),
        "F/K": st.column_config.NumberColumn(
            "F/K (0 < F/K ≤12 Ucuz)",
            help="Fiyat/Kazanç oranı. 0 ile 12 arası makul/ucuz, 20 üzeri görece pahalı kabul edilir.",
            format="%.2f"
        ),
        "PD/DD": st.column_config.NumberColumn(
            "PD/DD (0 < PD/DD ≤2 İdeal)",
            help="Piyasa Değeri / Defter Değeri. 2.0 ve altı değerlemeler daha cazip kabul edilir.",
            format="%.2f"
        ),
        "Temettü (%)": st.column_config.NumberColumn(
            "Temettü (% ≥3 Verimli)",
            help="Yıllık temettü verimi (%3.0 ve üzeri yüksek temettü verimliliğine işaret eder).",
            format="%.2f%%"
        ),
        "Rölatif Güç (%)": st.column_config.NumberColumn(
            "Rölatif Güç (% >0 Pozitif)",
            help="Hissenin BIST100 endeksine göre farkı (>0 ise endeksten daha güçlüdür).",
            format="%.2f%%"
        ),
        "Oynaklık (%)": st.column_config.NumberColumn(
            "Oynaklık (% 1.5-5 Normal)",
            help="Günlük ortalama fiyat dalgalanma genişliği (ATR bazlı).",
            format="%.2f%%"
        ),
        "Risk/Ödül": st.column_config.TextColumn(
            "Risk/Ödül (≥1:1.5 İdeal)",
            help="Riske edilen 1 birime karşılık Hedef 1 potansiyeli (1:1.5 ve üzeri tercih edilir)."
        ),
        "Trend Gücü (ADX)": st.column_config.NumberColumn(
            "Trend Gücü (ADX >25 Güçlü)",
            help="0-100 arası trend şiddeti. <20 zayıf/yatay, >25 güçlü trendi gösterir.",
            format="%.1f"
        ),
        "CMF Para Girişi": st.column_config.NumberColumn(
            "CMF Para Girişi (-1/+1 | >0.05)",
            help="-1 ile +1 arası para akışı. >0 para girişi, >0.05 güçlü kurumsal alım desteğidir.",
            format="%.2f"
        ),
        "Günlük (%)": st.column_config.NumberColumn(
            "Günlük (%)",
            format="%.2f%%"
        ),
        "Kâr/Zarar (%)": st.column_config.NumberColumn(
            "Kâr/Zarar (%)",
            format="%.2f%%"
        ),
        "Önceki Fiyat": st.column_config.NumberColumn(format="%.2f ₺"),
        "Güncel Fiyat": st.column_config.NumberColumn(format="%.2f ₺"),
        "Stop-Loss": st.column_config.NumberColumn(format="%.2f ₺"),
        "Hedef 1": st.column_config.NumberColumn(format="%.2f ₺"),
        "Hedef 2": st.column_config.NumberColumn(format="%.2f ₺"),
        "Maliyet": st.column_config.NumberColumn(format="%.2f ₺"),
        "Kâr/Zarar (₺)": st.column_config.NumberColumn(format="%.2f ₺"),
        "Robot Özeti": st.column_config.TextColumn(width="large"),
    }
with st.sidebar:
    st.header("🔌 Veri Kaynağı Ayarları")
    st.caption(
        "Sistem otomatik olarak borsapy, Bigpara ve İş Yatırım "
        "kaynaklarından güncel veriyi çeker."
    )
    harici_api_url = st.text_input(
        "Özel Aracı Kurum API URL (Opsiyonel)",
        value="",
        placeholder="https://kurum.com{SEMBOL}"
    )

xu_fiyat, xu_degisim, xu_trend, xu_durum = endeks_durumu_getir(harici_api_url)
if xu_fiyat > 0:
    if xu_degisim <= -1.5:
        st.error(
            f"🛡️ **ENDEKS KALKANI AKTİF — BIST100:** {xu_fiyat:,.2f} "
            f"(%{xu_degisim:.2f}) | Durum: **{xu_durum}** — "
            "Piyasada sert satış baskısı var, robot alım sinyallerini temkinli moda aldı."
        )
    elif xu_degisim < -0.4:
        st.warning(
            f"🛡️ **BIST100 Endeks Durumu:** {xu_fiyat:,.2f} "
            f"(%{xu_degisim:.2f}) | Görünüm: **{xu_durum}** — "
            "Endeksten pozitif ayrışan (Rölatif Gücü yüksek) hisselere odaklanın."
        )
    else:
        isaret_xu = "+" if xu_degisim > 0 else ""
        st.info(
            f"🛡️ **BIST100 Endeks Durumu:** {xu_fiyat:,.2f} "
            f"({isaret_xu}%{xu_degisim:.2f}) | Görünüm: **{xu_durum}**"
        )

sekme1, sekme2, sekme3, sekme4 = st.tabs((
    "🔍 Tarama",
    "🎯 Tekil Analiz",
    "⚖️ Kıyaslama",
    "💼 Portföy"
))

with sekme1:
    with st.expander(
        "⚙️ Vade Seçimi ve Tarama Ayarları", expanded=True
    ):
        f1, f2, f3 = st.columns(3)
        with f1:
            vade_secimi = st.selectbox(
                "İşlem Vadesi Seçin",
                options=[
                    "Günlük Al-Sat", "Orta Vade", "Uzun Vade"
                ],
                index=1
            )
            trend_sarti = st.checkbox(
                "Yükseliş Trendi Şartını Uygula", value=True
            )
            sadece_al_bolgesi = st.checkbox(
                "Sadece 'GÜÇLÜ AL' Sinyali Verenleri Göster",
                value=False
            )
        with f2:
            rsi_aralik = st.slider(
                "Güç Endeksi (RSI) Aralığı (Min: 10 - Max: 95)",
                min_value=10,
                max_value=95,
                value=(35, 75)
            )
            fk_aktif = st.checkbox(
                "F/K Oranı Filtresini Kullan", value=False
            )
            max_fk = st.number_input(
                "Maksimum F/K Değeri (≤12 Ucuz, ≤20 Makul)",
                min_value=1.0,
                max_value=100.0,
                value=20.0,
                step=1.0,
                disabled=not fk_aktif
            )
            sadece_patlama = st.checkbox(
                "🚀 Sadece Onaylı Patlama Başlayanları Göster",
                value=False
            )
        with f3:
            min_hacim = st.number_input(
                "Minimum Hacim Artışı (x kat | ≥1.0 Ort. Üstü)",
                min_value=0.1,
                max_value=10.0,
                value=0.80,
                step=0.1
            )
            min_tl_milyon = st.number_input(
                "Min. Günlük İşlem Hacmi (Milyon TL | ≥10M)",
                min_value=0.0,
                max_value=500.0,
                value=10.0,
                step=5.0
            )
            sadece_sikisma = st.checkbox(
                "🔥 Sadece Pozitif Sıkışma / Patlama Adayları",
                value=False
            )

    grafik_sayisi = st.slider(
        "Çizilecek Grafik Sayısı (Min: 1 - Max: 20)",
        min_value=1,
        max_value=20,
        value=5
    )

    ayarlar_sozluk = {
        'vade': vade_secimi,
        'min_rsi': rsi_aralik[0],
        'max_rsi': rsi_aralik[1],
        'min_hacim': min_hacim,
        'min_tl_hacim': min_tl_milyon * 1_000_000,
        'fk_aktif': fk_aktif,
        'max_fk': max_fk,
        'trend_sarti': trend_sarti,
        'sadece_sikisma': sadece_sikisma,
        'sadece_patlama': sadece_patlama
    }

    if st.button(
        "🚀 Piyasa Taramasını Başlat", use_container_width=True
    ):
        with st.spinner(
            "Ünalın BIST Robotu tüm hisseleri indikatörler, temel veriler ve geçmiş başarı karnesiyle tarıyor..."
        ):
            hisseler, temel_veriler = liste_getir()
            toplu_veri = {}
            for i in range(0, len(hisseler), 60):
                grup = hisseler[slice(i, i + 60)]
                try:
                    veri = yf.download(
                        grup,
                        period="1y",
                        group_by="ticker",
                        auto_adjust=False,
                        progress=False,
                        threads=True
                    )
                    for s in grup:
                        try:
                            deger = (
                                veri
                                if len(grup) == 1
                                else veri.get(s)
                            )
                            toplu_veri.update({s: deger})
                        except Exception:
                            pass
                except Exception:
                    pass
                time.sleep(0.2)

            sonuclar, grafikler = list(), {}
            ilerleme = st.progress(0)

            for idx_h, sembol in enumerate(hisseler):
                try:
                    satir_bilgi, islenmis_df = hisse_analiz_et(
                        sembol,
                        toplu_veri.get(sembol),
                        temel_veriler,
                        filtre_uygula=True,
                        ayarlar=ayarlar_sozluk,
                        tekil_mod=False,
                        endeks_degisim=xu_degisim,
                        api_url=harici_api_url
                    )
                    if satir_bilgi is not None:
                        sinyal_txt = satir_bilgi.get(
                            "Karar / Sinyal", ""
                        )
                        if (
                            sadece_al_bolgesi
                            and "GÜÇLÜ AL" not in sinyal_txt
                        ):
                            continue
                        sonuclar.append(satir_bilgi)
                        grafikler.update({sembol: islenmis_df})
                except Exception:
                    pass
                if (
                    idx_h % 15 == 0
                    or idx_h == len(hisseler) - 1
                ):
                    ilerleme.progress(
                        (idx_h + 1) / len(hisseler)
                    )

            ilerleme.empty()

            if sonuclar:
                df_sonuc = (
                    pd.DataFrame(sonuclar)
                    .sort_values(by="Skor", ascending=False)
                    .reset_index(drop=True)
                )

                ilk_20_kodlar = df_sonuc.head(20)["Hisse"].tolist()
                guncel_sonuclar = []
                for idx_r, row in df_sonuc.iterrows():
                    kod_h = row["Hisse"]
                    if kod_h in ilk_20_kodlar:
                        sembol_h = f"{kod_h}.IS"
                        yeni_bilgi, yeni_df = hisse_analiz_et(
                            sembol_h,
                            toplu_veri.get(sembol_h),
                            temel_veriler,
                            filtre_uygula=True,
                            ayarlar=ayarlar_sozluk,
                            tekil_mod=True,
                            endeks_degisim=xu_degisim,
                            api_url=harici_api_url
                        )
                        if yeni_bilgi is not None:
                            sinyal_yeni = yeni_bilgi.get("Karar / Sinyal", "")
                            if sadece_al_bolgesi and "GÜÇLÜ AL" not in sinyal_yeni:
                                continue
                            guncel_sonuclar.append(yeni_bilgi)
                            grafikler.update({sembol_h: yeni_df})
                    else:
                        guncel_sonuclar.append(row.to_dict())

                if not guncel_sonuclar:
                    st.warning("Canlı fiyat doğrulaması sonrası kriterlere uyan hisse kalmadı.")
                else:
                    df_sonuc = (
                        pd.DataFrame(guncel_sonuclar)
                        .sort_values(by="Skor", ascending=False)
                        .reset_index(drop=True)
                    )

                    st.success(
                        f"Tarama tamamlandı! **{vade_secimi}** "
                        f"kriterlerine uygun **{len(df_sonuc)}** "
                        "hisse bulundu (İlk 20 hisse güncel kaynaklardan doğrulandı)."
                    )
                    st.dataframe(
                        tablo_stil_uygula(
                            df_sonuc, ["Günlük (%)", "Rölatif Güç (%)"]
                        ),
                        use_container_width=True,
                        column_config=sutun_ayarlari_getir()
                    )

                    buffer = io.BytesIO()
                    with pd.ExcelWriter(
                        buffer, engine='openpyxl'
                    ) as writer:
                        df_sonuc.to_excel(
                            writer,
                            index=False,
                            sheet_name='BIST_Tarama'
                        )
                    st.download_button(
                        "📥 Excel Olarak İndir",
                        data=buffer.getvalue(),
                        file_name="unalin_bist_robotu_tarama.xlsx",
                        mime=(
                            "application/vnd.openxmlformats-"
                            "officedocument.spreadsheetml.sheet"
                        )
                    )

                    adet = min(grafik_sayisi, len(df_sonuc))
                    st.subheader(
                        f"📊 En Yüksek Skorlu İlk {adet} "
                        "Hisse Grafiği"
                    )
                    for idx, satir in df_sonuc.head(
                        grafik_sayisi
                    ).iterrows():
                        sembol_tam = f"{satir.get('Hisse')}.IS"
                        fig = grafik_ciz(
                            sembol_tam,
                            grafikler.get(sembol_tam),
                            satir,
                            idx + 1
                        )
                        st.pyplot(fig)
            else:
                st.warning(
                    "Seçilen zırhlı kriterlere uygun hisse "
                    "bulunamadı. Filtreleri biraz esnetip "
                    "tekrar deneyebilirsiniz."
                )
with sekme2:
    st.subheader(
        "🎯 Tekil Hisse Al / Sat / Tut ve Stop-Loss Sorgulama"
    )
    col_t1, col_t2, col_t3, col_t4 = st.columns(
        (2, 1.5, 1.5, 1)
    )
    with col_t1:
        tek_kod = (
            st.text_input(
                "Hisse Kodunu Yazın (Örn: TUPRS)",
                value="TUPRS"
            )
            .strip()
            .upper()
        )
    with col_t2:
        tek_vade = st.selectbox(
            "Analiz Vadesi",
            ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"],
            index=0,
            key="tek_vade"
        )
    with col_t3:
        banka_fiyat_str = st.text_input(
            "Banka Fiyatı (Opsiyonel)", value=""
        ).strip()
    with col_t4:
        st.write("")
        st.write("")
        tek_buton = st.button(
            "🔎 Analiz Et", use_container_width=True
        )

    if tek_buton and tek_kod:
        temiz_tek = tek_kod.replace(".IS", "")
        sembol_tek = f"{temiz_tek}.IS"
        try:
            banka_fiyat = (
                float(banka_fiyat_str.replace(",", "."))
                if banka_fiyat_str
                else 0.0
            )
        except Exception:
            banka_fiyat = 0.0

        with st.spinner(
            f"{temiz_tek} verileri güncel kaynaklar ve teknik indikatörlerle analiz ediliyor..."
        ):
            _, temel_veriler = liste_getir()
            tek_veri = yf.download(
                sembol_tek,
                period="1y",
                auto_adjust=False,
                progress=False
            )
            tek_ayar = {'vade': tek_vade}
            bilgi, islenmis_df = hisse_analiz_et(
                sembol_tek,
                tek_veri,
                temel_veriler,
                filtre_uygula=False,
                ayarlar=tek_ayar,
                tekil_mod=True,
                manuel_fiyat=banka_fiyat,
                endeks_degisim=xu_degisim,
                api_url=harici_api_url
            )

            if bilgi is not None:
                ozet_txt = bilgi.get('Robot Özeti')
                st.success(
                    f"**{temiz_tek}** ({tek_vade}) — "
                    f"{ozet_txt}"
                )
                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    fiyat_karti_goster(
                        "Güncel Fiyat",
                        bilgi.get('Güncel Fiyat'),
                        bilgi.get('Günlük (%)'),
                        bilgi.get('Önceki Fiyat')
                    )
                m2.metric(
                    "Karar / Sinyal",
                    bilgi.get('Karar / Sinyal')
                )
                m3.metric(
                    "Skor (0-100 | ≥70 Güçlü)", f"{bilgi.get('Skor')} / 100"
                )
                m4.metric(
                    "Stop-Loss",
                    f"{bilgi.get('Stop-Loss')} ₺"
                )

                c1, c2, c3, c4 = st.columns(4)
                c1.info(
                    "🟢 **Al Bölgesi:** "
                    f"{bilgi.get('Al Bölgesi')} ₺"
                )
                c2.warning(
                    "🎯 **Hedef 1:** "
                    f"{bilgi.get('Hedef 1')} ₺"
                )
                c3.error(
                    "🚀 **Hedef 2:** "
                    f"{bilgi.get('Hedef 2')} ₺"
                )
                c4.success(
                    "📊 **Geçmiş Başarı (>%55 İdeal):** "
                    f"{bilgi.get('Geçmiş Başarı')} | "
                    f"Ort: %{bilgi.get('Ort. Sinyal Getiri (%)')}"
                )

                st.dataframe(
                    tablo_stil_uygula(
                        pd.DataFrame([bilgi]),
                        ["Günlük (%)", "Rölatif Güç (%)"]
                    ),
                    use_container_width=True,
                    column_config=sutun_ayarlari_getir()
                )
                st.pyplot(
                    grafik_ciz(
                        sembol_tek, islenmis_df, bilgi, 1
                    )
                )
            else:
                st.error(
                    f"'{temiz_tek}' kodu için yeterli "
                    "veri bulunamadı."
                )
with sekme3:
    st.subheader(
        "⚖️ Hisseleri Rakamlarla ve Grafiklerle Kıyaslayın"
    )
    col_k1, col_k2, col_k3 = st.columns((2.5, 1.5, 1))
    with col_k1:
        kiyas_kodlar = st.text_input(
            "Hisseleri Virgülle Yazın (Örn: THYAO, ASELS, TUPRS)",
            value="THYAO, ASELS, TUPRS"
        ).upper()
    with col_k2:
        kiyas_vade = st.selectbox(
            "Kıyaslama Vadesi",
            ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"],
            index=1,
            key="kiyas_vade"
        )
    with col_k3:
        st.write("")
        st.write("")
        kiyas_buton = st.button(
            "⚖️ Kıyasla", use_container_width=True
        )

    if kiyas_buton and kiyas_kodlar.strip():
        kod_listesi = list(
            dict.fromkeys((
                k.strip().replace(".IS", "")
                for k in kiyas_kodlar.split(",")
                if k.strip()
            ))
        )
        with st.spinner("Seçilen hisseler kıyaslanıyor..."):
            _, temel_veriler = liste_getir()
            kiyas_sonuclar, kiyas_grafikler = list(), {}
            kiyas_ayar = {'vade': kiyas_vade}

            for temiz_kod in kod_listesi:
                sembol_tam = f"{temiz_kod}.IS"
                veri = yf.download(
                    sembol_tam,
                    period="1y",
                    auto_adjust=False,
                    progress=False
                )
                satir_bilgi, islenmis_df = hisse_analiz_et(
                    sembol_tam,
                    veri,
                    temel_veriler,
                    filtre_uygula=False,
                    ayarlar=kiyas_ayar,
                    tekil_mod=True,
                    endeks_degisim=xu_degisim,
                    api_url=harici_api_url
                )
                if satir_bilgi is not None:
                    kiyas_sonuclar.append(satir_bilgi)
                    kiyas_grafikler.update(
                        {sembol_tam: islenmis_df}
                    )

            if kiyas_sonuclar:
                kartlar = st.columns(len(kiyas_sonuclar))
                for sutun, bilgi in zip(
                    kartlar, kiyas_sonuclar
                ):
                    with sutun:
                        h_ad = bilgi.get('Hisse')
                        h_sin = bilgi.get('Karar / Sinyal')
                        st.info(f"**{h_ad}** | {h_sin}")
                        fiyat_karti_goster(
                            "Güncel Fiyat",
                            bilgi.get('Güncel Fiyat'),
                            bilgi.get('Günlük (%)'),
                            bilgi.get('Önceki Fiyat')
                        )
                        st.write(
                            "**Al Bölgesi:** "
                            f"{bilgi.get('Al Bölgesi')} ₺"
                        )
                        st.write(
                            "**Hedef 1:** "
                            f"{bilgi.get('Hedef 1')} ₺"
                        )
                        st.write(
                            "**Hedef 2:** "
                            f"{bilgi.get('Hedef 2')} ₺"
                        )
                        st.write(
                            "**Stop-Loss:** "
                            f"{bilgi.get('Stop-Loss')} ₺"
                        )
                        st.write(
                            "**F/K (≤12) - PD/DD (≤2):** "
                            f"{bilgi.get('F/K') or '-'} / {bilgi.get('PD/DD') or '-'}"
                        )
                        st.write(
                            "**Skor (0-100 | ≥70):** "
                            f"{bilgi.get('Skor')} / 100"
                        )
                        st.write(
                            "**Geçmiş Başarı (>%55):** "
                            f"{bilgi.get('Geçmiş Başarı')}"
                        )

                st.markdown("### 📊 Özet Kıyaslama Tablosu")
                df_kiyas = (
                    pd.DataFrame(kiyas_sonuclar)
                    .sort_values(by="Skor", ascending=False)
                    .reset_index(drop=True)
                )
                st.dataframe(
                    tablo_stil_uygula(
                        df_kiyas,
                        ["Günlük (%)", "Rölatif Güç (%)"]
                    ),
                    use_container_width=True,
                    column_config=sutun_ayarlari_getir()
                )

                if len(kiyas_grafikler) > 1:
                    st.markdown(
                        "### 📈 Son 60 İşlem Günü Yüzdesel "
                        "Performans Kıyaslaması"
                    )
                    st.pyplot(
                        kiyaslama_grafik_ciz(kiyas_grafikler)
                    )

                st.markdown("### 📉 Tekil Grafikler")
                for idx, satir in enumerate(kiyas_sonuclar):
                    sembol_tam = f"{satir.get('Hisse')}.IS"
                    st.pyplot(
                        grafik_ciz(
                            sembol_tam,
                            kiyas_grafikler.get(sembol_tam),
                            satir,
                            idx + 1
                        )
                    )
            else:
                st.warning(
                    "Girilen hisse kodları için veri "
                    "bulunamadı."
                )
with sekme4:
    st.subheader(
        "💼 Portföy Takip Listesi & CSV Yedekleme Sistemi"
    )

    def guvenli_sayi(deger):
        try:
            if deger is None or pd.isna(deger):
                return 0.0
            metin = str(deger).strip().replace(",", ".")
            if metin == "":
                return 0.0
            return float(metin)
        except Exception:
            return 0.0

    kayit_dosyasi = "portfoy_kayit.csv"
    varsayilan_liste = [
        {
            "Hisse": "THYAO",
            "Lot": "100",
            "Maliyet": "310.0",
            "Hedef_Satis": "365.0",
            "Ozel_Stop": "295.0"
        },
        {
            "Hisse": "ASELS",
            "Lot": "200",
            "Maliyet": "72.5",
            "Hedef_Satis": "88.0",
            "Ozel_Stop": "68.0"
        }
    ]

    if "portfoy_df" not in st.session_state:
        try:
            okunan_df = pd.read_csv(kayit_dosyasi, dtype=str)
            st.session_state.portfoy_df = okunan_df
        except Exception:
            st.session_state.portfoy_df = pd.DataFrame(
                varsayilan_liste
            )

    if "editor_sayac" not in st.session_state:
        st.session_state.editor_sayac = 0

    ust_c1, ust_c2, ust_c3 = st.columns((1.5, 1.5, 1.2))
    with ust_c1:
        st.write("")
        hafiza_kaydet = st.button(
            "💾 Tabloyu Düzenle & Kaydet",
            type="primary",
            use_container_width=True
        )
    with ust_c2:
        mevcut_kodlar = [
            str(h).strip().upper()
            for h in st.session_state.portfoy_df.get(
                "Hisse", []
            )
            if pd.notna(h) and str(h).strip() != ""
        ]
        silinecek_hisse = st.selectbox(
            "Silinecek Hisseyi Seçin",
            options=["Seçiniz..."] + mevcut_kodlar,
            label_visibility="collapsed"
        )
    with ust_c3:
        st.write("")
        sil_butonu = st.button(
            "🗑️ Seçili Hisseyi Sil", use_container_width=True
        )

    duzenlenen_portfoy = st.data_editor(
        st.session_state.portfoy_df.astype(str).replace(
            "nan", ""
        ),
        num_rows="dynamic",
        use_container_width=True,
        key=f"portfoy_editor_{st.session_state.editor_sayac}"
    )

    if sil_butonu:
        if silinecek_hisse != "Seçiniz...":
            kalan_df = duzenlenen_portfoy[
                duzenlenen_portfoy["Hisse"]
                .astype(str)
                .str.strip()
                .str.upper()
                != silinecek_hisse
            ].reset_index(drop=True)
            kalan_df.to_csv(kayit_dosyasi, index=False)
            st.session_state.portfoy_df = kalan_df
            st.session_state.editor_sayac += 1
            st.success(
                f"🗑️ **{silinecek_hisse}** portföyden silindi!"
            )
            st.rerun()
        else:
            st.warning(
                "Lütfen önce yanındaki kutudan silmek "
                "istediğiniz hisseyi seçin."
            )

    if hafiza_kaydet:
        temiz_df = duzenlenen_portfoy.copy()
        temiz_df["Hisse"] = (
            temiz_df["Hisse"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.upper()
            .str.replace(".IS", "", regex=False)
        )
        temiz_df = temiz_df[
            ~temiz_df["Hisse"].isin(["", "NONE", "NAN"])
        ].reset_index(drop=True)
        for sutun in (
            "Lot", "Maliyet", "Hedef_Satis", "Ozel_Stop"
        ):
            if sutun in temiz_df.columns:
                temiz_df[sutun] = temiz_df[sutun].apply(
                    lambda x: str(guvenli_sayi(x))
                )
        temiz_df.to_csv(kayit_dosyasi, index=False)
        st.session_state.portfoy_df = temiz_df
        st.session_state.editor_sayac += 1
        st.success("✅ Portföyünüz güncellendi!")
        st.rerun()

    with st.expander(
        "📂 Yedek Dosya İndir / Geri Yükle (CSV)",
        expanded=True
    ):
        y1, y2 = st.columns(2)
        with y1:
            indirilecek_df = duzenlenen_portfoy.copy()
            indirilecek_df["Hisse"] = (
                indirilecek_df["Hisse"]
                .fillna("")
                .astype(str)
                .str.strip()
                .str.upper()
                .str.replace(".IS", "", regex=False)
            )
            indirilecek_df = indirilecek_df[
                ~indirilecek_df["Hisse"].isin(
                    ["", "NONE", "NAN"]
                )
            ]
            for sutun in (
                "Lot", "Maliyet", "Hedef_Satis", "Ozel_Stop"
            ):
                if sutun in indirilecek_df.columns:
                    indirilecek_df[sutun] = indirilecek_df[
                        sutun
                    ].apply(lambda x: str(guvenli_sayi(x)))

            csv_veri = indirilecek_df.to_csv(
                index=False
            ).encode("utf-8")
            st.download_button(
                "📥 Güncel Portföyü İndir (CSV)",
                data=csv_veri,
                file_name="unalin_portfoy_yedek.csv",
                mime="text/csv",
                use_container_width=True
            )
        with y2:
            yuklenen_dosya = st.file_uploader(
                "📤 Yedekten Geri Yükle (CSV)",
                key="csv_yukleyici"
            )
            if yuklenen_dosya is not None:
                if st.button(
                    "🔄 Seçili Dosyayı Tabloya Aktar",
                    type="primary",
                    use_container_width=True
                ):
                    try:
                        yuklenen_dosya.seek(0)
                        okunan = pd.read_csv(
                            yuklenen_dosya,
                            sep=None,
                            engine="python",
                            dtype=str
                        )
                        okunan.columns = [
                            c.strip().replace("\ufeff", "")
                            for c in okunan.columns
                        ]
                        okunan.to_csv(
                            kayit_dosyasi, index=False
                        )
                        st.session_state.portfoy_df = okunan
                        st.session_state.editor_sayac += 1
                        st.success(
                            "✅ Yedek başarıyla tabloya "
                            "aktarıldı!"
                        )
                        st.rerun()
                    except Exception as hata:
                        st.error(f"Dosya okunamadı: {hata}")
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
            use_container_width=True
        )

    if portfoy_tara and not duzenlenen_portfoy.empty:
        temiz_kayit = duzenlenen_portfoy.copy()
        for sutun in (
            "Lot", "Maliyet", "Hedef_Satis", "Ozel_Stop"
        ):
            if sutun in temiz_kayit.columns:
                temiz_kayit[sutun] = temiz_kayit[
                    sutun
                ].apply(lambda x: str(guvenli_sayi(x)))
        temiz_kayit.to_csv(kayit_dosyasi, index=False)
        st.session_state.portfoy_df = temiz_kayit

        with st.spinner(
            "Portföy hisseleri güncel kaynaklardan analiz ediliyor ve alarm "
            "seviyeleri kontrol ediliyor..."
        ):
            _, temel_veriler = liste_getir()
            takip_listesi = []
            alarmlar = []
            toplam_maliyet_tl = 0.0
            toplam_guncel_tl = 0.0

            for _, satir in temiz_kayit.iterrows():
                kod = (
                    str(satir.get("Hisse", ""))
                    .strip()
                    .upper()
                    .replace(".IS", "")
                )
                if not kod or kod in ("NAN", "NONE"):
                    continue

                lot = guvenli_sayi(satir.get("Lot"))
                maliyet = guvenli_sayi(satir.get("Maliyet"))
                hedef_sat = guvenli_sayi(
                    satir.get("Hedef_Satis")
                )
                ozel_stop = guvenli_sayi(
                    satir.get("Ozel_Stop")
                )

                sembol_tam = f"{kod}.IS"
                veri = yf.download(
                    sembol_tam,
                    period="1y",
                    auto_adjust=False,
                    progress=False
                )
                bilgi, _ = hisse_analiz_et(
                    sembol_tam,
                    veri,
                    temel_veriler,
                    filtre_uygula=False,
                    ayarlar={'vade': portfoy_vade},
                    tekil_mod=True,
                    endeks_degisim=xu_degisim,
                    api_url=harici_api_url
                )

                if bilgi is not None:
                    fiyat = float(bilgi.get("Güncel Fiyat"))
                    onceki_f = float(
                        bilgi.get("Önceki Fiyat")
                    )
                    teknik_stop = float(
                        bilgi.get("Stop-Loss")
                    )
                    teknik_hedef1 = float(
                        bilgi.get("Hedef 1")
                    )
                    sinyal = bilgi.get("Karar / Sinyal")

                    maliyet_tutar = lot * maliyet
                    guncel_tutar = lot * fiyat
                    kz_tl = guncel_tutar - maliyet_tutar
                    kz_yuzde = (
                        ((fiyat - maliyet) / maliyet * 100)
                        if maliyet > 0
                        else 0.0
                    )

                    toplam_maliyet_tl += maliyet_tutar
                    toplam_guncel_tl += guncel_tutar

                    alarm_durumu = "✅ Normal Seyir"
                    if ozel_stop > 0 and fiyat <= ozel_stop:
                        alarm_durumu = (
                            "🚨 ÖZEL STOP SEVİYESİ KIRILDI!"
                        )
                        alarmlar.append(
                            f"**{kod}**: Güncel fiyat "
                            f"({fiyat} ₺), belirlediğiniz "
                            f"stop seviyesinin ({ozel_stop} ₺)"
                            " altına indi!"
                        )
                    elif fiyat <= teknik_stop:
                        alarm_durumu = (
                            "🛑 TEKNİK STOP-LOSS KIRILDI!"
                        )
                        alarmlar.append(
                            f"**{kod}**: Güncel fiyat "
                            f"({fiyat} ₺), stop seviyesinin "
                            f"({teknik_stop} ₺) altında!"
                        )
                    elif "STOP / SAT" in sinyal:
                        alarm_durumu = (
                            "⚠️ TREND BOZULDU (Stop Yakın)"
                        )
                        alarmlar.append(
                            f"**{kod}**: Trend zayıfladı "
                            f"(Stop: {teknik_stop} ₺ "
                            "seviyesini yakından izleyin)."
                        )
                    elif (
                        hedef_sat > 0 and fiyat >= hedef_sat
                    ):
                        alarm_durumu = (
                            "🎯 HEDEF SATIŞ FİYATINA ULAŞTI!"
                        )
                        alarmlar.append(
                            f"**{kod}**: Güncel fiyat "
                            f"({fiyat} ₺), belirlediğiniz "
                            f"satış hedefine ({hedef_sat} ₺) "
                            "ulaştı!"
                        )
                    elif (
                        "KAR AL" in sinyal
                        or fiyat >= teknik_hedef1
                    ):
                        alarm_durumu = (
                            "💰 KÂR AL / İZ SÜREN STOP"
                        )
                        alarmlar.append(
                            f"**{kod}**: Güncel fiyat "
                            f"({fiyat} ₺), ilk hedefe "
                            f"({teknik_hedef1} ₺) ulaştı. "
                            f"Stop seviyenizi maliyetinize ({maliyet:.2f} ₺) çekebilirsiniz."
                        )
                    elif (
                        maliyet > 0
                        and kz_yuzde >= 5.0
                        and ozel_stop < maliyet
                    ):
                        alarm_durumu = (
                            "🛡️ İZ SÜREN STOP (MALİYETE ÇEK)"
                        )
                        alarmlar.append(
                            f"**{kod}**: Kârınız **+%{kz_yuzde:.2f}** "
                            f"oldu. Özel stopunuzu maliyetinize ({maliyet:.2f} ₺) çekerek kârı koruyun."
                        )
                    elif "GÜÇLÜ AL" in sinyal:
                        alarm_durumu = (
                            "🟢 EKLEME / ALIM FIRSATI"
                        )
                        alarmlar.append(
                            f"**{kod}**: Tüm göstergeler "
                            "yeniden 'GÜÇLÜ AL' sinyali "
                            "üretiyor."
                        )

                    takip_listesi.append({
                        "Hisse": kod,
                        "Alarm Durumu": alarm_durumu,
                        "Karar / Sinyal": sinyal,
                        "Geçmiş Başarı": bilgi.get("Geçmiş Başarı"),
                        "Lot": int(lot),
                        "Maliyet": round(maliyet, 2),
                        "Önceki Fiyat": onceki_f,
                        "Güncel Fiyat": fiyat,
                        "Kâr/Zarar (₺)": round(kz_tl, 2),
                        "Kâr/Zarar (%)": round(kz_yuzde, 2),
                        "Stop-Loss": teknik_stop,
                        "Hedef 1": teknik_hedef1
                    })

            if takip_listesi:
                genel_kz_tl = (
                    toplam_guncel_tl - toplam_maliyet_tl
                )
                genel_kz_yuzde = (
                    ((genel_kz_tl / toplam_maliyet_tl) * 100)
                    if toplam_maliyet_tl > 0
                    else 0.0
                )

                st.markdown("### 📊 Portföy Genel Özeti")
                pm1, pm2, pm3 = st.columns(3)
                pm1.metric(
                    "Toplam Maliyet",
                    f"{toplam_maliyet_tl:,.2f} ₺"
                )
                pm2.metric(
                    "Güncel Portföy Değeri",
                    f"{toplam_guncel_tl:,.2f} ₺"
                )
                with pm3:
                    fiyat_karti_goster(
                        "Toplam Net Kâr / Zarar",
                        genel_kz_tl,
                        genel_kz_yuzde
                    )

                if alarmlar:
                    st.markdown(
                        "### 🔔 Aktif Uyarılar ve Alarmlar"
                    )
                    for u in alarmlar:
                        st.warning(u)
                else:
                    st.success(
                        "Portföyünüzdeki hisselerde şu an "
                        "kritik bir stop veya hedef alarmı "
                        "bulunmuyor."
                    )

                st.markdown("### 📋 Portföy Takip Tablosu")
                st.dataframe(
                    tablo_stil_uygula(
                        pd.DataFrame(takip_listesi),
                        ["Kâr/Zarar (%)"]
                    ),
                    use_container_width=True,
                    column_config=sutun_ayarlari_getir()
                )
