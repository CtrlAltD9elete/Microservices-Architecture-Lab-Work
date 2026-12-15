FROM python:3.13-slim
WORKDIR /shop
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG SERVICE
COPY common.py .
COPY swagger/ ./swagger/
COPY ${SERVICE}_service/ ./api/
ENV DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
