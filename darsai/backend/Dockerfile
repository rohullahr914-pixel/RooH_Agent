FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fas tesseract-ocr-eng libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements*.txt /app/backend/
RUN pip install --no-cache-dir -r backend/requirements-rag.txt
RUN useradd --create-home --uid 10001 darsai && mkdir -p /app/data/books /app/data/extracted && chown -R darsai:darsai /app
COPY --chown=darsai:darsai backend /app/backend
COPY --chown=darsai:darsai data/textbook_sources.json /app/data/textbook_sources.json
USER darsai
EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
