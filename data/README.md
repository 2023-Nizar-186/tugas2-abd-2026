# Panduan Dataset — Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam **NYC Mobility Analytics Dashboard** (NYC Yellow Taxi Trip Records 2025).

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar (`*.parquet` dan folder `data/processed/`) sudah diabaikan melalui `.gitignore`. Lookup zona kecil adalah pengecualian karena dibutuhkan backend.

---

## Informasi Dataset Kelompok

- **Nama Dataset:** NYC Yellow Taxi Trip Records 2025
- **Sumber Data:** NYC Taxi and Limousine Commission (TLC) — https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- **URL Unduhan Langsung:** `https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-{MM}.parquet` (ganti `{MM}` dengan `01`–`12`)
- **Dataset Terproses (Hugging Face):** https://huggingface.co/datasets/Nizar-186/nyc-taxi-processed-2025
- **Ukuran File Mentah:** 829,97 MB (791,52 MiB), 12 file Parquet bulanan
- **Ukuran Data Terproses:** 1.189,23 MB (1.134,14 MiB), 12 file Parquet terkompresi Zstd di `data/processed/`
- **Jumlah Baris:** 48.722.602 baris
- **Format File:** Parquet (data mentah); Parquet + Zstd (data terproses)
- **Jumlah Kolom:** 20 kolom mentah; 29 kolom setelah preprocessing (20 kolom asli + 9 kolom turunan)
- **Jumlah Anomali Unik:** 2.306.591 perjalanan (±4,73% dari total baris)
- **Periode Data:** Januari–Desember 2025
- **Granularitas:** Satu baris merepresentasikan satu perjalanan taksi kuning (yellow taxi)

### Karakteristik Dataset

1. **Informasi Waktu:** waktu penjemputan (`tpep_pickup_datetime`) dan pengantaran (`tpep_dropoff_datetime`).
2. **Informasi Lokasi:** kode zona penjemputan (`PULocationID`) dan tujuan (`DOLocationID`) dalam ID zona TLC 1–265; dataset tidak menyertakan koordinat atau batas wilayah.
3. **Informasi Perjalanan:** jarak tempuh dalam mil dan jumlah penumpang.
4. **Informasi Keuangan:** tarif dasar, biaya tambahan, pajak, tip, tol, dan total pembayaran dalam USD.
5. **Informasi Pembayaran:** jenis pembayaran (`payment_type`) dan kode tarif (`RatecodeID`).

**Catatan kualitas data:** secara nominal data mencakup Januari–Desember 2025. Pada data mentah ditemukan 29 baris dengan `tpep_pickup_datetime` di luar tahun 2025 (timestamp paling awal 2007-12-05); dashboard membatasi periode analisis ke 1 Januari–31 Desember 2025.

---

## Instruksi Pengunduhan & Penyiapan Data

### 1. Unduh Data Mentah Secara Otomatis

Cara utama yang dapat dijalankan ulang:

```bash
python scripts/unduh_data.py
```

Untuk sebagian bulan:

```bash
python scripts/unduh_data.py --months 1,2,3
```

Skrip melewati file Parquet yang sudah valid, mengunduh melalui file `.part`, dan memvalidasi Parquet sebelum file dipindahkan menjadi file final. Jika unduhan gagal, skrip keluar dengan kode non-zero.

Repositori sudah menyediakan downloader di `src/utils.py` (`ensure_data()`). Jalankan dari root repositori:

```bash
python -c "from src.utils import ensure_data; ensure_data()"
```

Perintah tersebut mengunduh file `data/yellow_tripdata_2025-01.parquet` sampai `data/yellow_tripdata_2025-12.parquet`, melewati file yang sudah ada, dan memakai URL CloudFront resmi NYC TLC. Untuk mengunduh sebagian bulan saja:

```bash
ABD_MONTHS=1,2,3 python -c "from src.utils import ensure_data; ensure_data()"
```

Di Windows PowerShell:

```powershell
$env:ABD_MONTHS = "1,2,3"
python -c "from src.utils import ensure_data; ensure_data()"
```

Alternatif pengunduhan manual dengan `curl`:

```bash
for month in $(seq -w 1 12); do
  curl -L -o "data/yellow_tripdata_2025-${month}.parquet" \
    "https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-${month}.parquet"
done
```

### 2. Jalankan Preprocessing (pipeline utama)

Preprocessing membentuk fitur turunan dan flag anomali menggunakan Polars, lalu menulis Parquet baru dengan kompresi Zstd ke `data/processed/`. Jumlah baris output diverifikasi sama dengan input sebelum file final ditulis.

`scripts/preprocess.py` adalah pipeline utama karena menghasilkan fitur lengkap, memeriksa kolom wajib, mempertahankan jumlah baris, dan aman dijalankan ulang. `scripts/build_dataset.py` tetap tersedia sebagai utilitas DuckDB untuk kebutuhan validasi atau pembuatan ulang flag `is_anomaly` saja.

