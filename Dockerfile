FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp

WORKDIR /app

COPY requirements.txt requirements-production.txt ./
RUN pip install --no-cache-dir -r requirements-production.txt

COPY . .

# Hodnoty platí jen pro tento krok; v hotovém obrazu žádný klíč není.
# Práva se srovnávají proto, že UID běžícího procesu se volí až v .env.
RUN STEMMA_ENV=production \
    STEMMA_SECRET_KEY=jen-pro-sestaveni-obrazu-nikdy-pro-beh-aplikace-0123456789 \
    STEMMA_ALLOWED_HOSTS=localhost \
    STEMMA_DATA_DIR=/tmp/sestaveni \
    python manage.py collectstatic --noinput \
    && chmod -R a+rX /app

ARG STEMMA_COMMIT=""
ENV STEMMA_COMMIT=${STEMMA_COMMIT}

USER 1000:1000
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application"]
