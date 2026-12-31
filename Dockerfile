# Forkcast web app image.
# Easiest: run it with a local database:  docker compose up --build   then open http://localhost:8000
# On its own:
#   docker build -t forkcast .
#   docker run --rm -p 8000:8080 -e GEMINI_API_KEY=your-key forkcast
# (`docker run --env-file` doesn't remove quotes around values, so quoted lines in .env would break.)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080 \
    LOG_FORMAT=json

# Lets the same image run on AWS Lambda, by turning Lambda events into HTTP requests to PORT.
# Lambda starts it by itself; everywhere else it's an unused file.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0 /lambda-adapter /opt/extensions/lambda-adapter

WORKDIR /app

# Dependencies first: this layer is reused from the cache when only the app code changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app

# Don't run as root inside the container.
RUN useradd --create-home --uid 1000 appuser
USER appuser

EXPOSE 8080

# The app's own middleware logs every request as JSON, so uvicorn's text access log is turned off.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --no-access-log"]
