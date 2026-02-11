FROM python:3.11-slim

WORKDIR /app

COPY consumer-service/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY consumer-service/src /app/src
COPY tests /app/tests

ENV PYTHONPATH=/app/src

CMD ["uvicorn", "consumer_app:app", "--host", "0.0.0.0", "--port", "8001"]
