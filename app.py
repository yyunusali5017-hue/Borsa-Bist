import streamlit as st
import borsapy as bp
import yfinance as yf
import pandas as pd
import matplotlib.pyplot as plt
import requests
from bs4 import BeautifulSoup
import time
import io
import warnings

warnings.filterwarnings("ignore")

st.set_page_config(page_title="BIST Pro İndikatör & Portföy Robotu", layout="wide")
st.title("📈 BIST Pro (VWAP • SuperTrend • Ichimoku • OBV) & Portföy Robotu")

def hesapla_rsi(seri, periyot=14):
    fark = seri.diff()
    kazanc = fark.clip(lower=0)
    kayip = -1 * fark.clip(upper=0)
    rs = kazanc.ewm(com=periyot - 1, min_periods=periyot).mean() / kayip.ewm(com=periyot - 1, min_periods=periyot).mean()
    return 100 - (100 / (1 + rs))

def hesapla_macd(seri):
    macd = seri.ewm(span=12, adjust=False).mean() - seri.ewm(span=26, adjust=False).mean()
    sinyal = macd.ewm(span=9, adjust=False).mean()
    return macd, sinyal, macd - sinyal

def hesapla_bollinger(seri, periyot=20, std_carpan=2):
    sma = seri.rolling(window=periyot).mean()
    std = seri.rolling(window=periyot).std()
    return sma - (std * std_carpan), sma + (std * std_carpan)

def hesapla_stokastik(yuksek, dusuk, kapanis, k_periyot=14, d_periyot=3):
    en_dusuk = dusuk.rolling(window=k_periyot).min()
    en_yuksek = yuksek.rolling(window=k_periyot).max()
    k = 100 * ((kapanis - en_dusuk) / (en_yuksek - en_dusuk).replace(0, 1e-9))
    return k, k.rolling(window=d_periyot).mean()

def hesapla_atr(yuksek, dusuk, kapanis, periyot=14):
    tr1 = yuksek - dusuk
    tr2 = (yuksek - kapanis.shift()).abs()
    tr3 = (dusuk - kapanis.shift()).abs()
    tr = pd.concat((tr1, tr2, tr3), axis=1).max(axis=1)
    return tr.rolling(window=periyot).mean()

def hesapla_adx(yuksek, dusuk, kapanis, periyot=14):
    plus_dm = yuksek.diff()
    minus_dm = -dusuk.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)
    atr = hesapla_atr(yuksek, dusuk, kapanis, periyot)
    plus_di = 100 * (plus_dm.ewm(alpha=1/periyot).mean() / atr.replace(0, 1e-9))
    minus_di = 100 * (minus_dm.ewm(alpha=1/periyot).mean() / atr.replace(0, 1e-9))
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, 1e-9)) * 100
    return dx.ewm(alpha=1/periyot).mean()

def hesapla_mfi(yuksek, dusuk, kapanis, hacim, periyot=14):
    tipik_fiyat = (yuksek + dusuk + kapanis) / 3
    para_akisi = tipik_fiyat * hacim
    pozitif_akis = para_akisi.where(tipik_fiyat > tipik_fiyat.shift(1), 0.0)
    negatif_akis = para_akisi.where(tipik_fiyat < tipik_fiyat.shift(1), 0.0)
    pozitif_toplam = pozitif_akis.rolling(window=periyot).sum()
    negatif_toplam = negatif_akis.rolling(window=periyot).sum()
    mfi_orani = pozitif_toplam / negatif_toplam.replace(0, 1e-9)
    return 100 - (100 / (1 + mfi_orani))
def hesapla_vwap(yuksek, dusuk, kapanis, hacim, periyot=20):
    tipik = (yuksek + dusuk + kapanis) / 3
    tp_hacim = tipik * hacim
    return tp_hacim.rolling(window=periyot).sum() / hacim.rolling(window=periyot).sum().replace(0, 1e-9)

def hesapla_supertrend(yuksek, dusuk, kapanis, periyot=10, carpan=3.0):
    atr = hesapla_atr(yuksek, dusuk, kapanis, periyot)
    hl2 = (yuksek + dusuk) / 2
    ust_bant = hl2 + (carpan * atr)
    alt_bant = hl2 - (carpan * atr)
    
    st_cizgi = pd.Series(index=kapanis.index, dtype=float)
    yon = pd.Series(1, index=kapanis.index, dtype=int)
    
    for i in range(1, len(kapanis)):
        if pd.isna(atr.iloc[i]):
            continue
        if kapanis.iloc[i] > ust_bant.iloc[i-1]:
            yon.iloc[i] = 1
        elif kapanis.iloc[i] < alt_bant.iloc[i-1]:
            yon.iloc[i] = -1
        else:
            yon.iloc[i] = yon.iloc[i-1]
            if yon.iloc[i] == 1 and alt_bant.iloc[i] < alt_bant.iloc[i-1]:
                alt_bant.iloc[i] = alt_bant.iloc[i-1]
            if yon.iloc[i] == -1 and ust_bant.iloc[i] > ust_bant.iloc[i-1]:
                ust_bant.iloc[i] = ust_bant.iloc[i-1]
        st_cizgi.iloc[i] = alt_bant.iloc[i] if yon.iloc[i] == 1 else ust_bant.iloc[i]
    return st_cizgi, yon

def hesapla_ichimoku(yuksek, dusuk):
    tenkan = (yuksek.rolling(window=9).max() + dusuk.rolling(window=9).min()) / 2
    kijun = (yuksek.rolling(window=26).max() + dusuk.rolling(window=26).min()) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(26)
    senkou_b = ((yuksek.rolling(window=52).max() + dusuk.rolling(window=52).min()) / 2).shift(26)
    return senkou_a, senkou_b

