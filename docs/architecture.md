# Dokumen Arsitektur & Pitch Proposal Produk Data (Phase 1)

**Mata Kuliah:** Analisis Big Data  
**Target Check-in:** Pertemuan 10  
**Nama Tim:** Elang 
**Topik / Judul Produk Data:** NYC Mobility Analytics Dashboard — Analisis Pola Mobilitas dan Perjalanan Taksi Berdasarkan Waktu, Lokasi, Jarak, dan Tarif.

---

## 1. Problem Statement & Sasaran Pengguna (The Pitch)

### 1.1 Latar Belakang Masalah

Transportasi merupakan salah satu aspek penting dalam aktivitas perkotaan. Tingginya mobilitas masyarakat di kota besar seperti New York menghasilkan data perjalanan dalam jumlah besar setiap harinya. Data tersebut mencakup waktu penjemputan, waktu pengantaran, lokasi perjalanan, jarak tempuh, jumlah penumpang, serta rincian biaya perjalanan.

Namun, kumpulan data perjalanan yang tersedia dalam format mentah belum tentu mudah dipahami oleh pengguna. Untuk mendapatkan informasi mengenai waktu tersibuk, lokasi dengan aktivitas penjemputan tertinggi, distribusi tarif, dan perubahan pola perjalanan, diperlukan proses pengolahan dan analisis data.

Permasalahan utama yang ingin diselesaikan adalah bagaimana mengolah jutaan catatan perjalanan taksi menjadi informasi yang mudah dipahami melalui dashboard analitik interaktif.

Oleh karena itu, dikembangkan **NYC Mobility Analytics Dashboard**, yaitu produk data berbasis web yang memanfaatkan teknologi Big Data Analytics untuk memproses, menganalisis, dan memvisualisasikan data perjalanan taksi di New York City.

Penggunaan dashboard interaktif diperlukan agar pengguna dapat melakukan eksplorasi data berdasarkan periode waktu, lokasi penjemputan, lokasi tujuan, dan kategori perjalanan tanpa harus mengolah dataset mentah secara manual.

### 1.2 Target Pengguna (Target Audience)

Target pengguna utama produk data ini meliputi:

1. **Analis Transportasi:** Mengidentifikasi pola mobilitas, tren perjalanan, dan perubahan aktivitas transportasi berdasarkan waktu.
2. **Pengelola Transportasi Perkotaan:** Memahami distribusi aktivitas perjalanan dan mengidentifikasi wilayah dengan tingkat permintaan transportasi tinggi.
3. **Peneliti dan Akademisi:** Melakukan eksplorasi data perjalanan untuk penelitian mengenai mobilitas perkotaan dan perilaku transportasi.
4. **Masyarakat Umum:** Memperoleh informasi mengenai pola perjalanan, tarif, dan aktivitas transportasi taksi.

### 1.3 Nilai Tambah & Wawasan Utama

NYC Mobility Analytics Dashboard memberikan nilai tambah melalui penyajian informasi perjalanan dalam bentuk visualisasi yang interaktif dan mudah dipahami.

Wawasan utama yang dapat diperoleh pengguna meliputi:

- **Analisis Tren Perjalanan:** Mengetahui perubahan jumlah perjalanan berdasarkan jam, hari, dan bulan.
- **Identifikasi Jam Sibuk:** Mengetahui periode waktu dengan aktivitas perjalanan tertinggi.
- **Analisis Distribusi Lokasi:** Mengidentifikasi zona penjemputan dan tujuan yang memiliki jumlah perjalanan tertinggi.
- **Analisis Tarif Perjalanan:** Mengetahui rata-rata tarif, total biaya, dan distribusi biaya perjalanan.
- **Analisis Jarak Perjalanan:** Mengidentifikasi karakteristik jarak perjalanan berdasarkan lokasi dan waktu.
- **Analisis Anomali:** Mengidentifikasi perjalanan dengan nilai jarak atau tarif yang tidak wajar untuk ditinjau lebih lanjut.

Melalui informasi tersebut, pengguna dapat memahami karakteristik mobilitas perkotaan berdasarkan data historis perjalanan taksi.

---

## 2. Sumber Dataset & Skala Data

Dataset yang digunakan berasal dari New York City Taxi and Limousine Commission (NYC TLC), yaitu lembaga yang menyediakan data historis perjalanan taksi di New York City.

Penelitian ini menggunakan dataset Yellow Taxi Trip Records tahun 2025.

