#!/usr/bin/env bash
set -euo pipefail

if [ -z "${DATABASE_URL:-}" ]; then
  echo "ERROR: Set DATABASE_URL first (e.g. export DATABASE_URL='postgresql://...')"
  exit 1
fi

BACKUP_DIR="${BACKUP_DIR:-$HOME/egocrypto_backups/db_snapshots}"
TARGET="${1:-$(ls -1t "$BACKUP_DIR"/neon_*.sql.gz 2>/dev/null | head -n 1 || true)}"

if [ -z "$TARGET" ] || [ ! -f "$TARGET" ]; then
  echo "ERROR: No snapshot file found in $BACKUP_DIR"
  exit 1
fi

echo "[restore] Restoring from $TARGET ..."
if [[ "$TARGET" == *.gz ]]; then
  gunzip -c "$TARGET" | psql "$DATABASE_URL" -v ON_ERROR_STOP=1
else
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$TARGET"
fi
echo "[restore] Done."
