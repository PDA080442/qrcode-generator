FROM node:22-alpine AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIST=/app/frontend_dist
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin app \
    && mkdir -p /var/lib/qr/storage /var/log/qr /app/staticfiles /app/frontend_dist \
    && chown -R app:app /var/lib/qr /var/log/qr /app
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY backend/ /app/
COPY VERSION /app/VERSION
COPY --from=frontend /src/dist /app/frontend_dist
RUN chmod +x /app/docker-entrypoint.sh \
    && chown -R app:app /app
USER app
EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
