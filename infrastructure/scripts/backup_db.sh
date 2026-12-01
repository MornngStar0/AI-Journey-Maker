#!/usr/bin/env bash
set -euo pipefail

TIMESTAMP=$(date -u +"%Y%m%dT%H%M%SZ")
BACKUP_DIR="${BACKUP_DIR:-./backups}"
mkdir -p "$BACKUP_DIR"

: "${DATABASE_URL:?DATABASE_URL must be set}"
OUT_FILE="$BACKUP_DIR/ajm_${TIMESTAMP}.dump"

echo "Backing up PostgreSQL database to $OUT_FILE..."
pg_dump "$DATABASE_URL" -Fc -f "$OUT_FILE"
echo "Backup completed: $OUT_FILE"
