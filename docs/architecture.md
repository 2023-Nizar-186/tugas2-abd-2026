# Arsitektur NYC Mobility Analytics Dashboard

Dokumen ini mencatat arsitektur yang digunakan aplikasi, termasuk sumber data, pemrosesan, caching, analitik lanjutan, dan deployment yang sudah berjalan.

## Sasaran

Dashboard mengubah NYC TLC Yellow Taxi Trip Records 2025 menjadi ringkasan yang dapat dieksplorasi melalui filter waktu, zona pickup/drop-off, payment type, dan rate code. Pengguna utama yang dituju adalah analis transportasi, pengelola mobilitas, peneliti, dan mahasiswa.

## Alur data

```mermaid
flowchart LR
    A[NYC TLC monthly Parquet] --> P[scripts/unduh_data.py & preprocess.py]
    P --> H[HuggingFace Datasets: Parquet terproses]
    H -.->|hf://datasets/*.parquet| B[DuckDB read_parquet]
    L[Mode lokal data/processed] -.->|ABD_DATA_DIR| B
    B --> C[SQL filters & aggregates dengan parameter ?]
    C --> D[Polars result transformations]
    D --> E[Streamlit service cache]
    E --> F[Streamlit UI: filter, KPI, Plotly, choropleth map]
    F --> G[CSV export]
    F --> S[Streamlit Community Cloud]
    T[scripts/train_model.py] --> M[data/model_metrics.json]
    M --> F
```

1. `scripts/unduh_data.py` mengunduh 12 file Parquet mentah NYC TLC 2025 secara idempoten dan memvalidasi hasil unduhan.
2. `scripts/preprocess.py` membentuk fitur turunan dan flag anomali dengan Polars `LazyFrame` lalu menulis Parquet terkompresi Zstd ke `data/processed/`. Hasilnya dipublikasikan ke HuggingFace Datasets dan dibaca dashboard melalui `hf://`.
3. `src/utils.py` menentukan lokasi sumber data, memuat Parquet yang diminta, menyusun filter tanggal/kategori, serta menyediakan helper query dengan placeholder `?` dan validasi whitelist.
4. `src/queries.py` membuat koneksi DuckDB ke Parquet. Filter tanggal, zona, payment, dan rate dikirim sebagai binding parameter `?`; agregasi KPI, tren temporal, statistik distribusi, anomali, ranking zona/rute, dan batas record dijalankan di DuckDB. Identifier seperti grain, kolom, dan arah urutan divalidasi lewat whitelist.
5. `src/transform.py` membentuk fitur perjalanan dan label dengan Polars, menghitung moving average, menandai anomali, dan membentuk matriks heatmap.
6. `src/service.py` menyediakan cache `st.cache_data(ttl=3600)` untuk hasil query dan `st.cache_resource` untuk inisialisasi koneksi.
7. `app.py` memuat seluruh UI Streamlit: filter sidebar, KPI `st.metric`, narasi insight, empat tampilan analisis (Pola waktu, Biaya & jarak, Zona & rute, Detail perjalanan), grafik Plotly termasuk peta choropleth zona, tabel, dan unduhan CSV.

DuckDB hanya membaca kolom yang diperlukan pada setiap query; dataset mentah tidak dimuat sekaligus ke memori sebagai Pandas. Hasil ringkasan dan cuplikan detail terbatas dikonversi ke bentuk yang dapat digunakan Streamlit/Plotly.

## Filter dan interpretasi metrik

Filter tanggal menggunakan rentang inklusif di UI dan batas atas eksklusif pada query. Nilai zona, payment, dan rate dibatasi ke opsi yang ditemukan pada file yang dimuat. KPI dan visualisasi temporal/spasial menggunakan perjalanan yang lolos aturan anomali default. Tampilan distribusi dan statistiknya dapat mencakup record anomali agar outlier tetap terlihat.

Aturan anomali: total amount negatif; jarak nol dan total amount positif; durasi negatif atau lebih dari 24 jam; jarak lebih dari 100 mil; total amount di atas USD 500. Aturan kategori dapat tumpang tindih. Jumlah record unik dihitung terpisah dari agregat kategori.

### Strategi optimasi memori dan caching Streamlit

