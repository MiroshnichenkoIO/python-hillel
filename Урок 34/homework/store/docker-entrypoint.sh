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

stop=0
trap 'stop=1' TERM INT
wait -n || true
kill $(jobs -p) 2>/dev/null || true
wait || true
[ "$stop" = 1 ] && exit 0
exit 1
