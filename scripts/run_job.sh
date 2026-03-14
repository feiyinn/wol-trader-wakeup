#!/usr/bin/env sh
set -eu

cd /app
export PATH="/root/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
uv run --no-sync python -m app.main check-and-wake
