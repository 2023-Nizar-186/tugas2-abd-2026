# Dockerfile untuk menjalankan dashboard secara LOKAL dan membuktikan reprodusibilitas.
# Deploy publik memakai Streamlit Community Cloud, yang TIDAK membaca file ini
# (lihat docs/tutorial_deploy.md). Jika menambah paket sistem lewat apt-get di sini,
# tambahkan juga ke packages.txt agar tersedia di Streamlit Community Cloud.
FROM python:3.12-slim

WORKDIR /app

# Default membaca Parquet dari HuggingFace (hf://). Untuk mode data lokal,
# jalankan container dengan: docker run -e ABD_DATA_DIR=/app/data -v ...:...
ENV PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/data && chmod 755 /app/data


EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
