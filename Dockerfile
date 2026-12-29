# Multi-stage Dockerfile for Hugging Face Spaces (Space: "Fresher", port 7860)
# Stage 1: Build React + TypeScript + Tailwind SPA
FROM node:22-slim AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Python 3.13 FastAPI + JobSpy + Internshala + Direct ATS Scrapers
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/user \
    PORT=7860

RUN apt-get update && apt-get install -y --no-install-recommends \
    libxml2 libxslt1.1 curl ca-certificates && \
    rm -rf /var/lib/apt/lists/* && \
    useradd -m -u 1000 user

WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY --chown=user:user backend/app ./app
COPY --chown=user:user backend/data ./data
COPY --from=frontend-builder --chown=user:user /frontend/dist ./static

RUN mkdir -p /app/data && chown -R user:user /app
USER user

EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
