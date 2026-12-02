# NEUROLOOP: one container serving the API + web UI (Hugging Face Docker Space compatible, port 7860)
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 NEUROLOOP_TRACE_DIR=/tmp/neuroloop-traces
WORKDIR /app
COPY backend /app/backend
COPY web /app/web
RUN pip install --no-cache-dir "/app/backend[gemini]"
EXPOSE 7860
CMD ["uvicorn", "neuroloop.api.app:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "7860"]