def hesapla_obv(kapanis, hacim):
    degisim = kapanis.diff()
    yon = degisim.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
    obv = (hacim * yon).cumsum()
    obv_ema = obv.ewm(span=20, adjust=False).mean()
    return obv, obv_ema
def liste_getir():
    temel_sozluk, hisseler = {}, set()
    try:
        df_scr = bp.screen_stocks()
        for _, s in df_scr.iterrows():
            kod = str(s.get('symbol', '')).strip().upper()
            if kod:
                hisseler.add(f"{kod}.IS")
                temel_sozluk.update({kod: {
                    'canli_fiyat': s.get('close', s.get('price', s.get('last'))),
                    'canli_degisim': s.get('change', s.get('change_percent', s.get('pct_change'))),
                    'fk': s.get('pe', s.get('criteria_7')),
                    'pddd': s.get('pb', s.get('criteria_8')),
                    'piyasa_degeri': s.get('market_cap', s.get('criteria_10')),
                    'temettu': s.get('dividend_yield', s.get('criteria_9'))
                }})
    except Exception:
        pass

    if not hisseler:
        try:
            url = "https://isyatirim.com.tr"
            soup = BeautifulSoup(requests.get(url, timeout=10).text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a.get("href", "")
                if "hisse=" in href:
                    kod = href.partition("hisse=")[-1].split("&").pop(0).strip().upper()
                    if len(kod) in (4, 5) and kod.isalpha():
                        hisseler.add(f"{kod}.IS")
        except Exception:
            pass

    if not hisseler:
        yedek = ("THYAO", "ASELS", "KCHOL", "SAHOL", "AKBNK", "GARAN", "ISCTR", "YKBNK", "TUPRS", "EREGL", "BIMAS", "SISE", "FROTO", "TOASO", "TCELL")
        hisseler = {f"{k}.IS" for k in yedek}

    return sorted(list(hisseler)), temel_sozluk

def hisse_analiz_et(sembol, df, temel_veriler, filtre_uygula=True, ayarlar=None, tekil_mod=False, manuel_fiyat=0.0):
    if ayarlar is None:
        ayarlar = {
            'vade': 'Orta Vade',
            'min_rsi': 35,
            'max_rsi': 75,
            'min_hacim': 0.60,
            'min_tl_hacim': 5_000_000,
            'fk_aktif': False,
            'max_fk': 20.0,
            'trend_sarti': True
        }

    temiz = sembol.replace(".IS", "")
    tv = temel_veriler.get(temiz, {})

    if df is None or df.empty or len(df) < 205:
        try:
            df_bp = bp.Ticker(temiz).history(period="1y")
            if df_bp is not None and not df_bp.empty and len(df_bp) >= 205:
                df = df_bp.copy()
        except Exception:
            pass

    if df is None or df.empty:
        return None, None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.dropna(subset=('Close', 'High', 'Low', 'Open', 'Volume')).copy()
    if len(df) < 205:
        return None, None

    canli_fiyat = None
    canli_degisim = None
    resmi_onceki = None

    if tv.get('canli_fiyat') is not None and pd.notna(tv.get('canli_fiyat')) and float(tv.get('canli_fiyat')) > 0:
        canli_fiyat = float(tv.get('canli_fiyat'))
    if tv.get('canli_degisim') is not None and pd.notna(tv.get('canli_degisim')):
        canli_degisim = float(tv.get('canli_degisim'))

    if tekil_mod:
        try:
            fi = bp.Ticker(temiz).fast_info
            son_d = fi.get('last_price', fi.get('lastPrice'))
            onc_d = fi.get('previous_close', fi.get('previousClose'))
            if son_d is not None and float(son_d) > 0:
                canli_fiyat = float(son_d)
            if onc_d is not None and float(onc_d) > 0:
                resmi_onceki = float(onc_d)
        except Exception:
            pass

    if manuel_fiyat is not None and float(manuel_fiyat) > 0:
        canli_fiyat = float(manuel_fiyat)
        canli_degisim = None

    tablo_son_fiyat = float(df.get("Close").iat[-1])
    if canli_fiyat is not None and abs(canli_fiyat - tablo_son_fiyat) > 0.001:
        son_indeks = df.index.max()
        df.loc[son_indeks, "Close"] = canli_fiyat
        if canli_fiyat > float(df.loc[son_indeks, "High"]):
            df.loc[son_indeks, "High"] = canli_fiyat
        if canli_fiyat < float(df.loc[son_indeks, "Low"]):
            df.loc[son_indeks, "Low"] = canli_fiyat

    kapanis = float(df.get("Close").iat[-1])

    if canli_degisim is not None and manuel_fiyat == 0.0:
        getiri = canli_degisim
    elif resmi_onceki is not None and resmi_onceki > 0:
        getiri = ((kapanis - resmi_onceki) / resmi_onceki) * 100
    else:
        dun = float(df.get("Close").iat[-2])
        getiri = ((kapanis - dun) / dun) * 100

    bugun_h = float(df.get("Volume").iat[-1])
    ort_h20 = float(df.get("Volume").iloc[:-1].tail(20).mean())
    hacim_x = bugun_h / ort_h20 if ort_h20 > 0 else 1.0
    st_cizgi, st_yon = hesapla_supertrend(df.get("High"), df.get("Low"), df.get("Close"))
    senkou_a, senkou_b = hesapla_ichimoku(df.get("High"), df.get("Low"))
    obv, obv_ema = hesapla_obv(df.get("Close"), df.get("Volume"))

    df = df.assign(
        RSI=hesapla_rsi(df.get("Close"), 14),
        EMA9=df.get("Close").ewm(span=9, adjust=False).mean(),
        EMA21=df.get("Close").ewm(span=21, adjust=False).mean(),
        SMA50=df.get("Close").rolling(window=50).mean(),
        SMA200=df.get("Close").rolling(window=200).mean(),
        ATR=hesapla_atr(df.get("High"), df.get("Low"), df.get("Close"), 14),
        ADX=hesapla_adx(df.get("High"), df.get("Low"), df.get("Close"), 14),
        MFI=hesapla_mfi(df.get("High"), df.get("Low"), df.get("Close"), df.get("Volume"), 14),
        VWAP=hesapla_vwap(df.get("High"), df.get("Low"), df.get("Close"), df.get("Volume"), 20),
        ST=st_cizgi,
        ST_YON=st_yon,
        ICHI_A=senkou_a,
        ICHI_B=senkou_b,
        OBV=obv,
        OBV_EMA=obv_ema
    )

    rsi = float(df.get("RSI").iat[-1])
    ema9 = float(df.get("EMA9").iat[-1])
    ema21 = float(df.get("EMA21").iat[-1])
    sma50 = float(df.get("SMA50").iat[-1])
    sma200 = float(df.get("SMA200").iat[-1])
    atr = float(df.get("ATR").iat[-1])
    adx = float(df.get("ADX").iat[-1])
    mfi = float(df.get("MFI").iat[-1])
    vwap = float(df.get("VWAP").iat[-1])
    st_son_yon = int(df.get("ST_YON").iat[-1])
    ichi_ust = max(float(df.get("ICHI_A").iat[-1]), float(df.get("ICHI_B").iat[-1]))
    obv_pozitif = float(df.get("OBV").iat[-1]) > float(df.get("OBV_EMA").iat[-1])

    fk, pddd = tv.get('fk'), tv.get('pddd')
    vade = ayarlar.get('vade', 'Orta Vade')

    if filtre_uygula:
        if (kapanis * ort_h20) < ayarlar.get('min_tl_hacim', 5_000_000):
            return None, None
        if hacim_x < ayarlar.get('min_hacim', 0.60):
            return None, None
        if pd.isna(rsi) or rsi < ayarlar.get('min_rsi', 35) or rsi > ayarlar.get('max_rsi', 75):
            return None, None

        if ayarlar.get('trend_sarti', True):
            if vade == "Günlük Al-Sat" and not (kapanis > ema9 and kapanis > vwap):
                return None, None
            elif vade == "Orta Vade" and not (kapanis > ema21 and st_son_yon == 1):
                return None, None
            elif vade == "Uzun Vade" and not (kapanis > sma200 and kapanis > ichi_ust):
                return None, None

        if ayarlar.get('fk_aktif', False):
            max_fk = ayarlar.get('max_fk', 20.0)
            if fk is None or pd.isna(fk) or float(fk) <= 0 or float(fk) > max_fk:
                return None, None

    macd, sig, _ = hesapla_macd(df.get("Close"))
    bbl, bbu_seri = hesapla_bollinger(df.get("Close"))
    df = df.assign(BBL=bbl, BBU=bbu_seri)
    bbu = float(df.get("BBU").iat[-1])
    sk, sd = hesapla_stokastik(df.get("High"), df.get("Low"), df.get("Close"))

    macd_son, sig_son = float(macd.iat[-1]), float(sig.iat[-1])
    sk_son, sd_son = float(sk.iat[-1]), float(sd.iat[-1])

    if vade == "Günlük Al-Sat":
        al_alt = round(min(ema9, vwap) * 0.995, 2)
        al_ust = round(max(ema9, kapanis) * 1.003, 2)
        stop_loss = round(kapanis - (atr * 1.1), 2)
        hedef_1 = round(kapanis + (atr * 1.6), 2)
        hedef_2 = round(max(bbu, kapanis + (atr * 2.4)), 2)
    elif vade == "Orta Vade":
        al_alt = round(min(ema21, sma50) * 0.99, 2)
        al_ust = round(kapanis + (atr * 0.4), 2)
        stop_loss = round(kapanis - (atr * 1.6), 2)
        hedef_1 = round(kapanis + (atr * 2.4), 2)
        hedef_2 = round(max(bbu, kapanis + (atr * 3.5)), 2)
    else:
        al_alt = round(max(sma50 * 0.98, sma200), 2)
        al_ust = round(kapanis + (atr * 0.6), 2)
        stop_loss = round(kapanis - (atr * 2.2), 2)
        hedef_1 = round(kapanis + (atr * 3.5), 2)
        hedef_2 = round(max(bbu * 1.05, kapanis + (atr * 5.0)), 2)

    al_onay = sum([
        kapanis > vwap,
        st_son_yon == 1,
        kapanis > ichi_ust,
        obv_pozitif,
        macd_son > sig_son,
        40 <= rsi <= 68
    ])

    if kapanis < stop_loss or (st_son_yon == -1 and macd_son < sig_son):
        karar = "🛑 STOP / SAT"
    elif rsi >= 74 or mfi >= 82:
        karar = "🔴 KAR AL / AŞIRI ALIM"
    elif al_onay >= 5:
        karar = "🟢 GÜÇLÜ AL"
    elif st_son_yon == 1 or kapanis > ema21:
        karar = "🟡 TUT / TREND POZİTİF"
    else:
        karar = "⚪ İZLE / NÖTR"

    skor = 0
    skor += 12 if kapanis > vwap else 0
    skor += 15 if st_son_yon == 1 else 0
    skor += 13 if kapanis > ichi_ust else 0
    skor += 12 if obv_pozitif else 0
    skor += 10 if hacim_x >= 1.3 else (6 if hacim_x >= 0.9 else 3)
    skor += 12 if (kapanis > ema21 > sma50 > sma200) else (7 if kapanis > sma50 else 2)
    skor += 10 if macd_son > sig_son else 0
    if 45 <= rsi <= 66:
        skor += 10
    elif 35 <= rsi < 45:
        skor += 6
    if adx >= 22:
        skor += 6

    fk_y = round(float(fk), 2) if (fk is not None and pd.notna(fk)) else "-"
    pd_y = round(float(pddd), 2) if (pddd is not None and pd.notna(pddd)) else "-"

    sonuc_dict = {
        "Hisse": temiz,
        "Sinyal": karar,
        "Skor": min(skor, 100),
        "Fiyat": round(kapanis, 2),
        "Getiri(%)": round(getiri, 2),
        "VWAP": "Üstü ✅" if kapanis > vwap else "Altı ❌",
        "SuperTrend": "AL 🟢" if st_son_yon == 1 else "SAT 🔴",
        "Ichimoku": "Bulut Üstü ☁️" if kapanis > ichi_ust else "Bulut Altı",
        "OBV": "Para Girişi 📈" if obv_pozitif else "Zayıf 📉",
        "Al Bölgesi": f"{al_alt} - {al_ust}",
        "Stop-Loss": stop_loss,
        "Hedef 1": hedef_1,
        "Hedef 2": hedef_2,
        "Hacim(x)": round(hacim_x, 2),
        "RSI": round(rsi, 1),
        "F/K": fk_y,
        "PD/DD": pd_y
    }
    return sonuc_dict, df
def grafik_ciz(sembol, df, satir_bilgi, sira_no):
    son_60 = df.tail(60).copy()
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(11, 8.5), gridspec_kw={'height_ratios': (3.2, 1, 1)}, sharex=True)
    fig.patch.set_facecolor('#121212')

    ax1.set_facecolor('#1e1e1e')
    ax1.plot(son_60.index, son_60.get('Close'), label='Kapanış', color='white', linewidth=1.7)
    ax1.plot(son_60.index, son_60.get('VWAP'), label='VWAP', color='#00e5ff', linestyle='-.', linewidth=1.1)
    ax1.plot(son_60.index, son_60.get('ST'), label='SuperTrend', color='#76ff03', linewidth=1.3)
    ax1.plot(son_60.index, son_60.get('SMA50'), label='SMA 50', color='#ffab00', linewidth=1)
    ax1.plot(son_60.index, son_60.get('SMA200'), label='SMA 200', color='#ff5252', linewidth=1.1)
    ax1.fill_between(son_60.index, son_60.get('ICHI_A'), son_60.get('ICHI_B'), color='#26a69a', alpha=0.18, label='Ichimoku Bulutu')

    ax1.axhline(satir_bilgi.get('Hedef 1'), color='#69f0ae', linestyle='--', linewidth=1, label=f"Hedef 1: {satir_bilgi.get('Hedef 1')}")
    ax1.axhline(satir_bilgi.get('Hedef 2'), color='#ff4444', linestyle='--', linewidth=1, label=f"Hedef 2: {satir_bilgi.get('Hedef 2')}")
    ax1.axhline(satir_bilgi.get('Stop-Loss'), color='#ff9800', linestyle=':', linewidth=1.2, label=f"Stop: {satir_bilgi.get('Stop-Loss')}")

    ax1.set_title(f"#{sira_no} - {satir_bilgi.get('Hisse')} | {satir_bilgi.get('Sinyal')} | Skor: {satir_bilgi.get('Skor')}", color='white', fontsize=12)
    ax1.legend(loc='upper left', facecolor='#1e1e1e', labelcolor='white', fontsize=8, ncol=2)
    ax1.tick_params(colors='white')

    ax2.set_facecolor('#1e1e1e')
    renkler = ('#00cc66' if c >= o else '#ff4444' for c, o in zip(son_60.get('Close'), son_60.get('Open')))
    ax2.bar(son_60.index, son_60.get('Volume'), color=list(renkler), alpha=0.8)
    ax2.tick_params(colors='white')

    ax3.set_facecolor('#1e1e1e')
    ax3.plot(son_60.index, son_60.get('RSI'), label='RSI (14)', color='#bb86fc', linewidth=1.2)
    ax3.plot(son_60.index, son_60.get('MFI'), label='MFI (14)', color='#03dac6', linewidth=1.2)
    ax3.axhline(30, color='#00cc66', linestyle='--', linewidth=0.8)
    ax3.axhline(70, color='#ff4444', linestyle='--', linewidth=0.8)
    ax3.set_ylim(10, 95)
    ax3.legend(loc='upper left', facecolor='#1e1e1e', labelcolor='white', fontsize=8)
    ax3.tick_params(colors='white')

    plt.tight_layout()
    return fig

