# nxtp-Server — schlankes Image ohne Client-Abhängigkeiten
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt

COPY nxtp/ nxtp/
COPY server.ini .

# Ohne Root-Rechte laufen (Port 12300 > 1024 braucht keine)
RUN useradd --system --no-create-home --uid 10001 nxtp
USER nxtp

EXPOSE 12300/tcp

HEALTHCHECK --interval=60s --timeout=5s --start-period=10s --start-interval=2s --retries=3 \
    CMD ["python", "-m", "nxtp.healthcheck"]

CMD ["python", "-m", "nxtp.server"]
