FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=core1.settings_prod

WORKDIR /app

COPY --from=deploy requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=deploy settings_prod.py core1/settings_prod.py

RUN useradd --create-home app \
    && mkdir -p /app/staticfiles \
    && chown -R app /app
USER app

EXPOSE 8000
CMD ["gunicorn", "core1.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
