app_kodu = '''import streamlit as st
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

st.set_page_config(page_title="BIST Köklü Tarama & Al/Sat", layout="wide")
st.title("📈 BIST Köklü Hisse & Al/Sat Bölgesi Tarama Robotu")

def hesapla_rsi(seri, periyot=14):
    fark = seri.diff()
    kazanc = fark.clip(lower=0)
    kayip = -1 * fark.clip(upper=0)
    rs = kazanc.ewm(com=periyot-1, min_periods=periyot).mean() / kayip.ewm(com=periyot-1, min_periods=periyot).mean()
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
    k = 100 * ((kapanis - en_dusuk) / (en_yuksek - en_dusuk))
    return k, k.rolling(window=d_periyot).mean()

def hesapla_atr(yuksek, dusuk, kapanis, periyot=14):
    tr1 = yuksek - dusuk
    tr2 = (yuksek - kapanis.shift()).abs()
    tr3 = (dusuk - kapanis.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=periyot).mean()

def hesapla_adx(yuksek, dusuk, kapanis, periyot=14):
    plus_dm = yuksek.diff()
    minus_dm = -dusuk.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)
    atr = hesapla_atr(yuksek, dusuk, kapanis, periyot)
    plus_di = 100 * (plus_dm.ewm(alpha=1/periyot).mean() / atr)
    minus_di = 100 * (minus_dm.ewm(alpha=1/periyot).mean() / atr)
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di)) * 100
    return dx.ewm(alpha=1/periyot).mean()

def hesapla_mfi(yuksek, dusuk, kapanis, hacim, periyot=14):
    tipik_fiyat = (yuksek + dusuk + kapanis) / 3
    para_akisi = tipik_fiyat * hacim
    pozitif_akis = para_akisi.where(tipik_fiyat > tipik_fiyat.shift(1), 0.0)
    negatif_akis = para_akisi.where(tipik_fiyat < tipik_fiyat.shift(1), 0.0)
    pozitif_toplam = pozitif_akis.rolling(window=periyot).sum()
    negatif_toplam = negatif_akis.rolling(window=periyot).sum()
    mfi_orani = pozitif_toplam / negatif_toplam
    return 100 - (100 / (1 + mfi_orani))

def liste_getir():
    temel_sozluk, hisseler = {}, set()
    try:
        for _, s in bp.screen_stocks().iterrows():
            kod = str(s.get('symbol', '')).strip()
            if kod:
                hisseler.add(f"{kod}.IS")
                temel_sozluk[kod] = {
                    'fk': s.get('pe', s.get('criteria_33')),
                    'pddd': s.get('pb', s.get('criteria_34')),
                    'piyasa_degeri': s.get('market_cap', s.get('criteria_1')),
                    'temettu': s.get('dividend_yield', s.get('criteria_37'))
                }
    except: pass
    try:
        soup = BeautifulSoup(requests.get("https://isyatirim.com.tr", timeout=15).text, "html.parser")
        for a in soup.find_all("a", href=True):
            if "hisse=" in a["href"]:
                kod = a["href"].split("hisse=").pop().split("&").pop(0).strip()
                if len(kod) in (4, 5) and kod.isalpha(): hisseler.add(f"{kod}.IS")
    except: pass
    return sorted(list(hisseler)), temel_sozluk

def grafik_ciz(sembol, df, satir_bilgi, sira_no):
    son_60 = df.tail(60).copy()
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(8, 6.5), gridspec_kw={'height_ratios': (3, 1, 1)}, sharex=True)
    fig.patch.set_facecolor('#121212')
    
    ax1.set_facecolor('#1e1e1e')
    ax1.plot(son_60.index, son_60['Close'], label='Kapanış', color='#00ffcc', linewidth=2)
    ax1.plot(son_60.index, son_60['EMA20'], label='EMA 20', color='#ffaa00', linestyle='--')
    ax1.plot(son_60.index, son_60['SMA50'], label='SMA 50', color='#ff4444', linestyle='--')
    ax1.plot(son_60.index, son_60['SMA200'], label='SMA 200', color='#44aaff', linestyle='-.')
    ax1.fill_between(son_60.index, son_60['BBL'], son_60['BBU'], color='#888888', alpha=0.15)
    
    ax1.axhline(satir_bilgi['Sat Bölgesi'], color='#00ff00', linestyle=':', linewidth=1.5, label=f"Sat Hedefi: {satir_bilgi['Sat Bölgesi']}")
    ax1.axhline(satir_bilgi['Stop-Loss'], color='#ff3333', linestyle=':', linewidth=1.5, label=f"Stop-Loss: {satir_bilgi['Stop-Loss']}")
    
    ax1.set_title(f"#{sira_no} - {satir_bilgi['Hisse']} | Skor: {satir_bilgi['Skor']}/100 | {satir_bilgi['Bölge Durumu']}", color='white', fontweight='bold', fontsize=10)
    ax1.legend(loc='upper left', facecolor='#1e1e1e', labelcolor='white', fontsize=7)
    ax1.tick_params(colors='white')
    
    ax2.set_facecolor('#1e1e1e')
    renkler = ['#00cc66' if c >= o else '#ff4444' for c, o in zip(son_60['Close'], son_60['Open'])]
    ax2.bar(son_60.index, son_60['Volume'], color=renkler, alpha=0.8)
    ax2.tick_params(colors='white')
    
    ax3.set_facecolor('#1e1e1e')
    ax3.plot(son_60.index, son_60['RSI'], label='RSI (14)', color='#bb86fc')
    ax3.plot(son_60.index, son_60['MFI'], label='MFI (Para Akışı)', color='#03dac6', linestyle='--')
    ax3.axhline(30, color='#00cc66', linestyle='--')
    ax3.axhline(70, color='#ff4444', linestyle='--')
    ax3.set_ylim(10, 95)
    ax3.legend(loc='upper left', facecolor='#1e1e1e', labelcolor='white', fontsize=7)
    ax3.tick_params(colors='white')
    
    plt.tight_layout()
 col1, col2 = st.columns(2)
with col1:
    grafik_sayisi = st.slider("Çizilecek Grafik Sayısı", 3, 15, 5)
with col2:
    sadece_al_bolgesi = st.checkbox("Sadece 'İdeal Alım Bölgesi' Hisselerini Göster", value=False)

if st.button("🚀 Taramayı Başlat", use_container_width=True):
    with st.spinner("BIST verileri taranıyor ve al/sat bölgeleri hesaplanıyor, lütfen bekleyin..."):
        hisseler, temel_veriler = liste_getir()
        toplu_veri = {}
        for i in range(0, len(hisseler), 50):
            grup = hisseler[i:i+50]
            veri = yf.download(grup, period="2y", group_by="ticker", progress=False, threads=True)
            for s in grup:
                try: toplu_veri[s] = veri if len(grup) == 1 else veri[s]
                except: pass
            time.sleep(0.3)

        sonuclar, grafikler = [], {}
        for sembol in hisseler:
            try:
                df = toplu_veri.get(sembol)
                if df is None or df.empty: continue
                if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
                df = df.dropna(subset=['Close', 'Volume', 'High', 'Low'])
                if len(df) < 240: continue
                
                kapanis, acilis, dun = float(df["Close"].iloc[-1]), float(df["Open"].iloc[-1]), float(df["Close"].iloc[-2])
                bugun_h, ort_h20 = float(df["Volume"].iloc[-1]), float(df["Volume"].iloc[-21:-1].mean())
                if (kapanis * ort_h20) < 15_000_000: continue
                
                getiri = ((kapanis - dun) / dun) * 100
                if getiri < -0.5 and kapanis < acilis: continue
                
                hacim_x = bugun_h / ort_h20 if ort_h20 > 0 else 0
                if hacim_x < 0.70: continue
                
                df["RSI"] = hesapla_rsi(df["Close"], 14)
                rsi = float(df["RSI"].iloc[-1])
                if pd.isna(rsi) or rsi < 35 or rsi > 82: continue
                
                df["EMA20"] = df["Close"].ewm(span=20, adjust=False).mean()
                df["SMA50"] = df["Close"].rolling(window=50).mean()
                df["SMA200"] = df["Close"].rolling(window=200).mean()
                ema20, sma50, sma200 = float(df["EMA20"].iloc[-1]), float(df["SMA50"].iloc[-1]), float(df["SMA200"].iloc[-1])
                if kapanis < sma200: continue
                
                df["ATR"] = hesapla_atr(df["High"], df["Low"], df["Close"], 14)
                df["ADX"] = hesapla_adx(df["High"], df["Low"], df["Close"], 14)
                df["MFI"] = hesapla_mfi(df["High"], df["Low"], df["Close"], df["Volume"], 14)
                
                atr = float(df["ATR"].iloc[-1])
                adx = float(df["ADX"].iloc[-1])
                mfi = float(df["MFI"].iloc[-1])
                
                macd, sig, hist = hesapla_macd(df["Close"])
                df["BBL"], df["BBU"] = hesapla_bollinger(df["Close"], 20, 2)
                bbu = float(df["BBU"].iloc[-1])
                sk, sd = hesapla_stokastik(df["High"], df["Low"], df["Close"])
                
                al_alt = round(max(ema20, kapanis - (0.5 * atr)), 2)
                al_ust = round(kapanis + (0.25 * atr), 2)
                stop_loss = round(kapanis - (1.8 * atr), 2)
                sat_bolgesi = round(max(bbu, kapanis + (3.0 * atr)), 2)
                
                if rsi >= 70 or mfi >= 80 or kapanis >= bbu:
                    bolge_durumu = "⚠️ Sat / Kâr Al Bölgesi"
                elif (kapanis <= ema20 * 1.03) and (45 <= rsi <= 65) and (adx >= 20):
                    bolge_durumu = "🟢 İdeal Alım Bölgesi"
                else:
                    bolge_durumu = "🔵 Trend Takip"

                if sadece_al_bolgesi and "İdeal Alım" not in bolge_durumu:
                    continue

                temiz = sembol.replace(".IS", "")
                tv = temel_veriler.get(temiz, {})
                fk, pddd, tem = tv.get('fk'), tv.get('pddd'), tv.get('temettu')
                
                skor = 0
                skor += 15 if hacim_x >= 2.0 else (10 if hacim_x >= 1.3 else 5)
                if float(df["Volume"].iloc[-3:].mean()) > ort_h20: skor += 5
                skor += 18 if (kapanis > ema20 > sma50 > sma200) else (10 if kapanis > ema20 else 0)
                skor += 12 if (float(macd.iloc[-1]) > float(sig.iloc[-1]) and float(hist.iloc[-1]) > float(hist.iloc[-2])) else (6 if float(hist.iloc[-1]) > float(hist.iloc[-2]) else 0)
                if 45 <= rsi <= 68: skor += 8
                if float(sk.iloc[-1]) > float(sd.iloc[-1]) and float(sk.iloc[-1]) < 80: skor += 5
                if adx >= 25: skor += 10
                elif adx >= 20: skor += 5
                if 45 <= mfi <= 75: skor += 10
                
                fk_y, pd_y = "-", "-"
                if fk is not None and pd.notna(fk) and 0 < float(fk) <= 18:
                    fk_y = round(float(fk), 2)
                    skor += 8 if float(fk) <= 9 else 4
                if pddd is not None and pd.notna(pddd) and 0 < float(pddd) <= 3.0:
                    pd_y = round(float(pddd), 2)
                    skor += 5 if float(pddd) <= 1.3 else 2
                if tem is not None and pd.notna(tem) and float(tem) > 0.5: skor += 4
                
                sonuclar.append({
                    "Hisse": temiz, "Bölge Durumu": bolge_durumu, "Skor": min(skor, 100),
                    "Fiyat": round(kapanis, 2), "Alım Bölgesi": f"{al_alt} - {al_ust}",
                    "Stop-Loss": stop_loss, "Sat Bölgesi": sat_bolgesi,
                    "Getiri(%)": round(getiri, 2), "Hacim(x)": round(hacim_x, 2),
                    "RSI": round(rsi, 1), "MFI": round(mfi, 1), "ADX": round(adx, 1),
                    "F/K": fk_y, "PD/DD": pd_y
                })
                grafikler[sembol] = df
            except: pass

        if sonuclar:
            df_sonuc = pd.DataFrame(sonuclar).sort_values(by="Skor", ascending=False).reset_index(drop=True)
            st.success(f"Tarama tamamlandı! Kriterlere uyan {len(df_sonuc)} hisse bulundu.")
            st.dataframe(df_sonuc, use_container_width=True)
            
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                df_sonuc.to_excel(writer, index=False, sheet_name='Tarama')
            st.download_button("📥 Excel Olarak İndir", data=buffer.getvalue(), file_name="BIST_Al_Sat_Tarama.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            
            st.subheader(f"📊 En Yüksek Skorlu İlk {min(grafik_sayisi, len(df_sonuc))} Hissenin Al/Sat Grafikleri")
            for idx, satir in df_sonuc.head(grafik_sayisi).iterrows():
                sembol_tam = f"{satir['Hisse']}.IS"
                fig = grafik_ciz(sembol_tam, grafikler[sembol_tam], satir, idx + 1)
                st.pyplot(fig)
        else:
            st.warning("Kriterlere uygun hisse bulunamadı.")
'''
   return fig
