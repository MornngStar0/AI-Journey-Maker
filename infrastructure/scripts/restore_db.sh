#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 <backup_file.dump>"
  exit 1
fi

DUMP_FILE="$1"
: "${DATABASE_URL:?DATABASE_URL must be set}"

echo "Restoring PostgreSQL database from $DUMP_FILE..."
pg_restore --clean --if-exists --no-owner -d "$DATABASE_URL" "$DUMP_FILE"
echo "Restore complete. Verify Alembic head:"
cd services/api && alembic current
