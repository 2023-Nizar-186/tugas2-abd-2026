---
title: NYC Mobility Analytics Dashboard
emoji: 🚕
colorFrom: yellow
colorTo: blue
sdk: docker
app_port: 8501
pinned: false
---

# NYC Mobility Analytics Dashboard

Dashboard interaktif untuk mengeksplorasi pola perjalanan, tarif, dan mobilitas zona dari **NYC Yellow Taxi Trip Records 2025**. Filter dan agregasi dijalankan di DuckDB; hasil ringkas diproses dengan Polars dan divisualisasikan menggunakan Plotly di Streamlit.

## Tujuan

Membantu pengguna melihat pola waktu perjalanan, distribusi biaya dan jarak, zona serta rute yang ramai, dan contoh record yang memenuhi aturan anomali. Hasil anomali merupakan penanda pemeriksaan, bukan klaim bahwa record tersebut pasti salah.

## Dataset

- Sumber: [NYC Taxi & Limousine Commission Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).
- Tahun dan tipe: Yellow Taxi Trip Records 2025, format Parquet bulanan.
- Kolom yang digunakan mencakup waktu pickup/drop-off, zona pickup/drop-off, jarak, fare, total amount, payment type, dan rate code.
- File Parquet tidak disimpan di Git. Bila tidak tersedia, aplikasi mengunduh file bulan yang dipilih dari sumber resmi TLC. Secara default aplikasi meminta Januari–Desember; `ABD_MONTHS` dapat membatasi bulan untuk pengujian atau deployment dengan ruang penyimpanan terbatas.
- Aplikasi menganalisis file yang berhasil disediakan. Jumlah record dan rentang tanggal yang tampil di dashboard berasal dari file tersebut, bukan nilai yang ditetapkan di dokumentasi.

## Teknologi dan arsitektur

```text
NYC TLC monthly Parquet files
        ↓
DuckDB: filter dan agregasi SQL di sisi backend
        ↓
Polars: moving average, label, fitur trip, dan transformasi heatmap
        ↓
Streamlit service cache → Plotly charts, KPI, tabel, dan CSV
```

DuckDB membaca kolom/record yang dibutuhkan dari Parquet, sedangkan Polars menerima hasil query yang ringkas atau cuplikan detail terbatas. Cache `st.cache_data` menyimpan hasil query; koneksi DuckDB dikelola sebagai resource. Aplikasi tidak memuat seluruh dataset ke Pandas. Lihat [docs/architecture.md](docs/architecture.md) untuk uraian aliran data.

## Fitur dashboard

### Filter global

- Rentang tanggal pickup.
- Pickup zone dan drop-off zone.
- Payment type dan rate code.
- Tombol **Reset filters**.

Filter diterapkan pada query backend dan digunakan oleh KPI maupun seluruh tab.

### KPI

- **Total Trips** dan **Total Revenue** menghitung record yang lolos aturan validitas default.
- **Average Fare** adalah rata-rata `total_amount`; **Average Distance** dalam mil.
- **Peak Travel Period** adalah kombinasi hari ISO dan jam pickup dengan volume tertinggi.

### Tab

1. **Temporal Analysis** — tren harian, moving average 7 titik, perjalanan kumulatif, pola per jam, serta heatmap hari-jam.
2. **Fare & Distribution** — distribusi total amount dan jarak, statistik kuantil dan pagar Tukey, ringkasan anomali serta contoh record yang dapat diunduh. Histogram hanya mencakup nilai non-negatif di bawah batas bin yang ditampilkan. Statistik deskriptif mencakup record cocok filter termasuk anomali.
3. **Spatial Mobility** — ranking 15 zona pickup/drop-off, 15 rute populer, serta tabel ringkasan. Nilai zona ditampilkan sebagai ID (`Zone N`); peta tidak ditampilkan karena file referensi koordinat/batas zona tidak disediakan.
4. **Trip Details** — cuplikan perjalanan dengan batas jumlah record, pilihan kolom dan arah urut, format tanggal/angka, serta unduhan CSV.

