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

st.set_page_config(page_title="BIST Köklü Hisse & Al/Sat Bölgesi Tarama Robotu", layout="wide")
st.title("📈 BIST Köklü Hisse & Al/Sat Bölgesi Tarama Robotu")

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

def grafik_ciz(sembol, df, satir_bilgi, sira_no):
    son_60 = df.tail(60).copy()
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(11, 8), gridspec_kw={'height_ratios': (3, 1, 1)}, sharex=True)
    fig.patch.set_facecolor('#121212')

    ax1.set_facecolor('#1e1e1e')
    ax1.plot(son_60.index, son_60.get('Close'), label='Kapanış', color='white', linewidth=1.5)
    ax1.plot(son_60.index, son_60.get('EMA20'), label='EMA 20', color='#00e5ff', linewidth=1)
    ax1.plot(son_60.index, son_60.get('SMA50'), label='SMA 50', color='#ffab00', linewidth=1)
    ax1.plot(son_60.index, son_60.get('SMA200'), label='SMA 200', color='#ff5252', linewidth=1.2)
    ax1.fill_between(son_60.index, son_60.get('BBL'), son_60.get('BBU'), color='#888888', alpha=0.15, label='Bollinger')

    ax1.axhline(satir_bilgi.get('Sat Bölgesi'), color='#ff4444', linestyle='--', linewidth=1, label=f"Sat: {satir_bilgi.get('Sat Bölgesi')}")
    ax1.axhline(satir_bilgi.get('Stop-Loss'), color='#ff9800', linestyle=':', linewidth=1, label=f"Stop: {satir_bilgi.get('Stop-Loss')}")

    ax1.set_title(f"#{sira_no} - {satir_bilgi.get('Hisse')} | Skor: {satir_bilgi.get('Skor')} | {satir_bilgi.get('Bölge')}", color='white', fontsize=12)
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
col1, col2 = st.columns(2)
with col1:
    grafik_sayisi = st.slider("Çizilecek Grafik Sayısı", min_value=1, max_value=20, value=5)
with col2:
    sadece_al_bolgesi = st.checkbox("Sadece İdeal Al Bölgesindeki Hisseleri Göster", value=False)

