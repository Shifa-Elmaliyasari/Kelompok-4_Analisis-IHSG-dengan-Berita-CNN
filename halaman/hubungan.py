import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import db
import ui

ui.judul("Hubungan Berita dan IHSG",
         "Apakah ramainya pemberitaan, sentimen berita, dan indikator makro berkaitan dengan "
         "pergerakan IHSG selama pemerintahan Prabowo? Korelasi menunjukkan keterkaitan, bukan "
         "sebab-akibat.")

f = db.filter_aktif()
db.peringatan_cakupan(f)
awal, akhir = pd.Timestamp(f["awal"]), pd.Timestamp(f["akhir"])

ihsg = db.muat_ihsg().reset_index(drop=True)
makro = db.muat_makro().reset_index(drop=True)
harian = db.berita_harian(f)
if harian.empty:
    st.info("Tidak ada berita yang cocok dengan filter ini.")
    st.stop()
total = harian.groupby("tanggal")["jumlah"].sum().reset_index()
sent_harian = db.sentimen_ringkas_harian(f)
ih = ihsg[(ihsg["tanggal"] >= awal) & (ihsg["tanggal"] <= akhir)]

# ---- pengaturan bersama ----
p1, p2 = st.columns(2)
geser = p1.toggle("Pindahkan berita akhir pekan/libur ke hari bursa berikutnya", value=True)
target = p2.radio("Yang dibandingkan", ["Return (%)", "|Return| (volatilitas)"], horizontal=True)

df, kor = db.korelasi_lag(total, ihsg, awal, akhir, target, geser)
df_sent, kor_sent = db.korelasi_sentimen_lag(sent_harian, ihsg, awal, akhir, target, geser)

# ---- kartu angka ----
k = st.columns(4)
ui.kartu_angka(k[0], "Berita (sesuai filter)", ui.angka(total["jumlah"].sum()), gaya="lime")
ui.kartu_angka(k[1], "Hari bursa", len(ih))
if len(ih) >= 2:
    kum = (ih["close"].iloc[-1] / ih["close"].iloc[0] - 1) * 100
    ui.kartu_angka(k[2], "IHSG (penutupan terakhir)", ui.angka(ih["close"].iloc[-1]),
                   f"{kum:+.2f}%", "naik" if kum >= 0 else "turun")
else:
    kum = 0
    ui.kartu_angka(k[2], "IHSG (penutupan terakhir)", "-")
r0 = kor["Korelasi"].iloc[0]
ui.kartu_angka(k[3], "Korelasi berita vs " + ("return" if target == "Return (%)" else "|return|"),
               "-" if pd.isna(r0) else f"{r0:.3f}",
               None if pd.isna(r0) else db.kekuatan(r0), "net", gaya="lav",
               ket="lag 0 (hari yang sama)")
st.write("")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "Ringkasan & insight",
    "Sentimen berita",
    "Makro & evaluasi korelasi",
    "Korelasi volume",
    "Topik & peristiwa",
    "Kata pada judul",
])