def kiyaslama_grafik_ciz(grafik_sozluk):
    fig, ax = plt.subplots(figsize=(11, 5))
    fig.patch.set_facecolor('#121212')
    ax.set_facecolor('#1e1e1e')
    renk_paleti = ('#00e5ff', '#00cc66', '#ffab00', '#bb86fc', '#ff5252', '#03dac6')

    for idx, (sembol, df) in enumerate(grafik_sozluk.items()):
        son_60 = df.tail(60).copy()
        ilk_fiyat = float(son_60.get('Close').iat[0])
        if ilk_fiyat > 0:
            yuzde_seri = ((son_60.get('Close') - ilk_fiyat) / ilk_fiyat) * 100
            renk = renk_paleti[idx % len(renk_paleti)]
            ax.plot(son_60.index, yuzde_seri, label=sembol.replace(".IS", ""), color=renk, linewidth=2)

    ax.axhline(0, color='#888888', linestyle='--', linewidth=0.9)
    ax.set_title("Son 60 İşlem Günü Yüzdesel Getiri Kıyaslaması (%)", color='white', fontsize=12)
    ax.set_ylabel("Getiri (%)", color='white')
    ax.legend(loc='upper left', facecolor='#1e1e1e', labelcolor='white', fontsize=9)
    ax.tick_params(colors='white')
    plt.tight_layout()
    return fig

