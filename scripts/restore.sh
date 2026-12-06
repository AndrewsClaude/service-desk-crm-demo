#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "$#" -lt 1 ]; then
  echo "Использование: bash scripts/restore.sh backups/db_YYYY-MM-DD_HHMM.dump --yes" >&2
  exit 2
fi

DUMP="$1"
shift
if [ "$#" -lt 1 ] || [ "$1" != "--yes" ]; then
  echo "Восстановление заменит рабочие данные. Повторите с флагом --yes." >&2
  exit 2
fi
if [ ! -s "$DUMP" ]; then
  echo "ОШИБКА: дамп не найден или пуст: $DUMP" >&2
  exit 1
fi

BASE="${DUMP%.dump}"
TIMESTAMP="${BASE##*/}"
TIMESTAMP="${TIMESTAMP#db_}"
UPLOADS="backups/uploads_${TIMESTAMP}.tgz"
if [ ! -s "$UPLOADS" ]; then
  echo "ОШИБКА: не найден архив загрузок: $UPLOADS" >&2
  exit 1
fi

HOST_ROOT="$(pwd -W 2>/dev/null || pwd)"
DB_USER="$(docker compose exec -T db printenv POSTGRES_USER | tr -d '\r')"
DB_NAME="$(docker compose exec -T db printenv POSTGRES_DB | tr -d '\r')"
UPLOADS_VOLUME="$(docker compose ps -q backend | xargs -r docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data/uploads"}}{{.Name}}{{end}}{{end}}')"
if [ -z "$UPLOADS_VOLUME" ]; then
  echo "ОШИБКА: не найден volume загруженных файлов" >&2
  exit 1
fi

restart_backend() {
  docker compose start backend >/dev/null 2>&1 || true
}
trap restart_backend EXIT

echo "Останавливаю backend..."
docker compose stop backend >/dev/null

echo "Восстанавливаю базу из $DUMP..."
docker compose exec -T db pg_restore \
  -U "$DB_USER" -d "$DB_NAME" \
  --clean --if-exists --no-owner < "$DUMP"

echo "Восстанавливаю загруженные файлы..."
MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' docker run --rm \
  -v "${UPLOADS_VOLUME}:/data" \
  -v "${HOST_ROOT}/backups:/backup:ro" \
  postgres:16 \
  sh -c "rm -rf /data/* && tar xzf '/backup/uploads_${TIMESTAMP}.tgz' -C /data"

echo "Данные заменены. Backend запускается."