Untuk mengikuti Langkah 9a, gunakan entry point pipeline berikut:

```bash
python scripts/preprocess.py
```

Pipeline akan membaca `data/yellow_tripdata_2025-*.parquet` dan menghasilkan file terproses di `data/processed/`. Menjalankannya lagi akan melewati output yang masih lebih baru daripada input, sehingga tidak menumpuk duplikat.

```bash
python scripts/preprocess.py
```

Opsi yang tersedia:

```bash
# Hanya bulan tertentu
python scripts/preprocess.py --months 1,2,3

# Paksa proses ulang walau output sudah ada
python scripts/preprocess.py --force

# Tentukan folder input/output sendiri
python scripts/preprocess.py --input-dir data --output-dir data/processed
```

File mentah tidak diubah atau dihapus. Skrip hanya memproses file yang cocok dengan pola `yellow_tripdata_2025-*.parquet`.

### 3. Struktur Folder Data

```text
data/
├── README.md                              # panduan ini (di-commit)
├── yellow_tripdata_2025-01.parquet ...    # data mentah (diabaikan git)
├── yellow_tripdata_2025-12.parquet
└── processed/
    ├── yellow_tripdata_2025-01.parquet ... # hasil preprocessing (diabaikan git)
    └── yellow_tripdata_2025-12.parquet
```

File Parquet di kedua folder sudah tercakup oleh aturan `.gitignore` (`*.parquet`, `data/raw/`, `data/processed/`).

### 4. Sumber Data untuk Menjalankan Dashboard

- **Mode default (Hugging Face):** dashboard membaca dataset terproses publik `Nizar-186/nyc-taxi-processed-2025` melalui DuckDB dengan pola `hf://datasets/Nizar-186/nyc-taxi-processed-2025/*.parquet`. Tidak memerlukan token. ID dataset dapat ditimpa lewat environment variable `ABD_HF_DATASET`.
- **Mode lokal (data terproses):**

  ```bash
  ABD_DATA_DIR=data/processed streamlit run app.py
  ```

  Di Windows PowerShell:

  ```powershell
  $env:ABD_DATA_DIR = "data/processed"
  streamlit run app.py
  ```

- **Mode lokal (data mentah):** arahkan `ABD_DATA_DIR` ke `data`. Pada mode ini dashboard menghitung anomali langsung dengan aturan SQL karena kolom `is_anomaly` belum tersedia. Secara default (tanpa `ABD_DATA_DIR`), dashboard memakai Hugging Face.

Lookup `taxi_zone_lookup.csv` adalah referensi resmi TLC yang dipakai backend untuk menerjemahkan `LocationID` menjadi nama zona, borough, dan service zone. File kecil ini boleh disimpan di repository; file Parquet tetap tidak boleh di-commit.

`taxi_zones.geojson` berisi polygon Taxi Zone resmi yang digunakan untuk peta aktivitas zona di dashboard.

### 5. Analitik Lanjutan dan Evaluasi Model

Latih ulang model prediksi `total_amount` (DuckDB membaca `hf://` secara default, sampel reservoir dibatasi 100.000 baris, `HistGradientBoostingRegressor`, split 80/20):

```bash
python scripts/train_model.py
```

Skrip hanya membaca kolom yang diperlukan, mengonversi fitur ke `float32`, tidak menyimpan model, dan menulis ringkasan metrik kecil ke `data/model_metrics.json` (RMSE, MAE, R²). Dashboard hanya memuat JSON tersebut sehingga startup tetap ringan. Opsi: `--sample-size`, `--test-size`, `--seed`, dan `--output`.

---

## Skema Struktur Kolom Data

Tipe data mengikuti schema aktual file Parquet (Polars/DuckDB).