Aturan anomali mencakup total amount negatif, jarak nol dengan total positif, durasi negatif atau lebih dari 24 jam, jarak lebih dari 100 mil, dan total amount di atas USD 500. Satu record bisa cocok dengan beberapa aturan; karena itu jumlah per kategori tidak boleh dijumlahkan untuk memperoleh jumlah record unik.

## Struktur repository

```text
.
├── app.py                     # Seluruh UI Streamlit dan Plotly
├── src/
│   ├── queries.py              # Query dan agregasi DuckDB
│   ├── service.py              # Cache Streamlit dan facade backend
│   ├── transform.py            # Transformasi Polars dan aturan anomali
│   └── utils.py                # Filter, label, konfigurasi, dan pemuat data
├── tests/test_queries.py       # Tes query dengan Parquet sintetis lokal
├── data/README.md              # Petunjuk dataset
├── docs/architecture.md        # Arsitektur sistem
├── requirements.txt
├── Dockerfile
└── .dockerignore
```

## Menjalankan lokal

Gunakan Python 3.10 atau lebih baru.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

python -m pip install -r requirements.txt
streamlit run app.py
```

Buka `http://localhost:8501`. Jika folder `data/` belum memiliki Parquet, aplikasi mengunduh data yang dipilih saat startup; unduhan semua bulan dapat memerlukan ruang disk dan jaringan yang besar. Untuk pengujian satu bulan di PowerShell:

```powershell
$env:ABD_MONTHS = "1"
streamlit run app.py
```

Di macOS/Linux, gunakan `ABD_MONTHS=1 streamlit run app.py`. Bulan yang didukung adalah `1` sampai `12`, dipisahkan koma. Folder data dapat diubah dengan `ABD_DATA_DIR`; template sumber dapat diubah dengan `ABD_DATA_URL_TEMPLATE` yang memiliki placeholder `{month:02d}`.

## Menjalankan tes

Tes backend membuat data Parquet sintetis di direktori sementara; tes tidak memerlukan unduhan dataset asli.

```bash
python -m compileall -q app.py src tests scripts
python -m pytest -q
```

## Menjalankan dengan Docker

Image mengabaikan file Parquet lokal, jadi build tidak menyalin dataset besar. Kontainer akan mengunduh bulan terpilih ke `/app/data` ketika dijalankan.

```bash
docker build -t nyc-mobility-dashboard .
docker run --rm -p 8501:8501 nyc-mobility-dashboard
```

Untuk membatasi pengambilan data:

```bash
docker run --rm -p 8501:8501 -e ABD_MONTHS=1,2 nyc-mobility-dashboard
```

Opsional, data persisten dapat dipasang ke `/app/data` sebagai volume. Pastikan volume memuat file untuk semua bulan yang diminta oleh `ABD_MONTHS`.

## Deployment Hugging Face Spaces

README ini memuat metadata Space untuk SDK Docker dengan port `8501`. Buat Space baru dengan **Docker SDK**, dorong repository, lalu atur `ABD_MONTHS` di pengaturan environment Space jika ingin membatasi cakupan file. Jika tidak diatur, aplikasi mengambil seluruh bulan tahun 2025; periksa kapasitas penyimpanan Space dan waktu unduh sebelum deployment. File Parquet tidak ikut masuk ke image karena `.dockerignore`.

## Tim dan kontribusi

Nama anggota tersedia di [identitas.md](identitas.md). Proposal [docs/architecture.md](docs/architecture.md) menjelaskan tanggung jawab umum arsitektur, backend, dan frontend, tetapi tidak menetapkan pemetaan tanggung jawab ke nama anggota; README ini tidak mengarang pembagian individu.

## Pernyataan Penggunaan AI

Pekerjaan audit dan implementasi pada repository ini dibantu **GitHub Copilot** untuk penelusuran kode, perbaikan backend dan dashboard, validasi, serta pembaruan dokumentasi. Sebelum pengumpulan, anggota tim perlu meninjau perubahan dan memastikan mereka memahami serta bertanggung jawab atas kode yang diserahkan.
