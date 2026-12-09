FROM python:3.14-slim

WORKDIR /app
COPY backend/requirements.txt backend/requirements-lock.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt -c requirements-lock.txt
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/demo_assets ./demo_assets
COPY backend/manage.py backend/backup.py ./
COPY database/triggers.sql ./sql/
ENV CAMPUS_DATA_DIR=/data PYTHONUNBUFFERED=1
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--ws", "websockets-sansio"]
