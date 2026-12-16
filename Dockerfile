# CI builds from a mirror of this image (--build-arg BASE_IMAGE=...) because Docker Hub rate-limits shared runners.
ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}
LABEL org.opencontainers.image.source="https://github.com/shanemc92/daily-brief" \
      org.opencontainers.image.description="Local-LLM RSS digest: ranked, deduplicated newspaper-style HTML report" \
      org.opencontainers.image.licenses="MIT"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# compose.yaml overrides the user with PUID:PGID, so this account only matters for a bare `docker run`.
RUN useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app

# requirements.txt is generated from requirements.in with hashes (see its header), so a build installs
# exactly the reviewed versions and refuses anything whose hash differs.
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

COPY digest.py .
COPY content ./content
USER app

# Exec form, so digest.py is PID 1 and receives SIGTERM from `docker stop` (it has a handler for it).
ENTRYPOINT ["python", "/app/digest.py"]
