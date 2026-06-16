FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY config.json ./config.json

ENV CONFIG_PATH=/app/config.json
ENV PYTHONUNBUFFERED=1

# Modbus-TCP 5020 + Modbus-RTU over TCP 5021 + Web console 8080
EXPOSE 5020 5021 8080

CMD ["python", "-m", "app.main"]
