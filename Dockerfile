# One image that serves the API and the React app from a single URL.
#   docker build -t creditiq .   &&   docker run -p 5000:5000 creditiq
# Used by docker-compose.yml and render.yaml. (backend/Dockerfile builds the API alone.)

# ---- stage 1: build the React app -------------------------------------------------
FROM node:22-alpine AS frontend
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# No VITE_API_BASE_URL: the app calls /api/v1 on whatever host serves it.
RUN npm run build

# ---- stage 2: API + static files --------------------------------------------------
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    FRONTEND_DIR=/app/static

# libgomp1: OpenMP runtime that the XGBoost and scikit-learn wheels load.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Train at build time, in this exact environment, so the model files always match
# the pinned library versions. Copied before the app code so a code-only change
# reuses this cached layer.
COPY backend/ml ./ml
COPY backend/data ./data
COPY backend/train_models.py .
RUN python train_models.py

COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/run.py ./
COPY --from=frontend /web/dist ./static

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/instance \
    && chown -R appuser /app/instance
USER appuser

EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/v1/health' % os.environ.get('PORT','5000'), timeout=5)"

ENV FLASK_APP=run.py
# One process with several threads: the models are loaded once (about 250 MB) and
# the free 512 MB tier has no room for a second copy.
CMD ["sh", "-c", "flask db upgrade && exec gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 1 --threads 4 --timeout 120 --access-logfile - run:app"]
