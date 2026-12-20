#!/bin/sh
# Daily SQLite backup (cron: 0 3 * * * /opt/multi_account_cloud_storage/deploy/backup.sh)
set -e
DIR=/opt/multi_account_cloud_storage
mkdir -p "$DIR/backups"
sqlite3 "$DIR/storage.db" ".backup '$DIR/backups/storage-$(date +%F).db'"
find "$DIR/backups" -name 'storage-*.db' -mtime +14 -delete