if st.button("🚀 Taramayı Başlat", use_container_width=True):
    with st.spinner("BIST verileri taranıyor ve teknik analiz yapılıyor..."):
        hisseler, temel_veriler = liste_getir()
        toplu_veri = {}
        for i in range(0, len(hisseler), 50):
            grup = hisseler[slice(i, i + 50)]
            try:
                veri = yf.download(grup, period="1y", group_by="ticker", progress=False, threads=True)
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
            time.sleep(0.3)

        sonuclar, grafikler = list(), {}
        for sembol in hisseler:
            try:
                df = toplu_veri.get(sembol)
                if df is None or df.empty:
                    continue
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                df = df.dropna(subset=('Close', 'High', 'Low', 'Open', 'Volume'))
                if len(df) < 240:
                    continue

                kapanis = float(df.get("Close").iat[-1])
                acilis = float(df.get("Open").iat[-1])
                dun = float(df.get("Close").iat[-2])
                bugun_h = float(df.get("Volume").iat[-1])
                ort_h20 = float(df.get("Volume").tail(20).mean())
                if (kapanis * ort_h20) < 5_000_000:
                    continue

                getiri = ((kapanis - dun) / dun) * 100
                if getiri < -0.5 and kapanis < acilis:
                    continue

                hacim_x = bugun_h / ort_h20 if ort_h20 > 0 else 0
                if hacim_x < 0.70:
                    continue

                df = df.assign(RSI=hesapla_rsi(df.get("Close")))
                rsi = float(df.get("RSI").iat[-1])
                if pd.isna(rsi) or rsi < 35:
                    continue

                df = df.assign(
                    EMA20=df.get("Close").ewm(span=20, adjust=False).mean(),
                    SMA50=df.get("Close").rolling(window=50).mean(),
                    SMA200=df.get("Close").rolling(window=200).mean()
                )
                ema20 = float(df.get("EMA20").iat[-1])
                sma50 = float(df.get("SMA50").iat[-1])
                sma200 = float(df.get("SMA200").iat[-1])
                if kapanis < sma200:
                    continue

                df = df.assign(
                    ATR=hesapla_atr(df.get("High"), df.get("Low"), df.get("Close")),
                    ADX=hesapla_adx(df.get("High"), df.get("Low"), df.get("Close")),
                    MFI=hesapla_mfi(df.get("High"), df.get("Low"), df.get("Close"), df.get("Volume"))
                )

                atr = float(df.get("ATR").iat[-1])
                adx = float(df.get("ADX").iat[-1])
                mfi = float(df.get("MFI").iat[-1])

                macd, sig, hist = hesapla_macd(df.get("Close"))
                bbl, bbu_seri = hesapla_bollinger(df.get("Close"))
                df = df.assign(BBL=bbl, BBU=bbu_seri)
                bbu = float(df.get("BBU").iat[-1])
                sk, sd = hesapla_stokastik(df.get("High"), df.get("Low"), df.get("Close"))

                al_alt = round(max(ema20 * 0.99, sma50), 2)
                al_ust = round(kapanis + (atr * 0.5), 2)
                stop_loss = round(kapanis - (atr * 1.5), 2)
                sat_bolgesi = round(max(bbu, kapanis + (atr * 2.5)), 2)

                if rsi >= 70 or mfi >= 80:
                    bolge_durumu = "⚠️ Sat / Aşırı Alım Bölgesi"
                elif (kapanis <= ema20 * 1.03) and (rsi <= 62):
                    bolge_durumu = "🟢 İdeal Al Bölgesi"
                else:
                    bolge_durumu = "🔵 Trend Takip Bölgesi"

                if sadece_al_bolgesi and "İdeal Al" not in bolge_durumu:
                    continue

                temiz = sembol.replace(".IS", "")
                tv = temel_veriler.get(temiz, {})
                fk, pddd, tem = tv.get('fk'), tv.get('pddd'), tv.get('temettu')

                skor = 0
                skor += 15 if hacim_x >= 2.0 else (10 if hacim_x >= 1.3 else 5)
                if float(df.get("Volume").iat[-1]) > float(df.get("Volume").iat[-2]):
                    skor += 5
                skor += 18 if (kapanis > ema20 > sma50 > sma200) else 10
                skor += 12 if (float(macd.iat[-1]) > float(sig.iat[-1])) else 0
                if 45 <= rsi <= 68:
                    skor += 15
                if float(sk.iat[-1]) > float(sd.iat[-1]):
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
                    skor += 8 if 0 < float(fk) <= 12 else 0
                if pddd is not None and pd.notna(pddd):
                    pd_y = round(float(pddd), 2)
                    skor += 5 if 0 < float(pddd) <= 2.5 else 0
                if tem is not None and pd.notna(tem):
                    tem_y = round(float(tem), 2)

                sonuclar.append({
                    "Hisse": temiz,
                    "Bölge": bolge_durumu,
                    "Skor": skor,
                    "Fiyat": round(kapanis, 2),
                    "Al Bölgesi": f"{al_alt} - {al_ust}",
                    "Stop-Loss": stop_loss,
                    "Sat Bölgesi": sat_bolgesi,
                    "Getiri(%)": round(getiri, 2),
                    "Hacim(x)": round(hacim_x, 2),
                    "RSI": round(rsi, 1),
                    "MFI": round(mfi, 1),
                    "ADX": round(adx, 1),
                    "F/K": fk_y,
                    "PD/DD": pd_y,
                    "Temettü(%)": tem_y
                })
                grafikler.update({sembol: df})
            except Exception:
                pass

        if sonuclar:
            df_sonuc = pd.DataFrame(sonuclar).sort_values(by="Skor", ascending=False).reset_index(drop=True)
            st.success(f"Tarama tamamlandı! Kriterlere uygun {len(df_sonuc)} hisse bulundu.")
            st.dataframe(df_sonuc, use_container_width=True)

            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                df_sonuc.to_excel(writer, index=False, sheet_name='BIST_Tarama')
            st.download_button(
                "📥 Excel Olarak İndir",
                data=buffer.getvalue(),
                file_name="bist_tarama_sonuclari.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

            st.subheader(f"📊 En Yüksek Skorlu İlk {min(grafik_sayisi, len(df_sonuc))} Hisse Grafiği")
            for idx, satir in df_sonuc.head(grafik_sayisi).iterrows():
                sembol_tam = f"{satir.get('Hisse')}.IS"
                fig = grafik_ciz(sembol_tam, grafikler.get(sembol_tam), satir, idx + 1)
                st.pyplot(fig)
        else:
            st.warning("Kriterlere uygun hisse bulunamadı.")
