#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p backups

HOST_ROOT="$(pwd -W 2>/dev/null || pwd)"
TIMESTAMP="$(date +%Y-%m-%d_%H%M)"
DUMP="backups/db_${TIMESTAMP}.dump"
UPLOADS="backups/uploads_${TIMESTAMP}.tgz"

DB_USER="$(docker compose exec -T db printenv POSTGRES_USER | tr -d '\r')"
DB_NAME="$(docker compose exec -T db printenv POSTGRES_DB | tr -d '\r')"

echo "Создаю дамп базы: $DUMP"
docker compose exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "$DUMP"

if [ ! -s "$DUMP" ]; then
  echo "ОШИБКА: дамп базы пуст или не создан" >&2
  exit 1
fi

UPLOADS_VOLUME="$(docker compose ps -q backend | xargs -r docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data/uploads"}}{{.Name}}{{end}}{{end}}')"
if [ -z "$UPLOADS_VOLUME" ]; then
  echo "ОШИБКА: не найден volume загруженных файлов" >&2
  exit 1
fi

echo "Архивирую загруженные файлы: $UPLOADS"
MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' docker run --rm \
  -v "${UPLOADS_VOLUME}:/data:ro" \
  -v "${HOST_ROOT}/backups:/backup" \
  postgres:16 \
  tar czf "/backup/uploads_${TIMESTAMP}.tgz" -C /data .

if [ ! -s "$UPLOADS" ]; then
  echo "ОШИБКА: архив загруженных файлов пуст или не создан" >&2
  exit 1
fi

echo "ГОТОВО"
echo "  база:      $DUMP"
echo "  загрузки:  $UPLOADS"
