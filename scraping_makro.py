import os
from datetime import date, timedelta

import duckdb
import pandas as pd
import yfinance as yf

# ==============================
# KONFIGURASI
# ==============================

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "data_duckdb", "makro.duckdb")

START = date(2024, 10, 20)
END = date(2026, 9, 20)

TICKERS = {
    "usdidr": "IDR=X",   # Kurs USD/IDR
    "sp500": "^GSPC",    # Indeks S&P 500 (bursa AS)
    "emas": "GC=F",      # Harga Emas dunia (futures)
}


# ==============================
# AMBIL DATA
# ==============================

def ambil_satu(kolom, ticker):
    awal = START - timedelta(days=10)
    akhir = END + timedelta(days=1)

    print(f"Mengambil {kolom.upper()} ({ticker}) dari Yahoo Finance...")
    df = yf.Ticker(ticker).history(start=awal.isoformat(), end=akhir.isoformat())
    if df.empty:
        raise SystemExit(f"Data kosong untuk {ticker} dari Yahoo Finance. Coba lagi nanti.")

    df = df.reset_index()
    df["tanggal"] = pd.to_datetime(df["Date"]).dt.date
    df = df[["tanggal", "Close"]].rename(columns={"Close": kolom})
    df = df.dropna(subset=[kolom]).drop_duplicates("tanggal").sort_values("tanggal")
    df[f"{kolom}_pct"] = (df[kolom].pct_change() * 100).round(4)

    df = df[(df["tanggal"] >= START) & (df["tanggal"] <= END)].copy()
    return df.reset_index(drop=True)


def ambil_semua():
    hasil = None
    for kolom, ticker in TICKERS.items():
        bagian = ambil_satu(kolom, ticker)
        hasil = bagian if hasil is None else pd.merge(hasil, bagian, on="tanggal", how="outer")
    hasil = hasil.sort_values("tanggal").reset_index(drop=True)
    return hasil


# ==============================
# SIMPAN KE DUCKDB
# ==============================

def simpan(df, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = duckdb.connect(path)
    con.execute("""
    CREATE TABLE IF NOT EXISTS makro (
        tanggal DATE PRIMARY KEY,
        usdidr DOUBLE,
        usdidr_pct DOUBLE,
        sp500 DOUBLE,
        sp500_pct DOUBLE,
        emas DOUBLE,
        emas_pct DOUBLE
    );
    """)
    con.execute("""
        INSERT OR REPLACE INTO makro
            (tanggal, usdidr, usdidr_pct, sp500, sp500_pct, emas, emas_pct)
        SELECT tanggal, usdidr, usdidr_pct, sp500, sp500_pct, emas, emas_pct FROM df
    """)
    total = con.execute("SELECT COUNT(*) FROM makro").fetchone()[0]
    print(f"\nTersimpan di '{os.path.basename(path)}', tabel makro sekarang {total} baris.")
    print(con.execute("SELECT * FROM makro ORDER BY tanggal DESC LIMIT 5").fetchdf())
    con.close()


# ==============================
# PROGRAM UTAMA
# ==============================

def main():
    df = ambil_semua()
    print(f"\nTotal gabungan: {len(df)} hari, {df['tanggal'].min()} s/d {df['tanggal'].max()}")
    simpan(df, DB_PATH)


if __name__ == "__main__":
    main()