# ======================================
# TAB 1: ringkasan & insight
# ======================================
with tab1:
    per_sumber = harian.groupby(["tanggal", "sumber"])["jumlah"].sum().reset_index()
    if ih.empty:
        st.info("Tidak ada data IHSG pada rentang ini.")
    else:
        jenis_ihsg = st.radio("Jenis grafik IHSG", ["Candlestick", "Garis"], horizontal=True)
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        op_bar = 0.32 if jenis_ihsg == "Candlestick" else 0.65
        for nama, g in per_sumber.groupby("sumber"):
            fig.add_trace(go.Bar(x=g["tanggal"], y=g["jumlah"], name=f"Berita {nama}",
                                 marker_color=ui.WARNA_SUMBER.get(nama), opacity=op_bar),
                          secondary_y=True)
        if jenis_ihsg == "Candlestick":
            fig.add_trace(go.Candlestick(
                x=ih["tanggal"], open=ih["open"], high=ih["high"],
                low=ih["low"], close=ih["close"], name="IHSG (OHLC)",
                increasing_line_color=ui.NAIK, decreasing_line_color=ui.TURUN,
                increasing_fillcolor=ui.NAIK, decreasing_fillcolor=ui.TURUN
            ), secondary_y=False)
            fig.update_layout(xaxis_rangeslider_visible=False)
        else:
            warna_garis = ui.NAIK if kum >= 0 else ui.TURUN
            fig.add_trace(go.Scatter(x=ih["tanggal"], y=ih["close"], mode="lines",
                                     name="IHSG (penutupan)",
                                     line=dict(color=warna_garis, width=2.2)),
                          secondary_y=False)
        fig.update_yaxes(title_text="IHSG", secondary_y=False)
        fig.update_yaxes(title_text="Jumlah berita", secondary_y=True, showgrid=False)
        fig.update_layout(barmode="stack", hovermode="x unified")
        with ui.kartu("IHSG dan jumlah berita per hari"):
            ui.tampil(fig, 440)

    st.markdown("#### Insight")
    st.caption("Dihitung otomatis dari data pada rentang dan sumber terpilih (semua tema).")
    daftar = db.insight_hubungan(f, geser)
    if daftar:
        ui.kartu_insight(daftar, per_baris=3)
    else:
        st.info("Data terlalu sedikit untuk menghitung insight. Perlebar rentang tanggal.")

