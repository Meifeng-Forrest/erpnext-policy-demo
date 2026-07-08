#!/usr/bin/env bash
set -euo pipefail

CONTAINER="${CONTAINER:-frappe_docker_erpnext_demo-backend-1}"
SITE="${SITE:-frontend}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
BACKUP_DIR="${ROOT_DIR}/demo_release/backups"

DB_BACKUP="${BACKUP_DIR}/erpnext-demo-2026-07-08-database.sql.gz"
PUBLIC_FILES="${BACKUP_DIR}/erpnext-demo-2026-07-08-files.tar"
PRIVATE_FILES="${BACKUP_DIR}/erpnext-demo-2026-07-08-private-files.tar"
CONTAINER_BACKUP_DIR="/tmp/erpnext-policy-demo-restore"

for path in "${DB_BACKUP}" "${PUBLIC_FILES}" "${PRIVATE_FILES}"; do
	if [[ ! -f "${path}" ]]; then
		echo "Missing required backup file: ${path}" >&2
		exit 1
	fi
done

docker exec "${CONTAINER}" mkdir -p "${CONTAINER_BACKUP_DIR}"
docker cp "${DB_BACKUP}" "${CONTAINER}:${CONTAINER_BACKUP_DIR}/database.sql.gz"
docker cp "${PUBLIC_FILES}" "${CONTAINER}:${CONTAINER_BACKUP_DIR}/files.tar"
docker cp "${PRIVATE_FILES}" "${CONTAINER}:${CONTAINER_BACKUP_DIR}/private-files.tar"

docker exec "${CONTAINER}" bench --site "${SITE}" restore \
	"${CONTAINER_BACKUP_DIR}/database.sql.gz" \
	--with-public-files "${CONTAINER_BACKUP_DIR}/files.tar" \
	--with-private-files "${CONTAINER_BACKUP_DIR}/private-files.tar" \
	--force

docker exec "${CONTAINER}" bench --site "${SITE}" set-admin-password "${ADMIN_PASSWORD}"
docker exec "${CONTAINER}" bench --site "${SITE}" clear-cache

echo "Restore complete."
echo "Open: http://localhost:8080"
echo "Login: Administrator / ${ADMIN_PASSWORD}"
