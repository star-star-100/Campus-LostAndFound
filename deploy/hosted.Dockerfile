FROM node:24-bookworm-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
COPY frontend/package.json ./frontend/
COPY desktop/package.json ./desktop/
ENV ELECTRON_SKIP_BINARY_DOWNLOAD=1
RUN npm ci --workspace frontend
COPY frontend/ ./frontend/
RUN npm run build:web

FROM python:3.14-slim

WORKDIR /app
COPY backend/requirements.txt backend/requirements-lock.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt -c requirements-lock.txt
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/hosted_server.py backend/manage.py backend/backup.py ./
COPY database/triggers.sql ./sql/
COPY --from=build /app/frontend/dist-web/ ./frontend/dist-web/

ENV CAMPUS_DATA_DIR=/var/data \
    CAMPUS_FRONTEND_DIR=/app/frontend/dist-web \
    CAMPUS_DEMO=0 \
    CAMPUS_REQUIRE_REVIEW=1 \
    CAMPUS_SECURE_COOKIE=1 \
    CAMPUS_WEB_HISTORY=1 \
    PYTHONUNBUFFERED=1

CMD ["python", "hosted_server.py"]
