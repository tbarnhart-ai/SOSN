FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .

RUN apt-get update && apt-get install -y --no-install-recommends gosu && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home sosn && mkdir -p /data && chown sosn:sosn /data

COPY app.py server.py index.html privacy.html ./

ENV PYTHONUNBUFFERED=1

CMD ["sh","-c","chown sosn:sosn /data && exec gosu sosn waitress-serve --listen=0.0.0.0:${PORT:-8080} --threads=4 --max-request-body-size=100000 app:application"]