sekme1, sekme2, sekme3, sekme4 = st.tabs((
    "🔍 Genel Piyasa Taraması",
    "🎯 Tekil Hisse Analizi",
    "⚖️ Hisse Kıyaslama",
    "💼 Portföy & Alarm"
))
with sekme1:
    with st.expander("⚙️ Vade Seçimi ve Pro Tarama Kriterleri", expanded=True):
        f1, f2, f3 = st.columns(3)
        with f1:
            vade_secimi = st.selectbox("İşlem Vadesi Seçin", options=["Günlük Al-Sat", "Orta Vade", "Uzun Vade"], index=1)
            trend_sarti = st.checkbox("Pro Vade Şartını Uygula (VWAP / SuperTrend / Ichimoku)", value=True)
            sadece_al_bolgesi = st.checkbox("Sadece 'GÜÇLÜ AL' Sinyali Verenleri Göster", value=False)
        with f2:
            rsi_aralik = st.slider("RSI (14) Standart Aralığı", min_value=10, max_value=95, value=(35, 75))
            fk_aktif = st.checkbox("F/K Oranı Filtresini Devreye Al", value=False)
            max_fk = st.number_input("Maksimum F/K Değeri", min_value=1.0, max_value=100.0, value=20.0, step=1.0, disabled=not fk_aktif)
        with f3:
            min_hacim = st.number_input("Minimum Hacim Çarpanı (x kat)", min_value=0.1, max_value=10.0, value=0.60, step=0.1)
            min_tl_milyon = st.number_input("Min. Günlük İşlem Hacmi (Milyon TL)", min_value=0.0, max_value=500.0, value=5.0, step=5.0)

    grafik_sayisi = st.slider("Çizilecek Grafik Sayısı", min_value=1, max_value=20, value=5)

    ayarlar_sozluk = {
        'vade': vade_secimi,
        'min_rsi': rsi_aralik[0],
        'max_rsi': rsi_aralik[1],
        'min_hacim': min_hacim,
        'min_tl_hacim': min_tl_milyon * 1_000_000,
        'fk_aktif': fk_aktif,
        'max_fk': max_fk,
        'trend_sarti': trend_sarti
    }

    if st.button("🚀 Pro Taramayı Başlat", use_container_width=True):
        with st.spinner("Tüm BIST hisseleri VWAP, SuperTrend, Ichimoku ve OBV ile taranıyor..."):
            hisseler, temel_veriler = liste_getir()
            toplu_veri = {}
            for i in range(0, len(hisseler), 60):
                grup = hisseler[slice(i, i + 60)]
                try:
                    veri = yf.download(grup, period="1y", group_by="ticker", auto_adjust=False, progress=False, threads=True)
                    for s in grup:
                        try:
                            toplu_veri.update({s: veri if len(grup) == 1 else veri.get(s)})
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
                        sembol, toplu_veri.get(sembol), temel_veriler,
                        filtre_uygula=True, ayarlar=ayarlar_sozluk, tekil_mod=False
                    )
                    if satir_bilgi is not None:
                        if sadece_al_bolgesi and "GÜÇLÜ AL" not in satir_bilgi.get("Sinyal", ""):
                            continue
                        sonuclar.append(satir_bilgi)
                        grafikler.update({sembol: islenmis_df})
                except Exception:
                    pass
                if idx_h % 15 == 0 or idx_h == len(hisseler) - 1:
                    ilerleme.progress((idx_h + 1) / len(hisseler))

            ilerleme.empty()

            if sonuclar:
                df_sonuc = pd.DataFrame(sonuclar).sort_values(by="Skor", ascending=False).reset_index(drop=True)
                st.success(f"Tarama tamamlandı! {len(hisseler)} hisse içinde **{vade_secimi}** kriterlerine uygun **{len(df_sonuc)}** hisse bulundu.")
                st.dataframe(df_sonuc, use_container_width=True)

                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                    df_sonuc.to_excel(writer, index=False, sheet_name='BIST_Pro_Tarama')
                st.download_button(
                    "📥 Excel Olarak İndir",
                    data=buffer.getvalue(),
                    file_name="bist_pro_tarama.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

                st.subheader(f"📊 En Yüksek Skorlu İlk {min(grafik_sayisi, len(df_sonuc))} Hisse Grafiği")
                for idx, satir in df_sonuc.head(grafik_sayisi).iterrows():
                    sembol_tam = f"{satir.get('Hisse')}.IS"
                    fig = grafik_ciz(sembol_tam, grafikler.get(sembol_tam), satir, idx + 1)
                    st.pyplot(fig)
            else:
                st.warning("Seçilen kriterlere uygun hisse bulunamadı. Filtreleri biraz esnetip tekrar deneyebilirsiniz.")
with sekme2:
    st.subheader("🎯 Tekil Hisse Al / Sat / Tut ve Stop-Loss Sorgulama")
    col_t1, col_t2, col_t3, col_t4 = st.columns((2, 1.5, 1.5, 1))
    with col_t1:
        tek_kod = st.text_input("Hisse Kodunu Yazın (Örn: TUPRS)", value="TUPRS").strip().upper()
    with col_t2:
        tek_vade = st.selectbox("Analiz Vadesi", ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"], index=0, key="tek_vade")
    with col_t3:
        banka_fiyat_str = st.text_input("Banka Fiyatı (Opsiyonel)", value="").strip()
    with col_t4:
        st.write("")
        st.write("")
        tek_buton = st.button("🔎 Analiz Et", use_container_width=True)

    if tek_buton and tek_kod:
        temiz_tek = tek_kod.replace(".IS", "")
        sembol_tek = f"{temiz_tek}.IS"
        try:
            banka_fiyat = float(banka_fiyat_str.replace(",", ".")) if banka_fiyat_str else 0.0
        except Exception:
            banka_fiyat = 0.0

        with st.spinner(f"{temiz_tek} verileri çekiliyor..."):
            _, temel_veriler = liste_getir()
            tek_veri = yf.download(sembol_tek, period="1y", auto_adjust=False, progress=False)
            tek_ayar = {'vade': tek_vade}
            bilgi, islenmis_df = hisse_analiz_et(
                sembol_tek, tek_veri, temel_veriler,
                filtre_uygula=False, ayarlar=tek_ayar,
                tekil_mod=True, manuel_fiyat=banka_fiyat
            )

            if bilgi is not None:
                st.success(f"{temiz_tek} ({tek_vade}) analizi tamamlandı!")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Son Fiyat", f"{bilgi.get('Fiyat')} ₺", f"%{bilgi.get('Getiri(%)')}")
                m2.metric("Karar / Sinyal", bilgi.get('Sinyal'))
                m3.metric("Skor", f"{bilgi.get('Skor')} / 100")
                m4.metric("Stop-Loss", f"{bilgi.get('Stop-Loss')} ₺")

                c1, c2, c3 = st.columns(3)
                c1.info(f"🟢 **Al Bölgesi:** {bilgi.get('Al Bölgesi')} ₺")
                c2.warning(f"🎯 **Hedef 1:** {bilgi.get('Hedef 1')} ₺")
                c3.error(f"🚀 **Hedef 2:** {bilgi.get('Hedef 2')} ₺")

                st.dataframe(pd.DataFrame([bilgi]), use_container_width=True)
                st.pyplot(grafik_ciz(sembol_tek, islenmis_df, bilgi, 1))
            else:
                st.error(f"'{temiz_tek}' kodu için yeterli veri bulunamadı.")

with sekme3:
    st.subheader("⚖️ Hisseleri Rakamlarla ve Grafiklerle Kıyaslayın")
    col_k1, col_k2, col_k3 = st.columns((2.5, 1.5, 1))
    with col_k1:
        kiyas_kodlar = st.text_input("Hisseleri Virgülle Yazın (Örn: THYAO, ASELS, TUPRS)", value="THYAO, ASELS, TUPRS").upper()
    with col_k2:
        kiyas_vade = st.selectbox("Kıyaslama Vadesi", ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"], index=1, key="kiyas_vade")
    with col_k3:
        st.write("")
        st.write("")
        kiyas_buton = st.button("⚖️ Kıyasla", use_container_width=True)

    if kiyas_buton and kiyas_kodlar.strip():
        kod_listesi = list(dict.fromkeys((k.strip().replace(".IS", "") for k in kiyas_kodlar.split(",") if k.strip())))
        with st.spinner("Seçilen hisseler kıyaslanıyor..."):
            _, temel_veriler = liste_getir()
            kiyas_sonuclar, kiyas_grafikler = list(), {}
            kiyas_ayar = {'vade': kiyas_vade}

            for temiz_kod in kod_listesi:
                sembol_tam = f"{temiz_kod}.IS"
                veri = yf.download(sembol_tam, period="1y", auto_adjust=False, progress=False)
                satir_bilgi, islenmis_df = hisse_analiz_et(
                    sembol_tam, veri, temel_veriler,
                    filtre_uygula=False, ayarlar=kiyas_ayar, tekil_mod=True
                )
                if satir_bilgi is not None:
                    kiyas_sonuclar.append(satir_bilgi)
                    kiyas_grafikler.update({sembol_tam: islenmis_df})

            if kiyas_sonuclar:
                kartlar = st.columns(len(kiyas_sonuclar))
                for sutun, bilgi in zip(kartlar, kiyas_sonuclar):
                    with sutun:
                        st.info(f"**{bilgi.get('Hisse')}** | {bilgi.get('Sinyal')}")
                        st.metric("Güncel Fiyat", f"{bilgi.get('Fiyat')} ₺", f"%{bilgi.get('Getiri(%)')}")
                        st.write(f"**Al Bölgesi:** {bilgi.get('Al Bölgesi')} ₺")
                        st.write(f"**Hedef 1:** {bilgi.get('Hedef 1')} ₺")
                        st.write(f"**Hedef 2:** {bilgi.get('Hedef 2')} ₺")
                        st.write(f"**Stop-Loss:** {bilgi.get('Stop-Loss')} ₺")
                        st.write(f"**Skor:** {bilgi.get('Skor')} / 100")

                st.markdown("### 📊 Detaylı Rakamsal Kıyaslama Tablosu")
                df_kiyas = pd.DataFrame(kiyas_sonuclar).sort_values(by="Skor", ascending=False).reset_index(drop=True)
                st.dataframe(df_kiyas, use_container_width=True)

                if len(kiyas_grafikler) > 1:
                    st.markdown("### 📈 Son 60 İşlem Günü Yüzdesel Performans Kıyaslaması")
                    st.pyplot(kiyaslama_grafik_ciz(kiyas_grafikler))

                st.markdown("### 📉 Tekil Teknik Analiz Grafikleri")
                for idx, satir in enumerate(kiyas_sonuclar):
                    sembol_tam = f"{satir.get('Hisse')}.IS"
                    st.pyplot(grafik_ciz(sembol_tam, kiyas_grafikler.get(sembol_tam), satir, idx + 1))
            else:
                st.warning("Girilen hisse kodları için veri bulunamadı.")
with sekme4:
    st.subheader("💼 Portföy Takip Listesi & CSV Yedekleme Sistemi")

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
        {"Hisse": "THYAO", "Lot": "100", "Maliyet": "310.0", "Hedef_Satis": "365.0", "Ozel_Stop": "295.0"},
        {"Hisse": "ASELS", "Lot": "200", "Maliyet": "72.5", "Hedef_Satis": "88.0", "Ozel_Stop": "68.0"}
    ]

    if "portfoy_df" not in st.session_state:
        try:
            okunan_df = pd.read_csv(kayit_dosyasi, dtype=str)
            st.session_state.portfoy_df = okunan_df
        except Exception:
            st.session_state.portfoy_df = pd.DataFrame(varsayilan_liste)

    if "editor_sayac" not in st.session_state:
        st.session_state.editor_sayac = 0

    ust_c1, ust_c2, ust_c3 = st.columns((1.5, 1.5, 1.2))
    with ust_c1:
        st.write("")
        hafiza_kaydet = st.button("💾 Tabloyu Düzenle & Kaydet", type="primary", use_container_width=True)
    with ust_c2:
        mevcut_kodlar = [
            str(h).strip().upper()
            for h in st.session_state.portfoy_df.get("Hisse", [])
            if pd.notna(h) and str(h).strip() != ""
        ]
        silinecek_hisse = st.selectbox(
            "Silinecek Hisseyi Seçin",
            options=["Seçiniz..."] + mevcut_kodlar,
            label_visibility="collapsed"
        )
    with ust_c3:
        st.write("")
        sil_butonu = st.button("🗑️ Seçili Hisseyi Sil", use_container_width=True)

    duzenlenen_portfoy = st.data_editor(
        st.session_state.portfoy_df.astype(str).replace("nan", ""),
        num_rows="dynamic",
        use_container_width=True,
        key=f"portfoy_editor_{st.session_state.editor_sayac}"
    )

    if sil_butonu:
        if silinecek_hisse != "Seçiniz...":
            kalan_df = duzenlenen_portfoy[
                duzenlenen_portfoy["Hisse"].astype(str).str.strip().str.upper() != silinecek_hisse
            ].reset_index(drop=True)
            kalan_df.to_csv(kayit_dosyasi, index=False)
            st.session_state.portfoy_df = kalan_df
            st.session_state.editor_sayac += 1
            st.success(f"🗑️ **{silinecek_hisse}** portföyden silindi!")
            st.rerun()
        else:
            st.warning("Lütfen önce yanındaki kutudan silmek istediğiniz hisseyi seçin.")

    if hafiza_kaydet:
        temiz_df = duzenlenen_portfoy.copy()
        temiz_df["Hisse"] = temiz_df["Hisse"].fillna("").astype(str).str.strip().str.upper().str.replace(".IS", "", regex=False)
        temiz_df = temiz_df[~temiz_df["Hisse"].isin(["", "NONE", "NAN"])].reset_index(drop=True)
        for sutun in ("Lot", "Maliyet", "Hedef_Satis", "Ozel_Stop"):
            if sutun in temiz_df.columns:
                temiz_df[sutun] = temiz_df[sutun].apply(lambda x: str(guvenli_sayi(x)))
        temiz_df.to_csv(kayit_dosyasi, index=False)
        st.session_state.portfoy_df = temiz_df
        st.session_state.editor_sayac += 1
        st.success("✅ Portföyünüz güncellendi!")
        st.rerun()

    with st.expander("📂 Yedek Dosya İndir / Geri Yükle (CSV)", expanded=True):
        y1, y2 = st.columns(2)
        with y1:
            indirilecek_df = duzenlenen_portfoy.copy()
            indirilecek_df["Hisse"] = indirilecek_df["Hisse"].fillna("").astype(str).str.strip().str.upper().str.replace(".IS", "", regex=False)
            indirilecek_df = indirilecek_df[~indirilecek_df["Hisse"].isin(["", "NONE", "NAN"])]
            for sutun in ("Lot", "Maliyet", "Hedef_Satis", "Ozel_Stop"):
                if sutun in indirilecek_df.columns:
                    indirilecek_df[sutun] = indirilecek_df[sutun].apply(lambda x: str(guvenli_sayi(x)))

            csv_veri = indirilecek_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "📥 Güncel Portföyü İndir (CSV)",
                data=csv_veri,
                file_name="portfoy_yedek.csv",
                mime="text/csv",
                use_container_width=True
            )
        with y2:
            yuklenen_dosya = st.file_uploader("📤 Yedekten Geri Yükle (CSV)", key="csv_yukleyici")
            if yuklenen_dosya is not None:
                if st.button("🔄 Seçili Dosyayı Tabloya Aktar", type="primary", use_container_width=True):
                    try:
                        yuklenen_dosya.seek(0)
                        okunan = pd.read_csv(yuklenen_dosya, sep=None, engine="python", dtype=str)
                        okunan.columns = [c.strip().replace("\ufeff", "") for c in okunan.columns]
                        okunan.to_csv(kayit_dosyasi, index=False)
                        st.session_state.portfoy_df = okunan
                        st.session_state.editor_sayac += 1
                        st.success("✅ Yedek başarıyla tabloya aktarıldı!")
                        st.rerun()
                    except Exception as hata:
                        st.error(f"Dosya okunamadı: {hata}")
    col_btn1, col_btn2 = st.columns((1.5, 2.5))
    with col_btn1:
        portfoy_vade = st.selectbox("Teknik Alarm Vadesi", ["Günlük Al-Sat", "Orta Vade", "Uzun Vade"], index=0, key="portfoy_vade")
    with col_btn2:
        st.write("")
        st.write("")
        portfoy_tara = st.button("🔔 Portföyü Analiz Et & Alarmları Kontrol Et", use_container_width=True)

    if portfoy_tara and not duzenlenen_portfoy.empty:
        temiz_kayit = duzenlenen_portfoy.copy()
        for sutun in ("Lot", "Maliyet", "Hedef_Satis", "Ozel_Stop"):
            if sutun in temiz_kayit.columns:
                temiz_kayit[sutun] = temiz_kayit[sutun].apply(lambda x: str(guvenli_sayi(x)))
        temiz_kayit.to_csv(kayit_dosyasi, index=False)
        st.session_state.portfoy_df = temiz_kayit

        with st.spinner("Portföy hisseleri analiz ediliyor ve alarm seviyeleri kontrol ediliyor..."):
            _, temel_veriler = liste_getir()
            takip_listesi = []
            alarmlar = []
            toplam_maliyet_tl = 0.0
            toplam_guncel_tl = 0.0

            for _, satir in temiz_kayit.iterrows():
                kod = str(satir.get("Hisse", "")).strip().upper().replace(".IS", "")
                if not kod or kod in ("NAN", "NONE"):
                    continue

                lot = guvenli_sayi(satir.get("Lot"))
                maliyet = guvenli_sayi(satir.get("Maliyet"))
                hedef_sat = guvenli_sayi(satir.get("Hedef_Satis"))
                ozel_stop = guvenli_sayi(satir.get("Ozel_Stop"))

                sembol_tam = f"{kod}.IS"
                veri = yf.download(sembol_tam, period="1y", auto_adjust=False, progress=False)
                bilgi, _ = hisse_analiz_et(
                    sembol_tam, veri, temel_veriler,
                    filtre_uygula=False, ayarlar={'vade': portfoy_vade}, tekil_mod=True
                )

                if bilgi is not None:
                    fiyat = float(bilgi.get("Fiyat"))
                    teknik_stop = float(bilgi.get("Stop-Loss"))
                    teknik_hedef1 = float(bilgi.get("Hedef 1"))
                    sinyal = bilgi.get("Sinyal")

                    maliyet_tutar = lot * maliyet
                    guncel_tutar = lot * fiyat
                    kz_tl = guncel_tutar - maliyet_tutar
                    kz_yuzde = ((fiyat - maliyet) / maliyet * 100) if maliyet > 0 else 0.0

                    toplam_maliyet_tl += maliyet_tutar
                    toplam_guncel_tl += guncel_tutar

                    alarm_durumu = "✅ Normal Seyir"
                    if ozel_stop > 0 and fiyat <= ozel_stop:
                        alarm_durumu = "🚨 ÖZEL STOP SEVİYESİ KIRILDI!"
                        alarmlar.append(f"**{kod}**: Güncel fiyat ({fiyat} ₺), belirlediğiniz stop seviyesinin ({ozel_stop} ₺) altına indi!")
                    elif fiyat <= teknik_stop:
                        alarm_durumu = "🛑 TEKNİK STOP-LOSS KIRILDI!"
                        alarmlar.append(f"**{kod}**: Güncel fiyat ({fiyat} ₺), indikatör stop seviyesinin ({teknik_stop} ₺) altında!")
                    elif "STOP / SAT" in sinyal:
                        alarm_durumu = "⚠️ TREND BOZULDU (Stop Yakın)"
                        alarmlar.append(f"**{kod}**: SuperTrend/MACD göstergeleri zayıfladı (Stop: {teknik_stop} ₺ seviyesini yakından izleyin).")
                    elif hedef_sat > 0 and fiyat >= hedef_sat:
                        alarm_durumu = "🎯 HEDEF SATIŞ FİYATINA ULAŞTI!"
                        alarmlar.append(f"**{kod}**: Güncel fiyat ({fiyat} ₺), belirlediğiniz satış hedefine ({hedef_sat} ₺) ulaştı!")
                    elif "KAR AL" in sinyal or fiyat >= teknik_hedef1:
                        alarm_durumu = "💰 KÂR AL / DİRENÇ BÖLGESİ"
                        alarmlar.append(f"**{kod}**: Güncel fiyat ({fiyat} ₺), ilk teknik hedefe ({teknik_hedef1} ₺) veya aşırı alım bölgesine ulaştı.")
                    elif "GÜÇLÜ AL" in sinyal:
                        alarm_durumu = "🟢 EKLEME / ALIM FIRSATI"
                        alarmlar.append(f"**{kod}**: VWAP, SuperTrend, Ichimoku ve OBV göstergeleri 'GÜÇLÜ AL' sinyali üretiyor.")

                    takip_listesi.append({
                        "Hisse": kod,
                        "Alarm Durumu": alarm_durumu,
                        "Teknik Sinyal": sinyal,
                        "SuperTrend": bilgi.get("SuperTrend"),
                        "VWAP": bilgi.get("VWAP"),
                        "OBV": bilgi.get("OBV"),
                        "Lot": int(lot),
                        "Maliyet": round(maliyet, 2),
                        "Güncel Fiyat": fiyat,
                        "Kâr/Zarar (₺)": round(kz_tl, 2),
                        "Kâr/Zarar (%)": round(kz_yuzde, 2),
                        "Teknik Stop": teknik_stop,
                        "Teknik Hedef 1": teknik_hedef1
                    })

            if takip_listesi:
                genel_kz_tl = toplam_guncel_tl - toplam_maliyet_tl
                genel_kz_yuzde = ((genel_kz_tl / toplam_maliyet_tl) * 100) if toplam_maliyet_tl > 0 else 0.0

                st.markdown("### 📊 Portföy Genel Özeti")
                pm1, pm2, pm3 = st.columns(3)
                pm1.metric("Toplam Maliyet", f"{toplam_maliyet_tl:,.2f} ₺")
                pm2.metric("Güncel Portföy Değeri", f"{toplam_guncel_tl:,.2f} ₺")
                pm3.metric("Toplam Net Kâr / Zarar", f"{genel_kz_tl:,.2f} ₺", f"%{genel_kz_yuzde:.2f}")

                if alarmlar:
                    st.markdown("### 🔔 Aktif Uyarılar ve Alarmlar")
                    for u in alarmlar:
                        st.warning(u)
                else:
                    st.success("Portföyünüzdeki hisselerde şu an kritik bir stop veya hedef alarmı bulunmuyor.")

                st.markdown("### 📋 Detaylı Portföy Takip Tablosu")
                st.dataframe(pd.DataFrame(takip_listesi), use_container_width=True)