# ======================================
# TAB 2: analisis sentimen berita
# ======================================
with tab2:
    if sent_harian.empty:
        st.info("Data sentimen belum tersedia. Pastikan buat_ducklake.py versi terbaru sudah dijalankan.")
    else:
        n_pos = int(sent_harian["positif"].sum())
        n_neg = int(sent_harian["negatif"].sum())
        n_net = int(sent_harian["netral"].sum())
        n_tot = max(n_pos + n_neg + n_net, 1)
        rs0 = kor_sent["Korelasi"].iloc[0] if not kor_sent.empty else np.nan

        ks = st.columns(4)
        ui.kartu_angka(ks[0], "Berita positif", ui.angka(n_pos),
                       f"{n_pos / n_tot * 100:.1f}%", "naik")
        ui.kartu_angka(ks[1], "Berita negatif", ui.angka(n_neg),
                       f"{n_neg / n_tot * 100:.1f}%", "turun")
        ui.kartu_angka(ks[2], "Berita netral", ui.angka(n_net),
                       f"{n_net / n_tot * 100:.1f}%", "net")
        ui.kartu_angka(ks[3], "Korelasi sentimen vs " + ("return" if target == "Return (%)" else "|return|"),
                       "-" if pd.isna(rs0) else f"{rs0:.3f}",
                       None if pd.isna(rs0) else db.kekuatan(rs0),
                       "naik" if (pd.notna(rs0) and rs0 >= 0.1) else "turun" if (pd.notna(rs0) and rs0 <= -0.1) else "net",
                       gaya="lav", ket="lag 0 (skor sentimen harian)")
        st.write("")

        s_kiri, s_kanan = st.columns([3, 2])
        with s_kiri:
            sh = sent_harian.copy()
            sh["ma7"] = sh["avg_sentimen"].rolling(7, min_periods=1).mean()
            fg_s = make_subplots(specs=[[{"secondary_y": True}]])
            fg_s.add_trace(go.Bar(x=sh["tanggal"], y=sh["positif"], name="Positif",
                                  marker_color=ui.NAIK, opacity=0.75), secondary_y=False)
            fg_s.add_trace(go.Bar(x=sh["tanggal"], y=-sh["negatif"], name="Negatif",
                                  marker_color=ui.TURUN, opacity=0.75), secondary_y=False)
            fg_s.add_trace(go.Scatter(x=sh["tanggal"], y=sh["ma7"], mode="lines",
                                      name="Rata-rata skor (7 hari)",
                                      line=dict(color="#2E3270", width=2.2)), secondary_y=True)
            fg_s.update_yaxes(title_text="Jumlah berita (+ / -)", secondary_y=False)
            fg_s.update_yaxes(title_text="Skor sentimen (MA7)", secondary_y=True, showgrid=False)
            fg_s.update_layout(barmode="relative", hovermode="x unified")
            with ui.kartu("Tren sentimen harian (Positif vs Negatif)"):
                ui.tampil(fg_s, 390)

        with s_kanan:
            dn_s = go.Figure(go.Pie(
                labels=["Positif", "Negatif", "Netral"],
                values=[n_pos, n_neg, n_net],
                hole=0.60,
                marker_colors=[ui.NAIK, ui.TURUN, "#C5C8D6"],
                textinfo="percent+label"
            ))
            dn_s.update_layout(showlegend=False)
            with ui.kartu("Proporsi sentimen judul"):
                ui.tampil(dn_s, 390)

        # perbandingan korelasi lag 0-5: Volume vs Sentimen
        c_vol, c_sent = st.columns(2)
        with c_sent:
            with ui.kartu("Korelasi skor sentimen vs IHSG (lag 0-5)"):
                ks_plot = kor_sent.assign(
                    Arah=kor_sent["Korelasi"].apply(lambda v: "Positif" if (pd.notna(v) and v >= 0) else "Negatif")
                )
                bar_s = px.bar(ks_plot, x="Lag", y="Korelasi", color="Arah",
                               color_discrete_map={"Positif": ui.NAIK, "Negatif": ui.TURUN})
                bar_s.update_layout(showlegend=False)
                n_obs = max(int(df_sent["y"].notna().sum()), 1) if not df_sent.empty else 1
                amb_s = 1.96 / np.sqrt(n_obs)
                bar_s.add_hline(y=amb_s, line_dash="dot", line_color=ui.REDUP)
                bar_s.add_hline(y=-amb_s, line_dash="dot", line_color=ui.REDUP)
                ui.tampil(bar_s, 330)
        with c_vol:
            with ui.kartu("Pembanding: korelasi volume berita vs IHSG (lag 0-5)"):
                kv_plot = kor.assign(
                    Arah=kor["Korelasi"].apply(lambda v: "Positif" if (pd.notna(v) and v >= 0) else "Negatif")
                )
                bar_v = px.bar(kv_plot, x="Lag", y="Korelasi", color="Arah",
                               color_discrete_map={"Positif": ui.NAIK, "Negatif": ui.TURUN})
                bar_v.update_layout(showlegend=False)
                n_obsv = max(int(df["y"].notna().sum()), 1)
                amb_v = 1.96 / np.sqrt(n_obsv)
                bar_v.add_hline(y=amb_v, line_dash="dot", line_color=ui.REDUP)
                bar_v.add_hline(y=-amb_v, line_dash="dot", line_color=ui.REDUP)
                ui.tampil(bar_v, 330)

