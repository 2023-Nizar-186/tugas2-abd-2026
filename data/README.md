# Dataset NYC Yellow Taxi 2025

Data sumber adalah **NYC TLC Yellow Taxi Trip Records tahun 2025**, disediakan sebagai file Parquet per bulan melalui [halaman resmi TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

## Penyiapan

Aplikasi mencari file dengan nama:

```text
yellow_tripdata_2025-01.parquet
...
yellow_tripdata_2025-12.parquet
```

Jika file yang diminta tidak tersedia, aplikasi mengunduhnya saat startup dari endpoint Parquet bulanan resmi TLC. Secara default semua 12 bulan diminta. Atur `ABD_MONTHS` untuk memilih bulan, misalnya `1,2,3`; daftar bulan yang diminta harus tersedia atau berhasil diunduh. File sementara yang gagal diunduh tidak digunakan sebagai data.

Lokasi default adalah folder `data/` pada repository. Gunakan `ABD_DATA_DIR` untuk menetapkan lokasi lain. File Parquet diabaikan Git dan Docker image; jangan commit file dataset besar.

## Skema

Query dashboard menggunakan kolom yang tersedia pada rekaman TLC, termasuk:

| Kolom | Keterangan |
|---|---|
| `tpep_pickup_datetime`, `tpep_dropoff_datetime` | Waktu pickup dan drop-off |
| `PULocationID`, `DOLocationID` | ID zona pickup dan tujuan |
| `trip_distance`, `passenger_count` | Jarak dan jumlah penumpang |
| `fare_amount`, `tip_amount`, `total_amount` | Komponen pembayaran |
| `payment_type`, `RatecodeID` | Kategori pembayaran dan rate |

Kolom opsional dan perubahan skema antarbulan ditangani dengan pembacaan DuckDB `union_by_name`. Peta tidak disertakan karena data batas/koordinat zona bukan bagian dari dataset yang dipakai aplikasi.
