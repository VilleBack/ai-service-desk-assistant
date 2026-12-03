FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --only-upgrade libzstd1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py ai_service.py evaluate.py tickets.json evaluation_tickets.json /app/
COPY test_main.py test_ai_service.py test_evaluate.py /app/
RUN useradd --create-home --uid 10001 appuser
RUN chown -R appuser:appuser /app
USER appuser
CMD ["python", "main.py"]

