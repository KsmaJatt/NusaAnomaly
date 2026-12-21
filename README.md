# NusaAnomaly

An Indonesian-language research dashboard for unusual daily price and trading volume patterns on the Indonesia Stock Exchange. It ranks liquid stocks, displays price and volume history, maps eleven sector indices, and compares five-session outcomes after unusual observations.

[Buka dashboard NusaAnomaly](https://nusaanomaly.streamlit.app/)

## Cara membaca skor anomali

**Skor 99 berarti pola perdagangan saham itu sangat tidak biasa dibandingkan dengan saham lain yang lolos penyaringan pada sesi yang sama.** Gunakan skor untuk memilih saham yang ingin ditelusuri lebih dulu. Angka 99 tidak berarti peluang harga naik 99% atau bukti adanya manipulasi.

### Kenapa skornya bisa mencapai 99?

Pada pemindaian 21 Desember 2026, dua saham mendapat skor hampir sama meski harga bergerak berlawanan.

| Saham | Perubahan harga | Volume dibanding rata-rata 20 sesi sebelumnya | Skor |
| --- | ---: | ---: | ---: |
| COCO | +28,07% | 6,99× | 99,46 |
| JTPE | −3,85% | 4,47× | 98,91 |

Volume COCO hampir tujuh kali lipat dari biasanya. Kenaikan harganya juga jauh melampaui pola hariannya. Untuk melihat bagaimana keduanya menghasilkan skor tinggi, pilih baris saham di **Pemindai**. Berikut rincian COCO dari pemindaian tersebut.

| Komponen | Apa yang diukur? | Persentil COCO |
| --- | --- | ---: |
| Isolation Forest | Seberapa mudah pola saham dipisahkan dari pola historis lainnya? | 100,00 |
| Local Outlier Factor (LOF) | Seberapa terpencil pola ini dibandingkan dengan pola historis yang paling mirip? | 99,60 |
| Autoencoder | Seberapa besar kesalahan model saat mencoba membentuk kembali pola yang diamati? | 98,22 |
| Z-score absolut | Seberapa jauh perubahan harga menyimpang dari rata-rata saham itu sendiri, terlepas dari arahnya? | 100,00 |

Sistem membandingkan perubahan harga, volume, dan volatilitas dengan riwayat 20 sesi sebelumnya. Tiga model pertama mempelajari pola historis dari data sebelum periode uji. Untuk setiap komponen, sistem mengurutkan saham pada sesi yang dipilih dan mengubah peringkatnya menjadi persentil. Semakin mendekati 100, semakin tidak biasa hasilnya.

Keempat komponen berbobot sama. Untuk COCO, **(100,00 + 99,60 + 98,22 + 100,00) ÷ 4 ≈ 99,46**. Karena skor akhir merupakan rata-rata empat persentil, skor 99 tidak otomatis berarti saham masuk 1% teratas dalam daftar akhir.

### Cara memakai skor di dashboard

1. Pilih **Anomali** di **Pemindai**. Ambang bawaan 95 menampilkan saham dengan skor minimal 95. Jika ambang dinaikkan ke 99, COCO masih muncul dalam contoh tadi, sedangkan JTPE tidak.
2. Baca **Δ %** untuk melihat arah harga dan **Vol. relatif** untuk melihat aktivitas perdagangan. Nilai 1× berarti volume sama dengan rata-rata 20 sesi sebelumnya. Kolom **Z** menunjukkan penyimpangan bertanda, sedangkan perhitungan skor memakai nilai absolutnya.
3. Pilih saham untuk melihat grafik dan rincian skor. Periksa berita atau aksi korporasi pada tanggal itu untuk mencari kemungkinan penyebabnya.
4. Buka **Uji historis** untuk membandingkan perubahan harga lima sesi kemudian antara kelompok yang mencapai ambang dan kelompok di bawahnya. Hasil historis dapat berubah saat model dilatih ulang.

## Quick start

Python 3.11. On Windows use PowerShell in this directory.

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python sources.py
.venv/Scripts/python scanner.py
.venv/Scripts/python -m pytest -q
.venv/Scripts/python daily.py
.\Start.cmd
```

The first two scripts download and scan the historical archive. An existing ZIP can be passed to sources.py. The daily script fetches Yahoo Finance daily bars for codes in that archive, then builds a separate snapshot. A complete scan takes several minutes. Use Refresh.cmd for later updates and reload the dashboard at http://127.0.0.1:8502. No API key is needed for local analysis.

## Method

- Require a positive trading volume, at least 20 prior valid observations and median estimated daily turnover of at least IDR 100 million. Turnover uses close times volume.
- Compute daily percentage change, standardize against the previous 20 observations with a 0.5 percentage point volatility floor, and compare volume to its prior 20-observation mean.
- Fit a standard scaler, Isolation Forest, novelty-mode Local Outlier Factor and a 3-6-2-6-3 reconstruction network using up to 5,000 observations before the last 60 sessions. Seed 17. The model inputs are signed Z, log(1 + relative volume) and log(1 + volatility).
- Average each session's cross-sectional percentiles for the three anomaly measures and absolute Z. A score of 95 is a ranking statistic. It does not estimate manipulation or predict a return.
- Compare raw closing prices five exchange sessions later. Missing exits and untraded exits are excluded. Outcomes can overlap. This descriptive study does not account for corporate actions, dividends, trading costs, survivorship or changes to index membership. Scores can change as the training window rolls forward.

## Operation and data

GitHub Actions checks Supabase at 18:30, 19:30, 20:30 and 22:00 WIB on weekdays. A current snapshot skips the scan. If a run fails, the last successful release stays online. The manual force option rebuilds the current session. Streamlit Community Cloud runs cloud_app.py and checks for updates every five minutes. Use separate PostgreSQL credentials in GitHub Actions (ANOMALY_WRITER_DSN) and Streamlit Secrets (ANOMALY_READER_DSN). The local dashboard uses its own files. Local Telegram notifications require both TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID environment variables. Do not commit secrets or datasets. Only enable notifications for a destination you control.

Historical directory and index data from [IDX-Dataset](https://github.com/Pholenk/IDX-Dataset) by Bramanditya Adi Prabowo under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Yahoo Finance availability, usage restrictions and rate limits apply. The historical directory can omit new listings and include delisted securities. Today's bar is excluded before 18:00 Jakarta time. A daily refresh aborts if less than 75% of the requested universe reports on the newest date. Check dates and coverage before interpreting the results.