| Parameter | Keterangan |
|-----------|------------|
| **Nama Dataset** | NYC Yellow Taxi Trip Records 2025 |
| **Sumber Resmi** | NYC Taxi and Limousine Commission (TLC) / NYC OpenData |
| **Format Awal** | Parquet |
| **Ukuran Data** | Sekitar 48 juta baris dan 21 kolom berdasarkan katalog NYC OpenData. Ukuran file dalam MB/GB akan dicatat setelah pengunduhan. |
| **Dimensi Waktu / Temporal** | Januari–Desember 2025 |
| **Frekuensi Data** | Catatan perjalanan individual |
| **Fitur / Kolom Kunci** | VendorID, tpep_pickup_datetime, tpep_dropoff_datetime, passenger_count, trip_distance, RatecodeID, PULocationID, DOLocationID, payment_type, fare_amount, tip_amount, tolls_amount, total_amount, congestion_surcharge, airport_fee, dan cbd_congestion_fee. |

### Karakteristik Dataset

Setiap baris pada dataset merepresentasikan satu catatan perjalanan taksi.

Beberapa kelompok informasi yang tersedia meliputi:

1. **Informasi Waktu:** Waktu penjemputan dan pengantaran penumpang.
2. **Informasi Lokasi:** Kode zona penjemputan dan tujuan perjalanan.
3. **Informasi Perjalanan:** Jarak perjalanan dan jumlah penumpang.
4. **Informasi Keuangan:** Tarif perjalanan, biaya tambahan, tip, dan total pembayaran.
5. **Informasi Pembayaran:** Jenis pembayaran yang digunakan penumpang.

Dataset memiliki skala yang memenuhi persyaratan minimal tugas, yaitu lebih dari satu juta baris.

---

## 3. Diagram Arsitektur Data & Aliran Informasi

Arsitektur sistem dirancang menggunakan DuckDB sebagai mesin kueri analitik, Polars sebagai alat transformasi data, Streamlit sebagai framework dashboard, dan Plotly sebagai library visualisasi.

Aliran data dimulai dari dataset mentah yang disimpan dalam format Parquet, kemudian diproses melalui DuckDB dan Polars sebelum ditampilkan pada antarmuka dashboard.

### Diagram Arsitektur

```mermaid
flowchart TD
    A[NYC Yellow Taxi Dataset 2025<br/>Parquet - 48 Million Rows]
    
    B[Local Storage / Data Directory]
    
    C[DuckDB Analytics Engine<br/>SQL Query and Aggregation]
    
    D[Polars Transformation<br/>LazyFrame Processing]
    
    E[Streamlit Caching Layer<br/>st.cache_data]
    
    F[Streamlit Dashboard UI<br/>Sidebar Filters and Date Picker]
    
    G[Plotly Visualization<br/>Charts and Maps]
    
    H[HuggingFace Spaces<br/>Docker Deployment]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
```

### Penjelasan Aliran Data

1. **Data Source:** Dataset perjalanan taksi tahun 2025 disimpan dalam format Parquet.
2. **Data Storage:** File dataset disimpan dalam direktori data untuk memudahkan pengelolaan dan pembacaan.
3. **DuckDB:** Membaca dataset secara langsung dan menjalankan kueri SQL untuk proses filter, agregasi, serta perhitungan statistik.
4. **Polars:** Melakukan transformasi lanjutan dan membentuk hasil analisis menjadi struktur data yang siap digunakan.
5. **Streamlit Cache:** Menyimpan hasil pemrosesan agar kueri yang sama tidak perlu dihitung berulang kali.
6. **Dashboard UI:** Menyediakan filter interaktif berdasarkan periode dan lokasi perjalanan.
7. **Plotly:** Menampilkan hasil analisis dalam bentuk grafik dan peta interaktif.
8. **Deployment:** Aplikasi dipublikasikan melalui HuggingFace Spaces menggunakan Docker.

---

## 4. Rencana Pemrosesan Data & Strategi Caching

### 4.1 Peran DuckDB (SQL Engine)

DuckDB digunakan sebagai mesin analitik utama untuk membaca dan memproses dataset perjalanan taksi yang memiliki puluhan juta baris.

Data dibaca secara langsung dari file Parquet menggunakan kemampuan pembacaan kolumnar DuckDB sehingga sistem tidak harus memuat seluruh dataset mentah ke dalam memori sekaligus.

Contoh pendekatan pembacaan dataset:

```sql
SELECT *
FROM read_parquet('data/yellow_taxi/*.parquet');
```

Operasi analitik yang akan didelegasikan kepada DuckDB meliputi:

1. **Filtering:** Memfilter data berdasarkan periode waktu, lokasi penjemputan, dan lokasi tujuan.
2. **Aggregation:** Menghitung jumlah perjalanan, rata-rata tarif, total pendapatan, dan rata-rata jarak perjalanan.
3. **Temporal Analysis:** Mengelompokkan perjalanan berdasarkan jam, hari, dan bulan.
4. **Location Analysis:** Menghitung jumlah perjalanan berdasarkan PULocationID dan DOLocationID.
5. **Statistical Analysis:** Menghitung nilai minimum, maksimum, rata-rata, dan distribusi data.
6. **Window Function:** Menghitung tren kumulatif dan moving aggregation berdasarkan periode waktu.

