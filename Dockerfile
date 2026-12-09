# Étape 1 : installation des dépendances dans un environnement virtuel
FROM python:3.12-slim AS build
WORKDIR /app
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

# Étape 2 : image d'exécution minimale, sans outils de build
FROM python:3.12-slim
# Correctifs de sécurité Debian publiés après la construction de l'image de base
# (glibc, OpenSSL, zstd : 9 HIGH corrigeables relevés par Trivy et Grype le 09/12/2026)
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=build /venv /venv
COPY app/ app/
COPY wsgi.py .
ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    NEXANOTES_DB=/tmp/nexanotes.db
USER 10001
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health')"
CMD ["gunicorn", "-b", "0.0.0.0:5000", "wsgi:app"]
