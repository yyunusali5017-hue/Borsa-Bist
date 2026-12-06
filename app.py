import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta

st.set_page_config(page_title="Ünal'ın BIST Robotu Pro v3", layout="wide", page_icon="📈")

st.title("📈 Ünal'ın BIST Robotu Pro v3")
st.markdown("Borsa İstanbul (BIST) hisseleri için teknik analiz ve tarama arayüzü.")

# Örnek BIST hisse listesi
bist_hisseler = [
    "THYAO.IS", "ASELS.IS", "GARAN.IS", "AKBNK.IS", "EREGL.IS",
    "KCHOL.IS", "SAHOL.IS", "SISE.IS", "TUPRS.IS", "BIMAS.IS",
    "FROTO.IS", "TOASO.IS", "YKBNK.IS", "ISCTR.IS", "PETKM.IS"
]

st.sidebar.header("⚙️ Tarama ve Analiz Ayarları")
secilen_hisseler = st.sidebar.multiselect(
    "İncelenecek Hisseleri Seçin",
    options=bist_hisseler,
    default=["THYAO.IS", "ASELS.IS", "GARAN.IS", "EREGL.IS", "TUPRS.IS"]
)

periyot = st.sidebar.selectbox("Veri Periyodu", ["1mo", "3mo", "6mo", "1y"], index=2)
rsi_alt_sinir = st.sidebar.slider("RSI Aşırı Satım Sınırı", 10, 45, 30)
rsi_ust_sinir = st.sidebar.slider("RSI Aşırı Alım Sınırı", 55, 90, 70)

def rsi_hesapla(seri, periyot=14):
    fark = seri.diff()
    kazanc = fark.where(fark > 0, 0.0)
    kayip = -fark.where(fark < 0, 0.0)
    ort_kazanc = kazanc.rolling(window=periyot, min_periods=1).mean()
    ort_kayip = kayip.rolling(window=periyot, min_periods=1).mean()
    rs = ort_kazanc / ort_kayip.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)

@st.cache_data(ttl=300)
def veri_cek(semboller, donem):
    sonuclar = []
    for sembol in semboller:
        try:
            df = yf.download(sembol, period=donem, interval="1d", progress=False)
            if df.empty or len(df) < 15:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            kapanis = df["Close"]
            son_fiyat = float(kapanis.iloc[-1])
            onceki_fiyat = float(kapanis.iloc[-2])
            gunluk_degisim = ((son_fiyat - onceki_fiyat) / onceki_fiyat) * 100
            ema20 = float(kapanis.ewm(span=20, adjust=False).mean().iloc[-1])
            ema50 = float(kapanis.ewm(span=50, adjust=False).mean().iloc[-1])
            son_rsi = float(rsi_hesapla(kapanis).iloc[-1])

            durum = "Nötr"
            if son_rsi <= rsi_alt_sinir:
                durum = "Aşırı Satım (Düşük RSI)"
            elif son_rsi >= rsi_ust_sinir:
                durum = "Aşırı Alım (Yüksek RSI)"
            elif son_fiyat > ema20 and ema20 > ema50:
                durum = "Yükseliş Trendi (EMA20 > EMA50)"

            sonuclar.append({
                "Hisse": sembol.replace(".IS", ""),
                "Son Fiyat (TL)": round(son_fiyat, 2),
                "Günlük Değişim (%)": round(gunluk_degisim, 2),
                "RSI (14)": round(son_rsi, 2),
                "EMA 20": round(ema20, 2),
                "EMA 50": round(ema50, 2),
                "Teknik Görünüm": durum
            })
        except Exception as e:
            st.warning(f"{sembol} verisi alınırken hata oluştu: {e}")
    return pd.DataFrame(sonuclar)

if st.button("🚀 Taramayı Başlat", type="primary"):
    if not secilen_hisseler:
        st.error("Lütfen sol menüden en az bir hisse seçin.")
    else:
        with st.spinner("BIST verileri çekiliyor ve göstergeler hesaplanıyor..."):
            tablo = veri_cek(secilen_hisseler, periyot)
            if not tablo.empty:
                st.subheader("📊 Tarama Sonuçları")
                st.dataframe(tablo, use_container_width=True, hide_index=True)

                csv_veri = tablo.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label="📥 Sonuçları CSV Olarak İndir",
                    data=csv_veri,
                    file_name=f"bist_tarama_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                    mime="text/csv"
                )
            else:
                st.info("Seçilen hisseler için uygun veri bulunamadı.")

st.markdown("---")
st.caption("⚠️ Yasal Uyarı: Bu uygulama yalnızca teknik veri görselleştirme ve eğitim amaçlıdır. Yatırım tavsiyesi niteliği taşımaz.")
