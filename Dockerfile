FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY solalert ./solalert
COPY run.py .

ENV SQLITE_PATH=/data/solalert.sqlite3
VOLUME /data

CMD ["python", "run.py"]