- Fungsi kueri berat dibungkus `@st.cache_data` melalui `src/service.py` sehingga hasil yang sama tidak dihitung ulang saat pengguna mengubah interaksi lain di UI.
- Koneksi DuckDB dan view Parquet dibuat sekali melalui `@st.cache_resource`; koneksi bersifat read-only terhadap dataset.
- Dataset mentah 1 juta+ baris tidak dimuat seluruhnya ke memori Streamlit. Parquet terproses disimpan di HuggingFace Datasets dan DuckDB hanya mengirim hasil ringkas (KPI, agregat, ranking, cuplikan terbatas) ke aplikasi.
- Streamlit Community Cloud gratis menyediakan memori sekitar 1 GB; histogram dibatasi pada rentang tertentu dan detail perjalanan dibatasi jumlah barisnya di DuckDB.

## Analitik lanjutan dan evaluasi model

`scripts/train_model.py` menjalankan pipeline analitik lanjutan sederhana untuk memprediksi `total_amount` perjalanan dari fitur yang tersedia tanpa kebocoran target (`trip_distance`, `pickup_hour`, `pickup_dow`, `PULocationID`, `DOLocationID`, `passenger_count`, `RatecodeID`):

- Sampel dibatasi (default 100.000 baris) melalui DuckDB/Polars, hanya kolom yang diperlukan, dan tipe numerik dipadatkan (`float32`) agar hemat memori.
- Data dibagi menjadi train/test 80/20 (`random_state=42`); model `HistGradientBoostingRegressor` dievaluasi dengan metrik RMSE, MAE, dan R² pada data uji.
- Ringkasan metrik kecil disimpan di `data/model_metrics.json`; dashboard hanya membaca JSON tersebut sehingga tidak ada beban training saat startup.
- Hasil evaluasi terakhir (100.000 baris sampel, 95.376 lolos filter; 76.300 latih dan 19.076 uji): RMSE $7,99, MAE $4,61, dan R² 0,8656.

## Keterbatasan yang diketahui

- Dataset yang tersedia ditentukan oleh file yang berhasil dimuat. `ABD_MONTHS` membatasi bulan yang diminta; tanpa konfigurasi, semua bulan 2025 diminta.
- Data perjalanan tidak memuat koordinat atau alamat penumpang; lokasi hanya berupa ID zona TLC. Nama zona dan borough dipetakan melalui `data/taxi_zone_lookup.csv`, sedangkan batas wilayah peta berasal dari `data/taxi_zones.geojson` yang menampilkan agregat per zona, bukan lokasi individual.
- Histogram total amount dan jarak memiliki batas maksimum untuk menjaga tampilan tetap terbaca; statistik ringkasan memiliki cakupan berbeda dan tetap menampilkan nilai ekstrem.
- Dataset dapat berubah skema antarbulan. DuckDB memakai `union_by_name`; kolom yang digunakan dashboard harus tersedia pada file.

## Deployment

- **Produksi:** Streamlit Community Cloud melakukan deploy otomatis dari branch `main` pada `https://nyc-mobility-analytics-2025.streamlit.app/` dengan Python 3.12. Aplikasi membaca Parquet terproses dari HuggingFace Datasets publik melalui `hf://`.
- **Docker lokal:** `Dockerfile` menjalankan Streamlit pada `0.0.0.0:8501` dengan healthcheck. Image tidak menyertakan dataset Parquet; default container membaca `hf://` dan dapat diarahkan ke data lokal dengan mengatur `ABD_DATA_DIR` saat runtime.
- **Dataset olahan:** `https://huggingface.co/datasets/Nizar-186/nyc-taxi-processed-2025`.

## Tim

Setiap anggota memegang satu peran, dan nilai perorangan dihitung dari rubrik peran tersebut (lihat bagian **Penilaian** di `README.md`). Nama lengkap, NIM, dan akun GitHub tercatat di [identitas.md](../identitas.md).

| Anggota Tim | Peran | Tanggung Jawab Utama di Phase 1 - 4 |
|-------------|-------|-------------------------------------|
| Ahmad Nizar Rusdiawan | Repo & Deploy Maintainer | Branch protection dan review PR, GitHub Actions, Dockerfile, requirements, deploy ke Streamlit Community Cloud, README, serta arsitektur dan pipeline data |
| Thariq Fadhlurrahman | Data Backend | Pengunduhan dan pembersihan data, Parquet di HuggingFace Datasets, `src/queries.py`, analitik lanjutan, test di `tests/` |
| Afllah Abdi Pratomo | Aplikasi Frontend | `app.py`: filter, visualisasi Plotly termasuk peta zona, caching, KPI, dan narasi insight |