# ======================================
# TAB 3: indikator makro & evaluasi korelasi
# ======================================
with tab3:
    if makro.empty:
        st.warning("Data makro belum tersedia. Jalankan `py scraping_makro.py` lalu `py buat_ducklake.py`.")
    else:
        gab_m, matriks = db.korelasi_multivariabel(total, sent_harian, ihsg, makro, awal, akhir, geser)

        m_kiri, m_kanan = st.columns([3, 2])
        with m_kiri:
            with ui.kartu("Heatmap korelasi multi-variabel (IHSG, Berita, Sentimen & Makro)",
                          "Skala -1 (berlawanan sempurna, merah) hingga +1 (searah sempurna, hijau)."):
                hm = px.imshow(
                    matriks.round(2),
                    text_auto=".2f",
                    zmin=-1, zmax=1,
                    color_continuous_scale=[[0.0, ui.TURUN], [0.5, "#F8F9FC"], [1.0, ui.NAIK]],
                    aspect="auto",
                )
                hm.update_layout(coloraxis_colorbar=dict(title="r"))
                ui.tampil(hm, 420)

        with m_kanan:
            if "IHSG Return (%)" in matriks.columns:
                rank = (matriks["IHSG Return (%)"]
                        .drop(labels=["IHSG Return (%)", "IHSG |Return|"], errors="ignore")
                        .dropna()
                        .sort_values(key=lambda s: s.abs(), ascending=True)
                        .reset_index())
                rank.columns = ["Variabel", "Korelasi"]
                rank["Arah"] = rank["Korelasi"].apply(lambda v: "Positif" if v >= 0 else "Negatif")
                with ui.kartu("Peringkat kekuatan korelasi terhadap Return IHSG"):
                    br = px.bar(rank, x="Korelasi", y="Variabel", orientation="h", color="Arah",
                                color_discrete_map={"Positif": ui.NAIK, "Negatif": ui.TURUN})
                    br.update_layout(showlegend=False)
                    br.add_vline(x=0, line_color=ui.REDUP, line_width=1)
                    ui.tampil(br, 420)

        # perbandingan IHSG vs indikator makro terpilih
        opsi_makro = {
            "Kurs USD/IDR (IDR=X)": ("usdidr", "usdidr_pct", "Rp"),
            "Indeks S&P 500 (^GSPC)": ("sp500", "sp500_pct", "poin"),
            "Harga Emas Dunia (GC=F)": ("emas", "emas_pct", "USD"),
        }
        pilih_m = st.selectbox("Bandingkan pergerakan IHSG dengan indikator makro:", list(opsi_makro))
        kol_lvl, kol_pct, satuan = opsi_makro[pilih_m]
        sub_m = gab_m.dropna(subset=["close", kol_lvl])
        r_m = gab_m["return_pct"].corr(gab_m[kol_pct]) if kol_pct in gab_m.columns else np.nan

        fg_m = make_subplots(specs=[[{"secondary_y": True}]])
        fg_m.add_trace(go.Scatter(x=sub_m["tanggal"], y=sub_m["close"], mode="lines",
                                  name="IHSG", line=dict(color=ui.NAIK, width=2.2)),
                       secondary_y=False)
        fg_m.add_trace(go.Scatter(x=sub_m["tanggal"], y=sub_m[kol_lvl], mode="lines",
                                  name=pilih_m, line=dict(color=ui.TURUN, width=2.0)),
                       secondary_y=True)
        fg_m.update_yaxes(title_text="IHSG", secondary_y=False)
        fg_m.update_yaxes(title_text=f"{pilih_m} ({satuan})", secondary_y=True, showgrid=False)
        fg_m.update_layout(hovermode="x unified")
        ket_r = "-" if pd.isna(r_m) else f"r = {r_m:.3f} ({db.kekuatan(r_m)}) pada perubahan harian (%)"
        with ui.kartu(f"Pergerakan IHSG vs {pilih_m}", f"Korelasi return harian: {ket_r}"):
            ui.tampil(fg_m, 390)

    # kotak analisis & saran mengapa korelasi volume berita lemah
    st.markdown("#### Mengapa Korelasi Volume Berita vs Return IHSG Lemah?")
    ui.kartu_insight([
        ("1. Volume berita netral terhadap arah", "Positif & Negatif saling meniadakan",
         "Hari dengan banyak berita bagus (IHSG naik) dan hari krisis (IHSG anjlok) sama-sama "
         "punya jumlah berita tinggi. Karena itu volume lebih berkorelasi dengan volatilitas (|Return|), "
         "bukan arah naik/turun."),
        ("2. Dominasi faktor makro & global", "IHSG sensitif ke Kurs & Bursa AS",
         "Pergerakan IHSG sangat dipengaruhi arus modal asing, kurs USD/IDR, S&P 500, dan kebijakan "
         "suku bunga global, sehingga media lokal saja tidak cukup menjelaskan variasi harian."),
        ("3. Efek jeda (lag) & sifat event-driven", "Reaksi kuat hanya saat shock",
         "Berita setelah jam tutup bursa (16.00 WIB) baru berdampak pada hari bursa berikutnya, "
         "dan pasar umumnya bereaksi non-linear hanya saat kejutan besar (mis. tarif dagang atau krisis)."),
    ], per_baris=3)

