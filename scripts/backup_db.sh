#!/usr/bin/env bash
set -euo pipefail

if [ -f .env ]; then
  while IFS='=' read -r key val; do
    case "$key" in
      POSTGRES_USER|POSTGRES_DB)
        val="${val%$'\r'}"
        val="${val#\"}"; val="${val%\"}"
        val="${val#\'}"; val="${val%\'}"
        if [ -z "${!key:-}" ]; then
          export "$key=$val"
        fi
        ;;
    esac
  done < .env
fi

mkdir -p backups
TIMESTAMP="$(date +%Y%m%d_%H%M%S)_$$"
DB_USER="${POSTGRES_USER:-taskuser}"
DB_NAME="${POSTGRES_DB:-taskplanner}"
if [[ ! "$DB_USER" =~ ^[A-Za-z_][A-Za-z0-9_-]{0,62}$ ]]; then
  echo "Invalid POSTGRES_USER identifier: $DB_USER" >&2
  exit 1
fi
if [[ ! "$DB_NAME" =~ ^[A-Za-z_][A-Za-z0-9_-]{0,62}$ ]]; then
  echo "Invalid POSTGRES_DB identifier: $DB_NAME" >&2
  exit 1
fi
OUT_FILE="backups/${DB_NAME}_${TIMESTAMP}.sql"
TMP_FILE="$(mktemp "${OUT_FILE}.tmp.XXXXXX")"

cleanup() {
  rm -f "$TMP_FILE"
}
trap cleanup EXIT

docker compose exec -T db pg_dump --clean --if-exists -U "$DB_USER" -d "$DB_NAME" > "$TMP_FILE"
mv "$TMP_FILE" "$OUT_FILE"
echo "Backup saved to $OUT_FILE"
