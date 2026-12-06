#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ "$#" -lt 1 ]; then
  echo "Использование: bash scripts/verify_restore.sh backups/db_YYYY-MM-DD_HHMM.dump" >&2
  exit 2
fi

DUMP="$1"
if [ ! -s "$DUMP" ]; then
  echo "ОШИБКА: дамп не найден или пуст: $DUMP" >&2
  exit 1
fi

UPLOADS_ARCHIVE="${2:-$(dirname "$DUMP")/uploads_$(basename "$DUMP" .dump | sed 's/^db_//').tgz}"

DB_USER="$(docker compose exec -T db printenv POSTGRES_USER | tr -d '\r')"
DB_NAME="$(docker compose exec -T db printenv POSTGRES_DB | tr -d '\r')"
CHECK_DB="servicedesk_restore_check"

cleanup() {
  docker compose exec -T db dropdb --if-exists -U "$DB_USER" "$CHECK_DB" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "Создаю временную БД $CHECK_DB..."
docker compose exec -T db dropdb --if-exists -U "$DB_USER" "$CHECK_DB"
docker compose exec -T db createdb -U "$DB_USER" "$CHECK_DB"

echo "Восстанавливаю дамп во временную БД..."
docker compose exec -T db pg_restore -U "$DB_USER" -d "$CHECK_DB" --no-owner < "$DUMP"

query() {
  docker compose exec -T db psql -U "$DB_USER" -d "$1" -Atc "$2" | tr -d '\r'
}

SOURCE_ORDERS="$(query "$DB_NAME" "SELECT count(*) FROM repair_orders")"
SOURCE_PAYMENTS="$(query "$DB_NAME" "SELECT count(*) FROM payments")"
SOURCE_SUM="$(query "$DB_NAME" "SELECT COALESCE(sum(amount), 0) FROM payments")"

CHECK_ORDERS="$(query "$CHECK_DB" "SELECT count(*) FROM repair_orders")"
CHECK_PAYMENTS="$(query "$CHECK_DB" "SELECT count(*) FROM payments")"
CHECK_SUM="$(query "$CHECK_DB" "SELECT COALESCE(sum(amount), 0) FROM payments")"
BROKEN_PARTS="$(query "$CHECK_DB" "SELECT count(*) FROM parts p WHERE p.quantity_on_hand <> COALESCE((SELECT sum(sm.quantity_delta) FROM stock_movements sm WHERE sm.part_id = p.id), 0)")"
SOURCE_ATTACHMENTS="$(query "$DB_NAME" "SELECT count(*) FROM attachments")"
ARCHIVE_PHOTOS=0
FIRST_PHOTO=""
FIRST_PHOTO_BYTES=""

if [ -s "$UPLOADS_ARCHIVE" ]; then
  ARCHIVE_PHOTOS="$(tar -tzf "$UPLOADS_ARCHIVE" | grep -Eci '\.(jpg|jpeg|png|webp|gif)$' || true)"
  FIRST_PHOTO="$(query "$DB_NAME" "SELECT stored_name FROM attachments ORDER BY id LIMIT 1")"
  if [ -n "$FIRST_PHOTO" ]; then
    FIRST_PHOTO_BYTES="$(tar -xOzf "$UPLOADS_ARCHIVE" "./$FIRST_PHOTO" 2>/dev/null | head -c 8 | od -An -tx1 | tr -d ' \r\n')"
  fi
else
  UPLOADS_ARCHIVE="отсутствует"
fi

echo "Заявки:     $SOURCE_ORDERS / $CHECK_ORDERS"
echo "Платежи:    $SOURCE_PAYMENTS / $CHECK_PAYMENTS"
echo "Сумма:      $SOURCE_SUM / $CHECK_SUM"
echo "Остатки:    расхождений $BROKEN_PARTS"
echo "Фото:       записей $SOURCE_ATTACHMENTS, файлов $ARCHIVE_PHOTOS; $FIRST_PHOTO: ${FIRST_PHOTO_BYTES:-не найден}"

if [ "$SOURCE_ORDERS" != "$CHECK_ORDERS" ] || \
   [ "$SOURCE_PAYMENTS" != "$CHECK_PAYMENTS" ] || \
   [ "$SOURCE_SUM" != "$CHECK_SUM" ] || \
   [ "$BROKEN_PARTS" != "0" ] || \
   [ "$SOURCE_ATTACHMENTS" != "$ARCHIVE_PHOTOS" ] || \
   { [ "$SOURCE_ATTACHMENTS" != "0" ] && [ -z "$FIRST_PHOTO_BYTES" ]; }; then
  echo "ОШИБКА: восстановление не совпало с рабочей БД" >&2
  exit 1
fi

echo "RESTORE VERIFIED"