Contoh kueri agregasi:

```sql
SELECT
    DATE_TRUNC('month', tpep_pickup_datetime) AS bulan,
    COUNT(*) AS total_perjalanan,
    AVG(trip_distance) AS rata_rata_jarak,
    AVG(total_amount) AS rata_rata_tarif
FROM read_parquet('data/yellow_taxi/*.parquet')
GROUP BY bulan
ORDER BY bulan;
```

### 4.2 Peran Polars (Transformasi Data)

Polars digunakan sebagai library transformasi data untuk mengolah hasil kueri DuckDB menjadi struktur data yang lebih efisien dan siap divisualisasikan.

Pemrosesan menggunakan pendekatan LazyFrame apabila sesuai agar operasi transformasi dapat dioptimalkan sebelum dieksekusi.

Operasi yang direncanakan meliputi:

1. **Data Cleaning:** Menangani nilai kosong dan memeriksa data perjalanan yang tidak valid.
2. **Feature Engineering:** Membuat fitur tambahan seperti durasi perjalanan, jam perjalanan, hari, dan bulan.
3. **Temporal Transformation:** Mengelompokkan data berdasarkan interval waktu tertentu.
4. **Moving Average:** Menghitung rata-rata bergerak untuk melihat perubahan tren perjalanan.
5. **Pivoting:** Mengubah struktur data untuk kebutuhan analisis berdasarkan waktu dan lokasi.
6. **Data Preparation:** Menyiapkan hasil transformasi dalam bentuk DataFrame yang dapat digunakan oleh Plotly.

Contoh pembuatan fitur durasi perjalanan:

```python
import polars as pl

df = df.with_columns(
    (
        pl.col("tpep_dropoff_datetime")
        - pl.col("tpep_pickup_datetime")
    ).alias("trip_duration")
)
```

Hasil transformasi digunakan sebagai input visualisasi pada dashboard.

### 4.3 Strategi Optimasi Memori & Caching Streamlit

Mengingat dataset memiliki puluhan juta baris, optimasi memori menjadi salah satu aspek penting dalam pengembangan aplikasi.

Strategi yang diterapkan meliputi:

**1. Pembacaan Data Secara Selektif**

DuckDB hanya membaca kolom dan baris yang diperlukan untuk analisis tertentu sehingga mengurangi penggunaan memori dan proses I/O.

**2. Pemanfaatan Format Parquet**

Format Parquet digunakan karena mendukung penyimpanan kolumnar dan pembacaan kolom secara selektif.

**3. Penggunaan Polars LazyFrame**

LazyFrame digunakan untuk mengoptimalkan rangkaian transformasi sebelum proses eksekusi dilakukan.

**4. Implementasi Streamlit Caching**

Fungsi kueri dan agregasi yang membutuhkan waktu pemrosesan cukup besar akan menggunakan decorator `@st.cache_data`.

Contoh implementasi:

```python
import streamlit as st
import duckdb

@st.cache_data
def load_analytics(start_date, end_date):
    con = duckdb.connect()

    query = """
        SELECT
            COUNT(*) AS total_trips,
            AVG(trip_distance) AS avg_distance,
            AVG(total_amount) AS avg_fare
        FROM read_parquet('data/yellow_taxi/*.parquet')
        WHERE tpep_pickup_datetime
        BETWEEN ? AND ?
    """

    result = con.execute(
        query,
        [start_date, end_date]
    ).fetchdf()

    con.close()

    return result
```

**5. Pengelolaan Memori**

Dataset mentah tidak akan disimpan secara keseluruhan dalam Streamlit Session State. Session State hanya digunakan untuk menyimpan informasi interaksi pengguna yang diperlukan.

Hasil agregasi yang lebih kecil akan digunakan untuk kebutuhan visualisasi.

Strategi tersebut diharapkan dapat menjaga performa aplikasi ketika pengguna mengubah filter dan melakukan eksplorasi data.

---

## 5. Rencana Tampilan Dashboard (Wireframe & Fitur UI)

Dashboard dirancang menggunakan Streamlit dengan tampilan yang sederhana, informatif, dan mudah digunakan.

### 5.1 Header & Key Metrics KPI

Bagian header menampilkan nama produk data dan deskripsi singkat dashboard.

Di bawah header terdapat empat kartu metrik utama:

