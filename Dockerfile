FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home sosn && mkdir /data && chown sosn:sosn /data
COPY app.py server.py index.html privacy.html contact.html ./
USER sosn
ENV PYTHONUNBUFFERED=1
CMD ["sh","-c","waitress-serve --listen=0.0.0.0:${PORT:-8080} --threads=4 --max-request-body-size=5300000 app:application"]
