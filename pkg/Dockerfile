FROM python:3.10-slim

WORKDIR /app
COPY pkg/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY pkg /app/pkg
COPY frontend/dist /app/frontend/dist

WORKDIR /app/pkg
EXPOSE 8080
CMD ["uvicorn", "pkg.api.server:app", "--host", "0.0.0.0", "--port", "8080"]
