FROM ghcr.io/astral-sh/uv:0.10.9 AS uv-binary

FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/root/.local/bin:/usr/local/bin:/usr/bin:/bin:${PATH}"

COPY --from=uv-binary /uv /usr/local/bin/uv
COPY --from=uv-binary /uvx /usr/local/bin/uvx

RUN apt-get update \
    && apt-get install -y --no-install-recommends cron iputils-ping ca-certificates tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY app ./app
COPY scripts ./scripts

RUN uv sync --frozen --no-dev
RUN chmod +x /app/scripts/*.sh

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
