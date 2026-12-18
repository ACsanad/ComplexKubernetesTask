FROM python:3.12-slim

ENV APP_MODE=server PYTHONUNBUFFERED=1
WORKDIR /app

RUN pip install --no-cache-dir flask==3.0.3 requests==2.32.3

COPY app.py .
EXPOSE 5000
CMD ["python", "app.py"]