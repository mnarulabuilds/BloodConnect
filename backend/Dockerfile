FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN addgroup --system app \
    && adduser --system --ingroup app --home /app --no-create-home app \
    && chown -R app:app /app
USER app
EXPOSE 5000
CMD ["uvicorn", "app.main:combined_app", "--host", "0.0.0.0", "--port", "5000"]
