FROM node:22-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 SHERLOCK_PROFILE=cloud SHERLOCK_DATA=/app/data SHERLOCK_MAX_UPLOAD_MB=10
RUN apt-get update && apt-get install --no-install-recommends -y ffmpeg tesseract-ocr && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY portal-b/site/ ./portal-b/site/
COPY --from=frontend /app/frontend/dist ./frontend/dist
RUN mkdir -p /app/data
EXPOSE 10000
CMD ["sh","-c","exec uvicorn sherlock.api:app --app-dir backend --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
