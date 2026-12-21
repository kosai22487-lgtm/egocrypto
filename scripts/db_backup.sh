#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-$HOME/egocrypto_backups/db_snapshots}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"

if [ -n "${DATABASE_URL:-}" ]; then
  echo "[backup] Dumping PostgreSQL (Neon)..."
  pg_dump "$DATABASE_URL" --no-owner --no-acl -F p -f "$BACKUP_DIR/neon_${STAMP}.sql"
  gzip -f "$BACKUP_DIR/neon_${STAMP}.sql"
  echo "[backup] Saved $BACKUP_DIR/neon_${STAMP}.sql.gz"
else
  echo "[backup] DATABASE_URL not set; skipping pg_dump"
fi

for f in instance/*.db *.db; do
  if [ -f "$f" ]; then
    cp "$f" "$BACKUP_DIR/$(basename "$f")_${STAMP}.bak"
    echo "[backup] Saved SQLite copy: $BACKUP_DIR/$(basename "$f")_${STAMP}.bak"
  fi
done

# Keep latest 14 snapshots to save disk space
ls -1t "$BACKUP_DIR"/neon_*.sql.gz 2>/dev/null | tail -n +15 | xargs -r rm -f
