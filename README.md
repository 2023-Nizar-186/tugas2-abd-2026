---
title: NYC Mobility Analytics Dashboard
emoji: 🚕
colorFrom: yellow
colorTo: blue
sdk: docker
app_port: 8501
pinned: false
---

# Tugas 2: Data Product — Dashboard Analitik Interaktif

Laporan proyek **NYC Mobility Analytics Dashboard** untuk **Tugas 2** mata kuliah **Analisis Big Data** (S1 Teknik Informatika / Sistem Informasi).

---

## Informasi Umum

| Parameter | Keterangan |
|-----------|------------|
| **Tipe Tugas** | Kelompok (2–3 Mahasiswa) |
| **Diumumkan** | Pertemuan 8 (Phase 1); repositori dibagikan Pertemuan 9 |
| **Platform Pengumpulan** | GitHub (fork dari [`UMM-GURU/tugas2-abd-2026`](https://github.com/UMM-GURU/tugas2-abd-2026)) & HuggingFace Spaces |
| **Bobot Penilaian** | 35% dari Nilai Akhir Mata Kuliah |
| **Deadline Final** | Minggu 14 |

---

## Tahapan Milestone Pengerjaan (Incremental Milestones)

| Fase | Diberikan | Target Check-in | Deliverable Utama |
|------|:---------:|:---------------:|-------------------|
| **Phase 1: Pitch dan Architecture** | Pertemuan 8 | Pertemuan 10 | Pembentukan tim, fork repositori dan pengisian `identitas.md`, pengajuan proposal topik dan skema arsitektur data di `docs/architecture.md`. |
| **Phase 2: Data Pipeline dan Query Engine** | Pertemuan 10 | Pertemuan 11 | Integrasi DuckDB/Polars backend, skrip ekstraksi data dan caching efisien siap dihubungkan ke Streamlit. |
| **Phase 3: Streamlit UI dan Staging Space** | Pertemuan 11 | Pertemuan 12 | Prototype dashboard live di HuggingFace Spaces (staging), pengujian interaktivitas widget dan chart Plotly. |
| **Final Release dan Presentasi** | Pertemuan 12 | Minggu 14 | Final deployment production, video demo 3–4 menit, penyelesaian laporan `README.md`. Presentasi tim bergiliran mulai Minggu 12/13, selesai paling lambat Minggu 14. |

---

## Persiapan GitHub

### 1. Fork Repositori Tugas (oleh satu anggota)

Salah satu anggota (ketua kelompok) melakukan fork repositori berikut ke akun GitHub-nya:

https://github.com/UMM-GURU/tugas2-abd-2026

1. Login ke GitHub dan buka repositori di atas.
2. Klik tombol **Fork** di pojok kanan atas.
3. Hasil fork akan berada di `https://github.com/USERNAME-KETUA/tugas2-abd-2026`.

### 2. Tambahkan Anggota Lain sebagai Collaborator

Pada repositori hasil fork, buka **Settings → Collaborators → Add people**, lalu undang akun GitHub anggota lain. Setiap anggota wajib menerima undangan tersebut agar dapat melakukan push.

### 3. Clone Repositori

Setiap anggota melakukan clone repositori hasil fork milik ketua:

```bash
git clone https://github.com/USERNAME-KETUA/tugas2-abd-2026.git
cd tugas2-abd-2026
```

### 4. Isi `identitas.md`

Isi nama, NIM, dan akun GitHub seluruh anggota pada file [`identitas.md`](identitas.md), lalu commit dan push sebagai commit pertama kelompok:

```bash
git add identitas.md
git commit -m "Isi identitas kelompok"
git push origin main
```

Kontribusi setiap anggota dinilai dari riwayat commit, jadi pastikan akun GitHub yang dicantumkan sama dengan akun yang digunakan untuk commit.

---

## Anggota Kelompok dan Peran

Identitas lengkap (nama, NIM, akun GitHub) dicantumkan di [`identitas.md`](identitas.md). Tabel berikut menjelaskan pembagian peran:

| No | Nama | Peran / Kontribusi Utama |
|:--:|------|--------------------------|
| 1 | Ahmad Nizar Rusdiawan | Repo & Deploy Maintainer — CI/CD, Docker, deploy Streamlit Community Cloud, README, arsitektur, dan pipeline data |
| 2 | Thariq Fadhlurrahman | Data Backend — pipeline data, DuckDB/Polars, publikasi HuggingFace Datasets, analitik lanjutan, dan test |
| 3 | Afllah Abdi Pratomo | Aplikasi Frontend — Streamlit UI, filter, Plotly/choropleth, caching, dan narasi insight |

---

## Tautan Produk Data

- **Live Dashboard (Streamlit Community Cloud):** `https://nyc-mobility-analytics-2025.streamlit.app/`
- **Dataset Olahan (HuggingFace Datasets):** `https://huggingface.co/datasets/Nizar-186/nyc-taxi-processed-2025`
- **Video Demo (3–4 Menit):** `https://youtu.be/[video_id]` atau Google Drive Link

---

## Prasyarat dan Menjalankan Dashboard Secara Lokal

### 1. Menjalankan Langsung dengan Python (Lokal)
```bash
pip install -r requirements.txt
streamlit run app.py
```
Akses dashboard di browser melalui: `http://localhost:8501`

### 2. Menjalankan di Lingkungan Docker
```bash
docker build -t bigdata-dashboard .
docker run -p 8501:8501 bigdata-dashboard
```

---

## Struktur Folder Repositori

```text
.
├── .github/
│   ├── scripts/
│   │   └── bangunkan_app.py     # Membangunkan dashboard via Playwright
│   └── workflows/
│       ├── lint_check.yml       # CI: lint, compile, pytest
│       └── jaga_app_aktif.yml   # Cron keep-alive dashboard
├── data/
│   ├── README.md                # Petunjuk pengunduhan dan skema dataset
│   ├── taxi_zone_lookup.csv     # Lookup ID zona TLC ke nama/borough
│   ├── taxi_zones.geojson       # Geometri polygon peta zona TLC
│   └── model_metrics.json       # Metrik evaluasi model analitik lanjutan
├── docs/
│   ├── architecture.md          # Dokumen arsitektur data product
│   └── tutorial_deploy.md       # Tutorial deploy dan CI/CD
├── scripts/
│   ├── unduh_data.py            # Unduh data mentah NYC TLC 2025
│   ├── preprocess.py            # Pipeline preprocessing Parquet (Polars)
│   ├── build_dataset.py         # Utilitas pembentukan flag anomali (DuckDB)
│   ├── benchmark.py             # Benchmark waktu kueri DuckDB
│   └── train_model.py           # Pipeline analitik lanjutan dan evaluasi model
├── src/
│   ├── queries.py               # Kueri DuckDB berparameter dan transformasi Polars
│   ├── service.py               # Layer cache Streamlit untuk kueri
│   ├── insights.py              # Narasi insight dan laporan kualitas data
│   ├── transform.py             # Transformasi Polars dan aturan anomali
│   ├── utils.py                 # Utilitas data, filter, dan helper query
│   └── zones.py                 # Pemetaan zona dan lookup geografis
├── tests/
│   ├── test_queries.py          # Test query engine DuckDB
│   ├── test_sources.py          # Test sumber data HF/lokal
│   ├── test_insights.py         # Test narasi insight dan kualitas data
│   ├── test_build_dataset.py    # Test pipeline build dataset
│   └── test_model.py            # Test pipeline analitik lanjutan
├── app.py                       # Skrip utama aplikasi Streamlit
├── Dockerfile                   # Konfigurasi container lokal
├── identitas.md                 # Nama, NIM, peran, dan akun GitHub anggota
├── requirements.txt             # Daftar pustaka Python dengan versi terkunci
└── README.md                    # Laporan utama proyek tim
```

---

## Insight Utama

1. Jam paling ramai adalah Kamis pukul 18:00–19:00, dengan 483.835 perjalanan bersih (1,04%), berdasarkan grafik distribusi perjalanan per jam; secara agregat, jam 18:00 mencatat 3.103.760 perjalanan (6,69%).
2. Zona pickup paling aktif adalah Upper East Side South (Manhattan), dengan 2.063.887 perjalanan atau 4,45% dari seluruh perjalanan bersih, berdasarkan grafik ranking zona pickup.
3. Zona drop-off paling aktif adalah Upper East Side North (Manhattan), dengan 1.887.060 perjalanan (4,07% dari perjalanan bersih), berdasarkan grafik ranking zona tujuan.
4. Rata-rata pembayaran adalah $26,91, sedangkan median pembayaran adalah $21,30, berdasarkan statistik distribusi pembayaran pada seluruh 48.722.573 catatan 2025 (termasuk anomali, sesuai panel dashboard).
5. Rata-rata jarak perjalanan adalah 6,84 mil, dengan median 1,85 mil, berdasarkan grafik distribusi jarak pada seluruh catatan 2025; rata-rata tertarik oleh jarak ekstrem, sedangkan pada perjalanan bersih rata-ratanya 3,49 mil dan mediannya 1,91 mil.
6. Terdapat 2.306.591 perjalanan anomali atau 4,73% dari seluruh catatan 2025, terutama karena Jarak nol, tarif > 0 (1.327.183 catatan), diikuti Total amount negatif (973.721 catatan), berdasarkan ringkasan anomali dashboard.

---

## Etika Data dan UU PDP

Dataset NYC TLC Yellow Taxi Trip Records 2025 merupakan data publik yang telah dianonimkan: tidak memuat nama penumpang atau pengemudi, NIK, nomor telepon, nomor kartu kredit, maupun alamat/koordinat presisi. Data hanya memuat waktu penjemputan/pengantaran, ID zona TLC, jarak, komponen tarif, kode jenis pembayaran, dan kode tarif. Meskipun demikian, kombinasi stempel waktu presisi dan zona pickup/drop-off masih berpotensi menimbulkan risiko inferensi pergerakan atau re-identifikasi tidak langsung apabila digabungkan dengan data eksternal; menampilkan contoh baris individual juga berisiko memperlihatkan pola perjalanan tertentu.

Dashboard memitigasi risiko tersebut dengan: (1) menjalankan filter dan agregasi di DuckDB serta menampilkan ringkasan dan ranking per zona/periode, bukan dataset mentah; (2) membatasi jumlah baris pada tampilan detail dan tidak menampilkan identifier pribadi apa pun; (3) tidak menyimpan data masukan pengguna dan tidak mempublikasikan dataset mentah di repositori GitHub; (4) hanya mempublikasikan Parquet terproses yang sudah dibersihkan di HuggingFace Datasets publik. Praktik ini sejalan dengan prinsip UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi, khususnya minimisasi data, pembatasan tujuan penggunaan, dan pengendalian risiko re-identifikasi.

---

## Penilaian

Tugas 2 menghasilkan **dua nilai per mahasiswa**: **Sub-CPMK 3** (analitik skala besar, model, dan evaluasi) dan **Sub-CPMK 4** (data app, deployment, Docker, dan etika data). Setiap nilai dihitung dari tiga komponen:

| Komponen | Bobot | Dinilai dari |
|----------|:-----:|--------------|
| **Produk tim** | 40% | Sama untuk semua anggota |
| **Peran perorangan** | 50% | Rubrik sesuai peran di `identitas.md`, hanya dari commit dan PR milik sendiri |
| **Pemahaman perorangan** | 10% | Penjelasan Anda sendiri di video tentang bagian yang Anda kerjakan |

Setiap kriteria dimulai dari 100 dan dikurangi dengan alasan tertulis, seperti Tugas 1. Bobot di tabel berikut adalah bobot di dalam Sub-CPMK yang sama.

### Produk Tim (40%)

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Skala data | 3 | 50% | Dataset > 1 juta baris atau > 500 MB, terverifikasi lewat tautan HF Datasets |
| Relevansi & insight | 3 | 50% | `docs/architecture.md` terisi; minimal 5 butir di bagian **Insight Utama** |
| Dashboard live & berfungsi | 4 | 40% | URL `*.streamlit.app` di README bisa dibuka; semua filter dan grafik berjalan saat dicoba dosen di masa penilaian |
| Video presentasi & demo | 4 | 35% | Video 3–4 menit sesuai isi wajib di bagian **Video Presentasi** di bawah |
| Etika data & UU PDP | 4 | 25% | Bagian **Etika Data dan UU PDP** di README: risiko data pribadi dan cara melindunginya |

### Video Presentasi

Presentasi kelompok **seluruhnya berupa video rekaman** berdurasi **3–4 menit**; tidak ada presentasi di kelas. Unggah ke YouTube (boleh *unlisted*) atau Google Drive yang bisa dibuka siapa saja, lalu cantumkan tautannya di **Tautan Produk Data**. Setiap anggota **tampil dan bersuara** menjelaskan bagian perannya sendiri; penjelasan ini menjadi nilai **Pemahaman perorangan** (anggota yang tidak tampil mendapat 0).

| Perkiraan waktu | Segmen | Penyaji | Wajib terlihat |
|---|---|---|---|
| 0:00–0:20 | Pembuka | bebas | Kelompok dan anggota, pertanyaan bisnis, sumber dan skala data (jumlah baris, ukuran) |
| 0:20–1:00 | Pipeline data | Data Backend | Alur data mentah → Parquet → HF Datasets, contoh query DuckDB, model dan metrik evaluasi (jika ada) |
| 1:00–2:30 | Demo dashboard | Aplikasi Frontend | Dibuka dari URL `*.streamlit.app` (bukan localhost), memakai filter, KPI dan grafik, **2–3 insight utama beserta angkanya** |
| 2:30–3:10 | Repo dan deploy | Maintainer | PR yang di-review, CI hijau, proteksi `main`, redeploy otomatis setelah merge, cron keep-alive, rilis `v1.0` |
| 3:10–3:40 | Etika dan penutup | bebas | Risiko data pribadi dan UU PDP, keterbatasan analisis, kesimpulan |

Nilai video dimulai dari 100 dan dikurangi:

| Temuan | Pengurangan |
|---|---|
| Durasi di luar 3:00–4:15 | −10 |
| Segmen wajib tidak ada | −10 per segmen |
| Demo dari localhost, bukan URL Streamlit Cloud | −15 |
| Insight hanya membaca grafik, tanpa angka dan maknanya | −10 |
| Suara atau tampilan tidak jelas | −5 |
| Tautan tidak ada atau tidak bisa dibuka | nilai video 0 |

Kelompok dengan anggota kurang dari tiga tetap menyajikan semua segmen.

**Dashboard harus tetap live** sampai nilai diumumkan: dosen membuka URL dan mencoba filter serta grafik sendiri (Langkah 8 tutorial menjaga aplikasi tidak tidur).

### Rubrik Peran (50%)

Bukti diambil dari **commit dan pull request akun GitHub Anda sendiri**: baris yang Anda tulis (dilihat dengan `git blame`) di wilayah peran Anda. Pekerjaan anggota lain di wilayah peran Anda tidak dihitung untuk Anda; membantu peran lain boleh, tetapi tidak menggantikan pekerjaan di peran sendiri.

**Data Backend** — wilayah: `src/`, `tests/`, `scripts/`, `notebooks/`, `data/README.md`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Pipeline data skala besar | 3 | 40% | Skrip unduh dan pembersihan yang bisa dijalankan ulang; DuckDB/Polars (bukan Pandas); pemrosesan out-of-core; output Parquet; data besar tidak di-commit |
| Analitik lanjutan & evaluasi model | 3 | 35% | Minimal satu analitik lanjutan (ML, NLP/sentimen, forecasting, clustering, atau deteksi anomali) dengan data latih/uji, metrik evaluasi (F1, RMSE, AUC, dll.), dan strategi hemat memori |
| Kualitas data & test | 3 | 25% | Aturan validasi dan penanganan null/duplikat; minimal 3 test sendiri di `tests/` |
| Query engine untuk dashboard | 4 | 60% | `src/queries.py` dipakai `app.py`: kueri berparameter (`?`), agregasi di DuckDB, data dibaca dari HF Datasets (`hf://`) |
| Dokumentasi & publikasi data | 4 | 40% | `data/README.md` diisi sendiri; Parquet olahan dipublikasikan di HuggingFace Datasets |

**Aplikasi Frontend** — wilayah: `app.py`, `pages/`, `.streamlit/config.toml`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Analisis & narasi insight | 3 | 100% | Minimal 5 narasi insight di dashboard yang menjelaskan grafik dan hasil model |
| Interaktivitas | 4 | 30% | Minimal 3 widget filter; hasil kosong ditangani dengan pesan, bukan error |
| Visualisasi | 4 | 35% | Minimal 6 grafik Plotly/Altair, minimal 3 jenis, dengan judul dan label sumbu |
| Performa & caching | 4 | 20% | `@st.cache_data`/`@st.cache_resource`; data mentah tidak dibaca langsung di aplikasi |
| Tata letak & KPI | 4 | 15% | Kartu KPI (`st.metric`), tab/kolom, filter di sidebar |

**Repo & Deploy Maintainer** — wilayah: `.github/`, `Dockerfile`, `requirements.txt`, `packages.txt`, `README.md`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Reprodusibilitas & pengujian otomatis | 3 | 100% | `requirements.txt` dengan versi; CI menjalankan `pytest` dan hijau di `main`; README menjelaskan cara menjalankan |
| Alur kerja Git & pull request | 4 | 35% | Branch protection + status check wajib di `main`; minimal 5 PR di-merge, mayoritas di-review anggota lain; pesan commit bermakna |
| Deploy & Docker | 4 | 40% | Aplikasi live dari `main` di Streamlit Community Cloud; tidak ada token/rahasia di repo; `Dockerfile` menjalankan Streamlit |
| Dokumentasi & rilis | 4 | 25% | README tanpa isian template, AI disclosure terisi, rilis/tag `v1.0` |

Kelompok 2 orang: anggota yang merangkap Maintainer dinilai dengan rata-rata rubrik kedua perannya. Mahasiswa yang mengerjakan sendiri memegang ketiga peran.

## Pernyataan Penggunaan AI (AI Disclosure Statement)

Wajib diisi oleh seluruh kelompok:
- **Apakah menggunakan AI (ChatGPT / Claude / GitHub Copilot / LLM lain)?** [Ya / Tidak]
- **Jika Ya, sebutkan alat yang digunakan:** [Sebutkan alat]
- **Komponen mana yang dibantu AI:** [Misal: saran kueri SQL window function, perbaikan CSS layout]
- **Komitmen Tim:** Seluruh anggota tim memahami sepenuhnya kode yang diserahkan dan bertanggung jawab penuh atas integritas serta fungsionalitas aplikasi saat evaluasi/presentasi.
