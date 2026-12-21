# TalentLens in a container, for running on a server.
#   docker build -t talentlens .
#   docker run -p 8501:8501 -e TALENTLENS_PASSWORD=your-password -v talentlens-data:/data talentlens
# Or simply: docker compose up -d   (see docker-compose.yml)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TALENTLENS_DATA_DIR=/data

WORKDIR /app

# Tesseract OCR reads scanned CVs and photos, in the languages of the interface.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       tesseract-ocr \
       tesseract-ocr-rus \
       tesseract-ocr-ukr \
       tesseract-ocr-kaz \
       tesseract-ocr-uzb \
       tesseract-ocr-uzb-cyrl \
       tesseract-ocr-kir \
       tesseract-ocr-tgk \
       tesseract-ocr-aze \
       tesseract-ocr-tur \
       tesseract-ocr-deu \
       tesseract-ocr-fra \
       tesseract-ocr-spa \
       tesseract-ocr-por \
       tesseract-ocr-ita \
       tesseract-ocr-pol \
       tesseract-ocr-nld \
       tesseract-ocr-vie \
       tesseract-ocr-ind \
       tesseract-ocr-ara \
       tesseract-ocr-fas \
       tesseract-ocr-heb \
       tesseract-ocr-hin \
       tesseract-ocr-chi-sim \
       tesseract-ocr-jpn \
       tesseract-ocr-kor \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app.py ./
COPY talentlens ./talentlens
COPY .streamlit/config.toml ./.streamlit/config.toml

# Run as an ordinary user; the candidate base lives in the /data volume.
RUN useradd --create-home talentlens && mkdir -p /data && chown talentlens /data
USER talentlens
VOLUME /data

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.headless=true"]