# ======================================
# TAB 4: korelasi volume
# ======================================
with tab4:
    lag = st.slider("Lag (hari bursa)", 0, 5, 0,
                    help="0 = berita dan return di hari yang sama; 1 = return keesokan hari "
                         "bursa, dst.")
    pasangan = pd.DataFrame({"x": df["jumlah"], "y": df["y"].shift(-lag)}).dropna()
    if len(pasangan) < 10:
        st.info("Data terlalu sedikit untuk dihitung. Perlebar rentang tanggal.")
    else:
        r = pasangan["x"].corr(pasangan["y"])
        a, b = st.columns([3, 2])
        with a:
            with ui.kartu(f"Sebaran data (korelasi lag {lag}: {r:.3f})",
                          f"Hubungan {db.kekuatan(r)}. Tiap titik = satu hari bursa."):
                if target == "Return (%)":
                    p_plot = pasangan.assign(Arah=np.where(pasangan["y"] >= 0, "Naik", "Turun"))
                    sc = px.scatter(p_plot, x="x", y="y", color="Arah", opacity=0.7,
                                    labels={"x": "Jumlah berita pada hari bursa",
                                            "y": target + f" (lag {lag})"},
                                    color_discrete_map={"Naik": ui.NAIK, "Turun": ui.TURUN})
                else:
                    sc = px.scatter(pasangan, x="x", y="y", opacity=0.65,
                                    labels={"x": "Jumlah berita pada hari bursa",
                                            "y": target + f" (lag {lag})"},
                                    color_discrete_sequence=[ui.LAVENDER_TUA])
                koef = np.polyfit(pasangan["x"], pasangan["y"], 1)
                xs = np.array([pasangan["x"].min(), pasangan["x"].max()])
                sc.add_trace(go.Scatter(x=xs, y=koef[0] * xs + koef[1], mode="lines",
                                        name="Garis tren",
                                        line=dict(color="#2E3270", width=2, dash="dash")))
                sc.update_layout(showlegend=(target == "Return (%)"))
                ui.tampil(sc, 380)
        with b:
            with ui.kartu("Korelasi pada lag 0-5"):
                kor_plot = kor.assign(
                    Arah=kor["Korelasi"].apply(lambda v: "Positif" if v >= 0 else "Negatif")
                )
                bar = px.bar(kor_plot, x="Lag", y="Korelasi", color="Arah",
                             color_discrete_map={"Positif": ui.NAIK, "Negatif": ui.TURUN})
                bar.update_layout(showlegend=False)
                ambang = 1.96 / np.sqrt(len(pasangan))
                bar.add_hline(y=ambang, line_dash="dot", line_color=ui.REDUP)
                bar.add_hline(y=-ambang, line_dash="dot", line_color=ui.REDUP)
                ui.tampil(bar, 380)
        st.caption(f"Garis putus-putus = batas kira-kira signifikan (±{ambang:.3f}). "
                   "Batang yang tidak melewati garis berarti hubungannya tidak berbeda nyata "
                   "dari nol.")