### A. Kolom Data Mentah (20 Kolom)

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `VendorID` | Int32 | Kode penyedia layanan TPEP yang melaporkan perjalanan (1 = Creative Mobile Technologies, 2 = Curb Mobility, 6 = Myle Technologies, 7 = Helix) |
| `tpep_pickup_datetime` | Datetime | Tanggal dan waktu penjemputan penumpang |
| `tpep_dropoff_datetime` | Datetime | Tanggal dan waktu pengantaran penumpang |
| `passenger_count` | Int64 | Jumlah penumpang yang diinput pengemudi (dapat kosong) |
| `trip_distance` | Float64 | Jarak tempuh perjalanan dalam mil |
| `RatecodeID` | Int64 | Kode tarif akhir perjalanan (1 = Tarif standar, 2 = JFK, 3 = Newark, 4 = Nassau/Westchester, 5 = Tarif kesepakatan, 6 = Perjalanan grup, 99 = Tidak diketahui) |
| `store_and_fwd_flag` | String | Penanda data disimpan sementara sebelum dikirim ke pusat data (`Y` = ya, `N` = tidak) |
| `PULocationID` | Int32 | ID zona TLC (1–265) lokasi penjemputan; bukan koordinat |
| `DOLocationID` | Int32 | ID zona TLC (1–265) lokasi tujuan; bukan koordinat |
| `payment_type` | Int64 | Kode metode pembayaran (0 = Perjalanan tarif fleksibel, 1 = Kartu kredit, 2 = Tunai, 3 = Tanpa biaya, 4 = Sengketa pembayaran, 5 = Tidak diketahui, 6 = Perjalanan dibatalkan) |
| `fare_amount` | Float64 | Tarif dasar perjalanan (USD) |
| `extra` | Float64 | Biaya tambahan perjalanan, misalnya tarif malam atau permintaan khusus (USD) |
| `mta_tax` | Float64 | Pajak MTA yang dikenakan pada perjalanan (USD) |
| `tip_amount` | Float64 | Tip yang dicatat untuk perjalanan (USD); umumnya terisi untuk pembayaran non-tunai |
| `tolls_amount` | Float64 | Total biaya tol yang dilalui selama perjalanan (USD) |
| `improvement_surcharge` | Float64 | Biaya tambahan peningkatan layanan TLC (USD) |
| `total_amount` | Float64 | Total biaya yang dibayar penumpang, gabungan tarif, surcharge, tip, dan tol (USD) |
| `congestion_surcharge` | Float64 | Biaya tambahan kemacetan (congestion surcharge) (USD) |
| `Airport_fee` | Float64 | Biaya tambahan bandara untuk perjalanan tertentu, misalnya LaGuardia/JFK (USD) |
| `cbd_congestion_fee` | Float64 | Biaya kemacetan Central Business District (CBD) NYC untuk perjalanan tertentu (USD) |

### B. Kolom Turunan Hasil Preprocessing (9 Kolom)

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `trip_duration_min` | Float64 | Durasi perjalanan dalam menit: `(tpep_dropoff_datetime - tpep_pickup_datetime) / 60`, dibulatkan 2 desimal |
| `pickup_hour` | Int8 | Jam penjemputan (0–23) |
| `pickup_dow` | Int8 | Hari penjemputan (1 = Senin, 2 = Selasa, ..., 7 = Minggu) |
| `pickup_month` | Int8 | Bulan penjemputan (1–12) |
| `payment_label` | String | Label Bahasa Indonesia hasil pemetaan `payment_type` (contoh: 1 → `Kartu kredit`; kode tak dikenal → `Tidak diketahui`) |
| `rate_code_label` | String | Label Bahasa Indonesia hasil pemetaan `RatecodeID` (contoh: 1 → `Tarif standar`; kode tak dikenal → `Tidak diketahui`) |
| `avg_speed_mph` | Float64 | Kecepatan rata-rata dalam mil per jam: `trip_distance / (trip_duration_min / 60)`; bernilai null jika durasi ≤ 0 |
| `anomaly_reason` | String | Alasan aturan anomali yang terpenuhi, dipisahkan koma; kosong jika perjalanan tidak anomali. Satu perjalanan dapat memenuhi beberapa aturan sekaligus |
| `is_anomaly` | Boolean | `True` jika perjalanan memenuhi minimal satu aturan anomali, `False` jika normal |

---

## Aturan Deteksi Anomali

Ambang anomali didefinisikan di `src/transform.py` dan dipakai konsisten oleh preprocessing (`flag_anomalies`) maupun fallback SQL di `src/queries.py`.

| Aturan | Kondisi | Makna Bisnis |
|--------|---------|--------------|
| Tarif total negatif | `total_amount < 0` | Nilai pembayaran negatif tidak wajar untuk perjalanan normal |
| Jarak nol dengan tarif positif | `trip_distance == 0` dan `total_amount > 0` | Perjalanan tercatat tanpa jarak tetapi dikenakan biaya |
| Durasi negatif | durasi perjalanan < 0 menit | Waktu pengantaran lebih awal daripada waktu penjemputan |
| Durasi terlalu lama | durasi perjalanan > 1.440 menit (24 jam) | Perjalanan melebihi batas wajar satu hari |
| Jarak terlalu jauh | `trip_distance > 100` mil | Jarak tidak wajar untuk perjalanan taksi dalam kota |
| Tarif terlalu tinggi | `total_amount > 500` USD | Total pembayaran sangat tinggi dan perlu ditinjau |

- Kategori anomali dapat **tumpang tindih**; satu perjalanan bisa memenuhi beberapa aturan.
- Metrik anomali unik menghitung setiap perjalanan anomali satu kali melalui `is_anomaly = True`.
- Total perjalanan anomali unik pada dataset 2025: **2.306.591 baris** (±4,73% dari 48.722.602 baris).
- Pada data terproses, `anomaly_reason` menyimpan label tekstual aturan yang terpenuhi dan `is_anomaly` menjadi acuan utama dashboard.