| KPI | Deskripsi |
|-----|-----------|
| Total Trips | Jumlah seluruh perjalanan berdasarkan filter aktif |
| Average Fare | Rata-rata total biaya perjalanan |
| Average Distance | Rata-rata jarak perjalanan dalam mil |
| Peak Travel Period | Periode dengan jumlah perjalanan tertinggi |

### 5.2 Filter Interaktif (Sidebar)

Sidebar digunakan untuk mengatur parameter analisis.

Fitur filter yang direncanakan:

- **Date Range:** Memilih rentang tanggal perjalanan.
- **Pickup Location:** Memilih zona penjemputan berdasarkan PULocationID.
- **Drop-off Location:** Memilih zona tujuan berdasarkan DOLocationID.
- **Payment Type:** Memilih jenis pembayaran.
- **Rate Code:** Memfilter kategori tarif perjalanan.

Seluruh visualisasi akan menyesuaikan parameter filter yang dipilih pengguna.

### 5.3 Panel Visualisasi Utama

Dashboard dibagi menjadi empat tab utama.

#### Tab 1 — Temporal Analysis

Menampilkan pola perjalanan berdasarkan dimensi waktu.

Visualisasi:
- Line chart jumlah perjalanan berdasarkan waktu.
- Tren perjalanan harian dan bulanan.
- Analisis aktivitas perjalanan berdasarkan jam.
- Moving average untuk melihat kecenderungan tren.

Tujuan: Mengidentifikasi periode dengan aktivitas perjalanan tertinggi dan perubahan pola mobilitas.

#### Tab 2 — Fare & Distribution Analysis

Menampilkan karakteristik distribusi tarif dan perjalanan.

Visualisasi:
- Histogram distribusi tarif.
- Box plot jarak perjalanan.
- Box plot total biaya perjalanan.
- Analisis nilai ekstrem atau outlier.

Tujuan: Memahami distribusi biaya dan jarak perjalanan serta mengidentifikasi data yang memiliki karakteristik tidak wajar.

#### Tab 3 — Spatial Mobility Analysis

Menampilkan distribusi perjalanan berdasarkan lokasi geografis.

Visualisasi:
- Peta distribusi lokasi penjemputan.
- Peta distribusi lokasi tujuan.
- Identifikasi zona dengan jumlah perjalanan tertinggi.
- Perbandingan aktivitas antarwilayah.

Pemetaan menggunakan PULocationID dan DOLocationID yang dihubungkan dengan data referensi TLC Taxi Zones.

Tujuan: Mengidentifikasi wilayah dengan tingkat aktivitas perjalanan yang tinggi.

#### Tab 4 — Detailed Data Table

Menampilkan cuplikan data perjalanan berdasarkan filter yang dipilih.

Informasi yang ditampilkan:
- Waktu penjemputan.
- Waktu pengantaran.
- Lokasi penjemputan.
- Lokasi tujuan.
- Jarak perjalanan.
- Tarif perjalanan.
- Total pembayaran.

Fitur tambahan:
- Pagination atau pembatasan jumlah baris.
- Pengurutan berdasarkan kolom tertentu.
- Download hasil analisis dalam format CSV.

Tujuan: Memberikan akses kepada pengguna untuk memeriksa data secara lebih terperinci.

---

## 6. Pembagian Tugas & Tanggung Jawab Anggota Tim

Pembagian tugas dilakukan berdasarkan komponen utama pengembangan produk data.

| Anggota Tim | Tanggung Jawab Utama di Phase 1–4 |
|-------------|-------------------------------------|
| Mahasiswa 1 | Lead Architect & Integration Bridge: Arsitektur sistem, pengelolaan dataset/sample & skrip ekstraksi, lapisan penghubung backend–frontend (menyatukan fungsi query/transformasi + pemetaan zona lokasi agar siap dipakai UI), Dockerfile, dan deployment HuggingFace Spaces. |
| Mahasiswa 2 | Backend & Data Engine: Kueri SQL DuckDB, transformasi & pembersihan data Polars (durasi, waktu, tarif, jarak, anomali), serta optimasi performa & caching (@st.cache_data). |
| Mahasiswa 3 | Frontend & Visualisasi: Tampilan Streamlit, sidebar filter (tanggal, PULocationID, DOLocationID, payment type, rate code), 4 kartu KPI, 4 tab chart Plotly, tabel detail + download CSV, serta penyempurnaan laporan README.md. |

Setiap anggota bertanggung jawab terhadap komponen yang dikerjakan serta berkolaborasi dalam proses integrasi, pengujian, dan penyelesaian produk data.

---

**Catatan Pengembangan:**

Dokumen ini merupakan rancangan awal Phase 1. Implementasi teknis, ukuran file aktual, hasil audit kualitas dataset, dan hasil pengujian performa akan diperbarui pada fase pengembangan berikutnya sesuai dengan hasil implementasi.
