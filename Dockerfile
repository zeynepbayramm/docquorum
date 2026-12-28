FROM python:3.12-slim

WORKDIR /app

# Text recognition for scans and photos
RUN apt-get update \
    && apt-get install --yes --no-install-recommends tesseract-ocr tesseract-ocr-tur \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1

# Dependencies change rarely, so they get a layer of their own.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[postgres]"

COPY app ./app
COPY examples ./examples

RUN useradd --create-home docquorum && mkdir data && chown docquorum data
USER docquorum
VOLUME /app/data

EXPOSE 8501
HEALTHCHECK CMD python -c "import urllib.request as r; r.urlopen('http://localhost:8501/_stcore/health')"
CMD ["streamlit", "run", "app/main.py", "--server.address=0.0.0.0", "--server.headless=true", "--browser.gatherUsageStats=false"]