# ======================================
# TAB 5: topik & peristiwa
# ======================================
with tab5:
    f2 = db.semua_tema(f)
    st.caption("Grafik topik mengabaikan filter Tema dan Kata kunci di sidebar; rentang tanggal "
               "dan sumber tetap berlaku.")
    c1, c2, c3 = st.columns([3, 2, 2])
    pilih = c1.multiselect("Topik kebijakan", list(db.TOPIK),
                           default=["MBG (makan bergizi)", "Danantara", "Efisiensi anggaran"])
    bebas = c2.text_input("Kata bebas (pisahkan koma)", "",
                          help="Contoh: nikel, pajak. Dihitung sebagai satu kelompok.")
    per = c3.radio("Satuan", ["Harian", "Bulanan"], horizontal=True)
    o1, o2, o3 = st.columns(3)
    rata7 = o1.toggle("Rata-rata bergerak 7 hari", value=True, disabled=(per == "Bulanan"))
    tindih = o2.toggle("Tampilkan IHSG", value=True)
    tandai = o3.toggle("Tandai peristiwa penting", value=True)

    kelompok = list(db.kelompok_dari(db.TOPIK, pilih))
    kata_bebas = [x.strip() for x in bebas.split(",") if x.strip()]
    if kata_bebas:
        kelompok.append(("Kata bebas: " + ", ".join(kata_bebas), tuple(kata_bebas)))

    if not kelompok:
        st.info("Pilih minimal satu topik atau isi kata bebas.")
    else:
        t = db.tren_kata(f2, tuple(kelompok), "hari" if per == "Harian" else "bulan")
        t = t.groupby(["waktu", "grup"])["jumlah"].sum().reset_index()
        if t["jumlah"].sum() == 0:
            st.info("Tidak ada judul yang cocok dengan topik/kata ini pada rentang terpilih.")
        else:
            lebar = t.pivot(index="waktu", columns="grup", values="jumlah").fillna(0)
            if per == "Harian":
                lebar = lebar.reindex(pd.date_range(awal, akhir), fill_value=0)
                if rata7:
                    lebar = lebar.rolling(7, min_periods=1).mean()
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            for i, kol in enumerate(lebar.columns):
                fig.add_trace(go.Scatter(x=lebar.index, y=lebar[kol], mode="lines", name=kol,
                                         line=dict(width=2.4, color=ui.WARNA[i % len(ui.WARNA)])),
                              secondary_y=False)
            if tindih and not ih.empty:
                fig.add_trace(go.Scatter(x=ih["tanggal"], y=ih["close"], mode="lines",
                                         name="IHSG", line=dict(color="#9A9DB0", width=1.5,
                                                                dash="dot")),
                              secondary_y=True)
            if tandai:
                for tgl, nama in db.PERISTIWA:
                    tt = pd.Timestamp(tgl)
                    if awal <= tt <= akhir:
                        fig.add_shape(type="line", x0=tt, x1=tt, xref="x", y0=0, y1=1,
                                      yref="paper", line=dict(color=ui.REDUP, width=1,
                                                              dash="dot"))
                        fig.add_annotation(x=tt, xref="x", y=1, yref="paper", text=nama,
                                           textangle=-90, showarrow=False, xanchor="right",
                                           yanchor="top", font=dict(size=10, color=ui.REDUP))
            fig.update_yaxes(title_text="Jumlah berita", secondary_y=False)
            fig.update_yaxes(title_text="IHSG", secondary_y=True, showgrid=False)
            fig.update_layout(hovermode="x unified")
            with ui.kartu("Tren topik dan IHSG"):
                ui.tampil(fig, 440)
            tot = t.groupby("grup")["jumlah"].sum().sort_values(ascending=False)
            st.caption("Total judul yang cocok: " + "; ".join(
                f"{n}: {ui.angka(v)}" for n, v in tot.items()))

    st.markdown("#### Studi peristiwa")
    st.caption("Pergerakan IHSG beberapa hari bursa sebelum dan sesudah sebuah peristiwa. "
               "Hari 0 = hari bursa pertama pada atau setelah tanggal peristiwa. Tanggal "
               "peristiwa bisa disesuaikan di db.py.")
    s1, s2 = st.columns([3, 1])
    nama_p = s1.selectbox("Peristiwa", [f"{db._tgl(t)}: {n}" for t, n in db.PERISTIWA])
    jendela = s2.slider("Jendela (hari bursa)", 3, 10, 5)
    tgl_p = db.PERISTIWA[[f"{db._tgl(t)}: {n}" for t, n in db.PERISTIWA].index(nama_p)][0]
    w = db.studi_peristiwa(ihsg, tgl_p, jendela)
    if w.empty:
        st.info("Tidak ada data IHSG pada sekitar tanggal ini.")
    else:
        a, b = st.columns([3, 2])
        with a:
            with ui.kartu("Indeks IHSG (hari -1 = 100)"):
                warna_garis_p = ui.NAIK if w["indeks"].iloc[-1] >= 100 else ui.TURUN
                warna_titik_p = [
                    ui.NAIK if (pd.notna(v) and v >= 0) else ui.TURUN
                    for v in w["return_pct"]
                ]
                fg = go.Figure(go.Scatter(x=w["hari"], y=w["indeks"], mode="lines+markers",
                                          line=dict(color=warna_garis_p, width=2.5),
                                          marker=dict(size=8, color=warna_titik_p)))
                fg.add_vline(x=0, line_dash="dot", line_color=ui.REDUP)
                fg.add_hline(y=100, line_dash="dot", line_color=ui.GARIS)
                fg.update_layout(xaxis_title="Hari bursa terhadap peristiwa",
                                 yaxis_title="Indeks")
                ui.tampil(fg, 330)
        with b:
            tb = w.copy()
            tb["tanggal"] = tb["tanggal"].dt.date
            st.dataframe(tb.rename(columns={"hari": "Hari", "tanggal": "Tanggal",
                                            "close": "Penutupan", "indeks": "Indeks",
                                            "return_pct": "Return (%)"}).round(2),
                         hide_index=True)

