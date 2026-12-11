FROM python:3.11-slim
WORKDIR /app
COPY backend/backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/backend/app /app/app
RUN useradd -u 10001 -m partyapp && mkdir -p /app/data /app/uploads && chown -R partyapp:partyapp /app
USER partyapp
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8888", "--workers", "1", "--limit-concurrency", "300"]
