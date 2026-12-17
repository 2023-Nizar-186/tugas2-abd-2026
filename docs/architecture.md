# Arsitektur NYC Mobility Analytics Dashboard

Dokumen ini mencatat arsitektur yang digunakan aplikasi, bukan rancangan peta atau pemrosesan yang belum tersedia.

## Sasaran

Dashboard mengubah NYC TLC Yellow Taxi Trip Records 2025 menjadi ringkasan yang dapat dieksplorasi melalui filter waktu, zona pickup/drop-off, payment type, dan rate code. Pengguna utama yang dituju adalah analis transportasi, pengelola mobilitas, peneliti, dan mahasiswa.

## Alur data

```mermaid
flowchart LR
    A[NYC TLC monthly Parquet] --> B[DuckDB read_parquet]
    B --> C[SQL filters and aggregates]
    C --> D[Polars result transformations]
    D --> E[Streamlit service cache]
    E --> F[Streamlit UI and Plotly]
    F --> G[CSV export]
    H[Docker / Hugging Face Spaces] --> F
```

1. `src/utils.py` menentukan lokasi file, memuat Parquet yang diminta, dan menyusun filter tanggal serta kategori.
2. `src/queries.py` membuat koneksi DuckDB ke daftar file Parquet. Filter, agregasi KPI, tren temporal, statistik, anomali, ranking zona/rute, dan batas jumlah record dijalankan di query backend.
3. `src/transform.py` membentuk fitur perjalanan dan label dengan Polars, menghitung moving average, menandai anomali, dan membentuk matriks heatmap.
4. `src/service.py` menyediakan cache `st.cache_data` untuk hasil query dan resource warmup.
5. `app.py` memuat seluruh UI Streamlit, filter, KPI, empat tab, Plotly, tabel, dan unduhan CSV.

DuckDB membaca kolom yang diperlukan pada setiap query; data mentah tidak diubah menjadi Pandas sekaligus. Hasil ringkasan dan cuplikan detail terbatas dikonversi ke bentuk yang dapat digunakan Streamlit/Plotly.

## Filter dan interpretasi metrik

Filter tanggal menggunakan rentang inklusif di UI dan batas atas eksklusif pada query. Nilai zona, payment, dan rate dibatasi ke opsi yang ditemukan pada file yang dimuat. KPI dan visualisasi temporal/spasial menggunakan perjalanan yang lolos aturan anomali default. Tab distribusi menampilkan statistik yang dapat mencakup record anomali agar outlier tetap terlihat.

Aturan anomali: total amount negatif; jarak nol dan total amount positif; durasi negatif atau lebih dari 24 jam; jarak lebih dari 100 mil; total amount di atas USD 500. Aturan kategori dapat tumpang tindih. Jumlah record unik dihitung terpisah dari agregat kategori.

## Keterbatasan yang diketahui

- Dataset yang tersedia ditentukan oleh file yang berhasil dimuat. `ABD_MONTHS` membatasi bulan yang diminta; tanpa konfigurasi, semua bulan 2025 diminta.
- ID zona tidak dipetakan ke nama lokasi atau geometri. Dashboard menampilkan `Zone N` serta ranking dan tabel, bukan peta yang dapat mengarang koordinat.
- Histogram total amount dan jarak memiliki batas maksimum untuk menjaga tampilan tetap terbaca; statistik ringkasan memiliki cakupan berbeda dan tetap menampilkan nilai ekstrem.
- Dataset dapat berubah skema antarbulan. DuckDB memakai `union_by_name`; kolom yang digunakan dashboard harus tersedia pada file.

## Deployment

Docker menjalankan Streamlit pada `0.0.0.0:8501`. Image tidak menyertakan dataset Parquet; aplikasi dapat mengunduh bulan terpilih ke `ABD_DATA_DIR` saat startup. Untuk Hugging Face Spaces, gunakan Docker SDK, port 8501, dan atur `ABD_MONTHS` jika ruang penyimpanan atau waktu pengunduhan perlu dibatasi.

## Tim

Nama kelompok dan anggota tercatat di [identitas.md](../identitas.md). Proposal awal mencantumkan peran umum arsitektur/integrasi, backend/data engine, serta frontend/visualisasi, tetapi tidak menetapkan anggota tertentu untuk setiap peran.
