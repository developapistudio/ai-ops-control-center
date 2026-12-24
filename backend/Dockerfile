FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

COPY mcp_server ./mcp_server
COPY backend ./backend
COPY eval ./eval
COPY workflows ./workflows

EXPOSE 8000 8001

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
