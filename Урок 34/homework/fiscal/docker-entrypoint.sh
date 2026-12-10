#!/bin/bash
set -e

if [ "$1" = "gunicorn" ] || [ "$1" = "all" ]; then
    python manage.py migrate --noinput
fi

if [ "$1" != "all" ]; then
    exec "$@"
fi

celery -A config worker --beat --pool solo -l info -s /tmp/celerybeat-schedule &
gunicorn config.wsgi:application -c gunicorn.conf.py &

trap 'echo "Зупинка"' TERM INT
wait -n || true
kill $(jobs -p) || true
wait || true
exit 1
