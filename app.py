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

st.set_page_config(page_title="BIST Hassas Al/Sat/Tut & Stop-Loss Tarama Robotu", layout="wide")
st.title("📈 BIST Hassas İndikatör & Al-Sat-Tut-StopLoss Robotu")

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

def liste_getir():
    temel_sozluk, hisseler = {}, set()
    try:
        for _, s in bp.screen_stocks().iterrows():
            kod = str(s.get('symbol', '')).strip().upper()
            if kod:
                hisseler.add(f"{kod}.IS")
                temel_sozluk.update({kod: {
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
            'min_rsi': 35,
            'max_rsi': 75,
            'min_hacim': 0.50,
            'min_tl_hacim': 5_000_000,
            'fk_aktif': False,
            'max_fk': 18.0,
            'sma200_sarti': True,
            'gunluk_mod': True
        }

    temiz = sembol.replace(".IS", "")

    if tekil_mod or df is None or df.empty or len(df) < 205:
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
    resmi_onceki = None

    if tekil_mod:
        try:
            df_1m = yf.download(sembol, period="1d", interval="1m", progress=False)
            if df_1m is not None and not df_1m.empty:
                if isinstance(df_1m.columns, pd.MultiIndex):
                    df_1m.columns = df_1m.columns.get_level_values(0)
                son_1m = float(df_1m["Close"].dropna().iat[-1])
                if son_1m > 0:
                    canli_fiyat = son_1m
        except Exception:
            pass

    try:
        fi = bp.Ticker(temiz).fast_info
        son_d = fi.get('last_price', fi.get('lastPrice'))
        onc_d = fi.get('previous_close', fi.get('previousClose'))
        if canli_fiyat is None and son_d is not None and float(son_d) > 0:
            canli_fiyat = float(son_d)
        if onc_d is not None and float(onc_d) > 0:
            resmi_onceki = float(onc_d)
    except Exception:
        pass

    if manuel_fiyat is not None and float(manuel_fiyat) > 0:
        canli_fiyat = float(manuel_fiyat)

    tablo_son_fiyat = float(df.get("Close").iat[-1])
    if canli_fiyat is not None and abs(canli_fiyat - tablo_son_fiyat) > 0.001:
        if resmi_onceki is not None and abs(tablo_son_fiyat - resmi_onceki) < 0.05:
            yeni_tarih = df.index.max() + pd.Timedelta(days=1)
            yeni_satir = df.iloc[slice(-1, None)].copy()
            yeni_satir.index = pd.DatetimeIndex((yeni_tarih,))
            yeni_satir.loc[yeni_tarih, "Open"] = canli_fiyat
            yeni_satir.loc[yeni_tarih, "High"] = canli_fiyat
            yeni_satir.loc[yeni_tarih, "Low"] = canli_fiyat
            yeni_satir.loc[yeni_tarih, "Close"] = canli_fiyat
            df = pd.concat((df, yeni_satir))
        else:
            son_indeks = df.index.max()
            df.loc[son_indeks, "Close"] = canli_fiyat
            if canli_fiyat > float(df.loc[son_indeks, "High"]):
                df.loc[son_indeks, "High"] = canli_fiyat
            if canli_fiyat < float(df.loc[son_indeks, "Low"]):
                df.loc[son_indeks, "Low"] = canli_fiyat

    kapanis = float(df.get("Close").iat[-1])
    acilis = float(df.get("Open").iat[-1])
    dun = resmi_onceki if (resmi_onceki is not None and resmi_onceki > 0) else float(df.get("Close").iat[-2])
    bugun_h = float(df.get("Volume").iat[-1])
    ort_h20 = float(df.get("Volume").iloc[:-1].tail(20).mean())

    getiri = ((kapanis - dun) / dun) * 100
    hacim_x = bugun_h / ort_h20 if ort_h20 > 0 else 1.0

    df = df.assign(
        RSI=hesapla_rsi(df.get("Close")),
        EMA9=df.get("Close").ewm(span=9, adjust=False).mean(),
        EMA21=df.get("Close").ewm(span=21, adjust=False).mean(),
        SMA50=df.get("Close").rolling(window=50).mean(),
        SMA200=df.get("Close").rolling(window=200).mean(),
        ATR=hesapla_atr(df.get("High"), df.get("Low"), df.get("Close")),
        ADX=hesapla_adx(df.get("High"), df.get("Low"), df.get("Close")),
        MFI=hesapla_mfi(df.get("High"), df.get("Low"), df.get("Close"), df.get("Volume"))
    )

    rsi = float(df.get("RSI").iat[-1])
    ema9 = float(df.get("EMA9").iat[-1])
    ema21 = float(df.get("EMA21").iat[-1])
    sma50 = float(df.get("SMA50").iat[-1])
    sma200 = float(df.get("SMA200").iat[-1])
    atr = float(df.get("ATR").iat[-1])
    adx = float(df.get("ADX").iat[-1])
    mfi = float(df.get("MFI").iat[-1])

    tv = temel_veriler.get(temiz, {})
    fk, pddd, tem = tv.get('fk'), tv.get('pddd'), tv.get('temettu')

    if filtre_uygula:
        if (kapanis * ort_h20) < ayarlar.get('min_tl_hacim', 5_000_000):
            return None, None
        if hacim_x < ayarlar.get('min_hacim', 0.50):
            return None, None
        if pd.isna(rsi) or rsi < ayarlar.get('min_rsi', 35) or rsi > ayarlar.get('max_rsi', 75):
            return None, None
        if ayarlar.get('sma200_sarti', True) and kapanis < sma200:
            return None, None
        if ayarlar.get('fk_aktif', False):
            max_fk = ayarlar.get('max_fk', 18.0)
            if fk is None or pd.isna(fk) or float(fk) <= 0 or float(fk) > max_fk:
                return None, None

    macd, sig, hist = hesapla_macd(df.get("Close"))
    bbl, bbu_seri = hesapla_bollinger(df.get("Close"))
    df = df.assign(BBL=bbl, BBU=bbu_seri)
    bbu = float(df.get("BBU").iat[-1])
    sk, sd = hesapla_stokastik(df.get("High"), df.get("Low"), df.get("Close"))

    macd_son, sig_son = float(macd.iat[-1]), float(sig.iat[-1])
    sk_son, sd_son = float(sk.iat[-1]), float(sd.iat[-1])

    gunluk_mod = ayarlar.get('gunluk_mod', True)

    if gunluk_mod:
        al_alt = round(min(ema9, ema21) * 0.996, 2)
        al_ust = round(max(ema9, kapanis) * 1.003, 2)
        stop_loss = round(max(kapanis - (atr * 1.1), ema21 * 0.988), 2)
        hedef_1 = round(kapanis + (atr * 1.6), 2)
        hedef_2 = round(max(bbu, kapanis + (atr * 2.5)), 2)
    else:
        al_alt = round(max(ema21 * 0.99, sma50), 2)
        al_ust = round(kapanis + (atr * 0.4), 2)
        stop_loss = round(kapanis - (atr * 1.5), 2)
        hedef_1 = round(kapanis + (atr * 2.2), 2)
        hedef_2 = round(max(bbu, kapanis + (atr * 3.2)), 2)

    if stop_loss >= kapanis:
        stop_loss = round(kapanis - (atr * 1.0), 2)

    al_sinyalleri = sum([
        kapanis > ema9 > ema21,
        macd_son > sig_son,
        sk_son > sd_son and sk_son < 80,
        42 <= rsi <= 68,
        hacim_x >= 0.85
    ])

    if kapanis < stop_loss or (kapanis < ema21 and macd_son < sig_son):
        karar = "🛑 STOP / SAT"
    elif rsi >= 72 or mfi >= 80 or (kapanis >= bbu * 0.995 and sk_son > 82):
        karar = "🔴 KAR AL / SAT"
    elif al_sinyalleri >= 4 and kapanis <= ema9 * 1.03:
        karar = "🟢 GÜÇLÜ AL"
    elif kapanis > ema21 and rsi < 70:
        karar = "🟡 TUT / İZLE"
    else:
        karar = "⚪ BEKLE / NÖTR"

    skor = 0
    skor += 15 if hacim_x >= 1.8 else (10 if hacim_x >= 1.2 else 5)
    if float(df.get("Volume").iat[-1]) > float(df.get("Volume").iat[-2]):
        skor += 5
    skor += 20 if (kapanis > ema9 > ema21 > sma50 > sma200) else (12 if kapanis > ema21 > sma50 else 0)
    skor += 15 if (macd_son > sig_son and float(hist.iat[-1]) > float(hist.iat[-2])) else (8 if macd_son > sig_son else 0)
    if 45 <= rsi <= 66:
        skor += 15
    if sk_son > sd_son and sk_son < 78:
        skor += 10
    if adx >= 25:
        skor += 10
    elif adx >= 20:
        skor += 5
    if 45 <= mfi <= 75:
        skor += 10

    fk_y, pd_y, tem_y = "-", "-", "-"
    if fk is not None and pd.notna(fk):
        fk_y = round(float(fk), 2)
    if pddd is not None and pd.notna(pddd):
        pd_y = round(float(pddd), 2)
    if tem is not None and pd.notna(tem):
        tem_y = round(float(tem), 2)

    sonuc_dict = {
        "Hisse": temiz,
        "Sinyal": karar,
        "Skor": min(skor, 100),
        "Fiyat": round(kapanis, 2),
        "Getiri(%)": round(getiri, 2),
        "Al Bölgesi": f"{al_alt} - {al_ust}",
        "Stop-Loss": stop_loss,
        "Hedef 1 (Günlük)": hedef_1,
        "Hedef 2 (Ana)": hedef_2,
        "Hacim(x)": round(hacim_x, 2),
        "RSI": round(rsi, 1),
        "MFI": round(mfi, 1),
        "ADX": round(adx, 1),
        "F/K": fk_y,
        "PD/DD": pd_y
    }
    return sonuc_dict, df
def grafik_ciz(sembol, df, satir_bilgi, sira_no):
    son_60 = df.tail(60).copy()
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(11, 8), gridspec_kw={'height_ratios': (3, 1, 1)}, sharex=True)
    fig.patch.set_facecolor('#121212')

    ax1.set_facecolor('#1e1e1e')
    ax1.plot(son_60.index, son_60.get('Close'), label='Kapanış', color='white', linewidth=1.6)
    ax1.plot(son_60.index, son_60.get('EMA9'), label='EMA 9 (Hızlı)', color='#00e5ff', linewidth=1.1)
    ax1.plot(son_60.index, son_60.get('EMA21'), label='EMA 21 (Destek)', color='#00cc66', linewidth=1.1)
    ax1.plot(son_60.index, son_60.get('SMA50'), label='SMA 50', color='#ffab00', linewidth=1)
    ax1.fill_between(son_60.index, son_60.get('BBL'), son_60.get('BBU'), color='#888888', alpha=0.15, label='Bollinger')

    ax1.axhline(satir_bilgi.get('Hedef 1 (Günlük)'), color='#69f0ae', linestyle='--', linewidth=1, label=f"Hedef 1: {satir_bilgi.get('Hedef 1 (Günlük)')}")
    ax1.axhline(satir_bilgi.get('Hedef 2 (Ana)'), color='#ff4444', linestyle='--', linewidth=1, label=f"Hedef 2: {satir_bilgi.get('Hedef 2 (Ana)')}")
    ax1.axhline(satir_bilgi.get('Stop-Loss'), color='#ff9800', linestyle=':', linewidth=1.2, label=f"Stop: {satir_bilgi.get('Stop-Loss')}")

    ax1.set_title(f"#{sira_no} - {satir_bilgi.get('Hisse')} | {satir_bilgi.get('Sinyal')} | Skor: {satir_bilgi.get('Skor')}", color='white', fontsize=12)
    ax1.legend(loc='upper left', facecolor='#1e1e1e', labelcolor='white', fontsize=8)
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

sekme1, sekme2, sekme3 = st.tabs(("🔍 Genel Piyasa Taraması", "🎯 Tekil Hisse Analizi", "⚖️ Hisse Kıyaslama"))

with sekme1:
    with st.expander("⚙️ Tarama Kriterleri & Hassasiyet Modu", expanded=True):
        f1, f2, f3 = st.columns(3)
        with f1:
            gunluk_mod = st.checkbox("⚡ Günlük Al-Sat Modu (Sıkı Stop & Hızlı Hedef)", value=True)
            sma200_sarti = st.checkbox("Sadece SMA 200 Üzerindeki Hisseler", value=True)
            sadece_al_bolgesi = st.checkbox("Sadece 'GÜÇLÜ AL' Sinyali Verenleri Göster", value=False)
        with f2:
            rsi_aralik = st.slider("RSI Aralığı", min_value=10, max_value=95, value=(35, 75))
            fk_aktif = st.checkbox("F/K Oranı Filtresini Devreye Al", value=False)
            max_fk = st.number_input("Maksimum F/K Değeri", min_value=1.0, max_value=100.0, value=18.0, step=1.0, disabled=not fk_aktif)
        with f3:
            min_hacim = st.number_input("Minimum Hacim Artışı (x kat)", min_value=0.1, max_value=10.0, value=0.50, step=0.1)
            min_tl_milyon = st.number_input("Min. Günlük İşlem Hacmi (Milyon TL)", min_value=0.0, max_value=500.0, value=5.0, step=5.0)

    grafik_sayisi = st.slider("Çizilecek Grafik Sayısı", min_value=1, max_value=20, value=5)

    ayarlar_sozluk = {
        'min_rsi': rsi_aralik[0],
        'max_rsi': rsi_aralik[1],
        'min_hacim': min_hacim,
        'min_tl_hacim': min_tl_milyon * 1_000_000,
        'fk_aktif': fk_aktif,
        'max_fk': max_fk,
        'sma200_sarti': sma200_sarti,
        'gunluk_mod': gunluk_mod
    }

    if st.button("🚀 Taramayı Başlat", use_container_width=True):
        with st.spinner("BIST verileri çift kaynaktan çekiliyor ve taranıyor..."):
            hisseler, temel_veriler = liste_getir()
            toplu_veri = {}
            for i in range(0, len(hisseler), 50):
                grup = hisseler[slice(i, i + 50)]
                try:
                    veri = yf.download(grup, period="1y", group_by="ticker", auto_adjust=False, progress=False, threads=True)
                    for s in grup:
                        try:
                            if len(grup) == 1:
                                toplu_veri.update({s: veri})
                            else:
                                toplu_veri.update({s: veri.get(s)})
                        except Exception:
                            pass
                except Exception:
                    pass
                time.sleep(0.2)

            sonuclar, grafikler = list(), {}
            veri_gelen_sayisi = 0
            ilerleme = st.progress(0)

            for idx_h, sembol in enumerate(hisseler):
                try:
                    ham_df = toplu_veri.get(sembol)
                    satir_bilgi, islenmis_df = hisse_analiz_et(sembol, ham_df, temel_veriler, filtre_uygula=True, ayarlar=ayarlar_sozluk, tekil_mod=False)
                    if islenmis_df is not None:
                        veri_gelen_sayisi += 1
                    if satir_bilgi is not None:
                        if sadece_al_bolgesi and "GÜÇLÜ AL" not in satir_bilgi.get("Sinyal", ""):
                            continue
                        sonuclar.append(satir_bilgi)
                        grafikler.update({sembol: islenmis_df})
                except Exception:
                    pass
                if idx_h % 10 == 0 or idx_h == len(hisseler) - 1:
                    ilerleme.progress((idx_h + 1) / len(hisseler))

            ilerleme.empty()

            if sonuclar:
                df_sonuc = pd.DataFrame(sonuclar).sort_values(by="Skor", ascending=False).reset_index(drop=True)
                st.success(f"Tarama tamamlandı! Toplam {len(hisseler)} hisse incelendi, kriterlere uygun {len(df_sonuc)} hisse bulundu.")
                st.dataframe(df_sonuc, use_container_width=True)

                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                    df_sonuc.to_excel(writer, index=False, sheet_name='BIST_Hassas_Tarama')
                st.download_button(
                    "📥 Excel Olarak İndir",
                    data=buffer.getvalue(),
                    file_name="bist_hassas_tarama.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

                st.subheader(f"📊 En Yüksek Skorlu İlk {min(grafik_sayisi, len(df_sonuc))} Hisse Grafiği")
                for idx, satir in df_sonuc.head(grafik_sayisi).iterrows():
                    sembol_tam = f"{satir.get('Hisse')}.IS"
                    fig = grafik_ciz(sembol_tam, grafikler.get(sembol_tam), satir, idx + 1)
                    st.pyplot(fig)
            else:
                st.warning(f"Toplam {len(hisseler)} hisseden {veri_gelen_sayisi} tanesinin verisi analiz edildi ancak seçtiğiniz filtrelere uyan hisse çıkmadı. 'SMA 200' veya 'Hacim Artışı' filtresini düşürerek tekrar deneyebilirsiniz.")
with sekme2:
    st.subheader("🎯 Tekil Hisse Hassas Al / Sat / Tut ve Stop-Loss Sorgulama")
    col_t1, col_t2, col_t3, col_t4 = st.columns((2, 1.5, 1, 1))
    with col_t1:
        tek_kod = st.text_input("Hisse Kodunu Yazın (Örn: THYAO)", value="THYAO").strip().upper()
    with col_t2:
        banka_fiyat = st.number_input("Banka Anlık Fiyatı (Opsiyonel)", min_value=0.0, value=0.0, step=0.05)
    with col_t3:
        st.write("")
        st.write("")
        tek_gunluk = st.checkbox("⚡ Günlük Mod", value=True, key="tek_gunluk")
    with col_t4:
        st.write("")
        st.write("")
        tek_buton = st.button("🔎 Hisseyi Analiz Et", use_container_width=True)

    if tek_buton and tek_kod:
        temiz_tek = tek_kod.replace(".IS", "")
        sembol_tek = f"{temiz_tek}.IS"
        with st.spinner(f"{temiz_tek} verileri çekiliyor ve analiz ediliyor..."):
            _, temel_veriler = liste_getir()
            tek_veri = yf.download(sembol_tek, period="1y", auto_adjust=False, progress=False)
            tek_ayar = {'gunluk_mod': tek_gunluk}
            bilgi, islenmis_df = hisse_analiz_et(
                sembol_tek, tek_veri, temel_veriler,
                filtre_uygula=False, ayarlar=tek_ayar,
                tekil_mod=True, manuel_fiyat=banka_fiyat
            )

            if bilgi is not None:
                st.success(f"{temiz_tek} analizi tamamlandı!")
                col_ozet1, col_ozet2, col_ozet3, col_ozet4 = st.columns(4)
                with col_ozet1:
                    st.metric("Son Fiyat", f"{bilgi.get('Fiyat')} ₺", f"{bilgi.get('Getiri(%)')}%")
                with col_ozet2:
                    st.metric("Karar / Sinyal", bilgi.get('Sinyal'))
                with col_ozet3:
                    st.metric("Skor", f"{bilgi.get('Skor')} / 100")
                with col_ozet4:
                    st.metric("Stop-Loss", f"{bilgi.get('Stop-Loss')} ₺")

                c1, c2, c3 = st.columns(3)
                with c1:
                    st.info(f"🟢 **Al Bölgesi:** {bilgi.get('Al Bölgesi')} ₺")
                with c2:
                    st.warning(f"🎯 **Hedef 1 (Günlük):** {bilgi.get('Hedef 1 (Günlük)')} ₺")
                with c3:
                    st.error(f"🚀 **Hedef 2 (Ana):** {bilgi.get('Hedef 2 (Ana)')} ₺")

                df_tek_tablo = pd.DataFrame([bilgi])
                st.dataframe(df_tek_tablo, use_container_width=True)

                fig = grafik_ciz(sembol_tek, islenmis_df, bilgi, 1)
                st.pyplot(fig)
            else:
                st.error(f"'{temiz_tek}' kodu için yeterli veri bulunamadı.")
with sekme3:
    st.subheader("⚖️ Hisseleri Rakamlarla ve Grafiklerle Yan Yana Kıyaslayın")
    col_k1, col_k2, col_k3 = st.columns((2, 1, 1))
    with col_k1:
        kiyas_kodlar = st.text_input(
            "Kıyaslanacak Hisseleri Virgülle Yazın (Örn: THYAO, ASELS, GARAN)",
            value="THYAO, ASELS, GARAN"
        ).upper()
    with col_k2:
        st.write("")
        st.write("")
        kiyas_gunluk = st.checkbox("⚡ Günlük Mod", value=True, key="kiyas_gunluk")
    with col_k3:
        st.write("")
        st.write("")
        kiyas_buton = st.button("⚖️ Hisseleri Kıyasla", use_container_width=True)

    if kiyas_buton and kiyas_kodlar.strip():
        kod_listesi = list(dict.fromkeys((k.strip().replace(".IS", "") for k in kiyas_kodlar.split(",") if k.strip())))
        with st.spinner("Seçilen hisselerin canlı fiyatları, hedefleri ve grafikleri hesaplanıyor..."):
            _, temel_veriler = liste_getir()
            kiyas_sonuclar, kiyas_grafikler = list(), {}
            kiyas_ayar = {'gunluk_mod': kiyas_gunluk}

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
                        st.write(f"**Hedef 1 (Günlük):** {bilgi.get('Hedef 1 (Günlük)')} ₺")
                        st.write(f"**Hedef 2 (Ana):** {bilgi.get('Hedef 2 (Ana)')} ₺")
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
