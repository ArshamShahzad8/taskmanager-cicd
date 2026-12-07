# Docker image for the Task Manager web application
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV APP_PORT=5000
EXPOSE 5000

CMD ["python", "app.py"]
