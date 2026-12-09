#!/bin/sh
set -eu

date_suffix="$(date -u +%Y%m%dT%H%M%SZ)"
destination="${CAMPUS_BACKUP_ROOT:?Set the backup directory}/${date_suffix}"
set -- "$destination"
if [ -n "${CAMPUS_MYSQL_BACKUP_OPTIONS:-}" ]; then
    set -- "$@" --mysql-options "$CAMPUS_MYSQL_BACKUP_OPTIONS"
fi
exec "${CAMPUS_BACKUP_PYTHON:?Set a Python environment}" backend/backup.py "$@"
