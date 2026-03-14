#!/usr/bin/env sh
set -eu

export PATH="/root/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
mkdir -p /app/data/logs
cd /app

if [ -n "${TZ:-}" ] && [ -f "/usr/share/zoneinfo/${TZ}" ]; then
  ln -snf "/usr/share/zoneinfo/${TZ}" /etc/localtime
  printf '%s\n' "${TZ}" > /etc/timezone
fi

python - <<'PY'
import os
import shlex
from pathlib import Path

lines = ["#!/usr/bin/env sh", "set -eu"]
for key, value in sorted(os.environ.items()):
    lines.append(f"export {key}={shlex.quote(value)}")

Path("/app/scripts/container_env.sh").write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
chmod +x /app/scripts/container_env.sh

if [ "${CALENDAR_AUTO_INIT:-true}" = "true" ] || [ "${CALENDAR_AUTO_INIT:-1}" = "1" ]; then
  uv run --no-sync python -m app.main init-calendar
fi

cat > /etc/cron.d/wol-trader-wakeup <<CRON
SHELL=/bin/sh
PATH=/root/.local/bin:/usr/local/bin:/usr/bin:/bin
${CRON_SCHEDULE:-15 8 * * *} root . /app/scripts/container_env.sh; /app/scripts/run_job.sh >> /proc/1/fd/1 2>> /proc/1/fd/2
CRON
chmod 0644 /etc/cron.d/wol-trader-wakeup

echo "[entrypoint] cron schedule: ${CRON_SCHEDULE:-15 8 * * *}"
echo "[entrypoint] starting cron in foreground"
exec cron -f
