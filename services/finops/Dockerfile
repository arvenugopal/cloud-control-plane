FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && useradd --create-home --uid 10001 appuser

COPY services /app/services

USER 10001

EXPOSE 8002

CMD ["uvicorn", "services.finops.app:app", "--host", "0.0.0.0", "--port", "8002"]
