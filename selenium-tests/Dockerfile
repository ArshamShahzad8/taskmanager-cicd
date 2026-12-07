# Docker image containing the Selenium test cases and all their dependencies
FROM python:3.11-slim

# Headless Chromium browser + matching ChromeDriver from Debian repositories
RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium chromium-driver \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tests

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY test_taskmanager.py .

ENV CHROMEDRIVER_PATH=/usr/bin/chromedriver \
    APP_URL=http://taskmanager-app:5000 \
    HOME=/tmp

RUN mkdir -p /reports && chmod 777 /reports

# Results are written in JUnit XML format to /reports/report.xml
CMD ["pytest", "-v", "--junitxml=/reports/report.xml"]
