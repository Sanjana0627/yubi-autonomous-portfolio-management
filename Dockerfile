FROM python:3.12.6-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-challenge.lock .
RUN python -m pip install --no-index --no-deps -r requirements-challenge.lock
COPY src/challenge/ src/challenge/
COPY tests/challenge/ tests/challenge/
COPY run_challenge.py .
CMD ["python", "run_challenge.py"]
