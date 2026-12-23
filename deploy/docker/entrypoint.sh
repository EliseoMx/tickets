#!/bin/sh
set -e
echo ">> Aplicando migraciones..."
python manage.py migrate --noinput
echo ">> Juntando archivos estáticos..."
python manage.py collectstatic --noinput --clear >/dev/null
echo ">> Arrancando Waitress en :8000"
# trusted-proxy: Nginx nos pasa la IP real del visitante (la usa django-axes para el bloqueo)
exec waitress-serve --host=0.0.0.0 --port=8000 --threads=8 \
  --trusted-proxy='*' --trusted-proxy-headers="x-forwarded-for x-forwarded-proto" \
  --clear-untrusted-proxy-headers config.wsgi:application
