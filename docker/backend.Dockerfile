FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/kutter ./kutter
COPY backend/kutraker ./kutraker

# dialout (gid 20 on Debian) grants access to /dev/ttyUSB*
RUN useradd --system --uid 1000 --groups dialout kutter \
    && mkdir -p /data && chown kutter /data
USER kutter
VOLUME /data

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/v1/health')"
CMD ["uvicorn", "kutraker.main:app", "--host", "0.0.0.0", "--port", "8000"]