# ======================================
# TAB 6: kata pada judul
# ======================================
with tab6:
    st.caption("Kata yang sering muncul pada judul di hari IHSG naik vs turun. Kata umum dan "
               "kata bukan isi berita (video, foto, simak, dst.) sudah disaring. Daftar "
               "penyaring ada di db.py (STOPWORD).")
    if st.toggle("Hitung analisis kata", value=False,
                 help="Memproses semua judul pada filter; bisa memakan beberapa detik."):
        kata, n = db.kata_naik_turun(f, geser)
        kata = db.bersihkan_kata(kata)
        if kata.empty:
            st.info("Tidak ada judul yang cocok dengan filter.")
        else:
            kol = st.columns(2)
            for k_, (arah, nama, warna) in zip(kol, [("naik", "Hari naik", ui.NAIK),
                                                      ("turun", "Hari turun", ui.TURUN)]):
                top = (kata[kata["arah"] == arah].nlargest(15, "jumlah")
                       .rename(columns={"kata": "Kata", "jumlah": "Jumlah"}))
                with k_:
                    with ui.kartu(f"{nama} ({ui.angka(n.get(arah, 0))} judul)"):
                        if top.empty:
                            st.info("Tidak ada data.")
                        else:
                            gb = px.bar(top.iloc[::-1], x="Jumlah", y="Kata", orientation="h",
                                        color_discrete_sequence=[warna])
                            ui.tampil(gb, 430)
            khas_t = db.kata_khas(kata, "arah", "turun", "naik")
            khas_n = db.kata_khas(kata, "arah", "naik", "turun")
            st.markdown("**Kata yang lebih khas** (muncul minimal 30 kali di kedua kelompok)")
            d1, d2 = st.columns(2)
            if not khas_t.empty:
                d1.markdown("Lebih khas di **hari turun**")
                d1.dataframe(khas_t[["turun", "naik"]].rename(
                    columns={"turun": "Hari turun", "naik": "Hari naik"}))
                d2.markdown("Lebih khas di **hari naik**")
                d2.dataframe(khas_n[["naik", "turun"]].rename(
                    columns={"turun": "Hari turun", "naik": "Hari naik"}))
            else:
                st.info("Kata terlalu sedikit untuk dibandingkan pada filter ini.")
