FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app/credit_system

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/credit_system/requirements.txt
RUN pip install --no-cache-dir -r /app/credit_system/requirements.txt

COPY . /app/credit_system/

RUN chmod +x /app/credit_system/wait-for-db.sh