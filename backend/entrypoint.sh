#!/bin/sh
set -e

if [ -z "${FIELD_ENCRYPTION_KEY:-}" ]; then
  FIELD_ENCRYPTION_KEY="$(python -c 'from apps.common.crypto import ensure_dev_field_key; import sys; print(ensure_dev_field_key(sys.argv[1]))' /app/data/field_key)"
  export FIELD_ENCRYPTION_KEY
  echo "Generated dev FIELD_ENCRYPTION_KEY in /app/data/field_key"
fi

python manage.py migrate --noinput
python manage.py collectstatic --noinput >/dev/null

if [ "${SEED_DEMO:-false}" = "true" ]; then
  python manage.py seed_demo_store
fi

exec "$@"
