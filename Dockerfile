# Imagen de la app Django del sistema de tickets
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Driver ODBC 18 de Microsoft (para hablar con SQL Server) + git (para la versión en el header)
RUN apt-get update && apt-get install -y --no-install-recommends curl gnupg ca-certificates git \
 && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft.gpg \
 && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/mssql.list \
 && apt-get update && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
 && apt-get purge -y curl gnupg && apt-get autoremove -y && rm -rf /var/lib/apt/lists/* \
 && git config --system --add safe.directory /app

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home --uid 1000 appuser \
 && mkdir -p /app/media /app/staticfiles && chown -R appuser /app/media /app/staticfiles \
 && chmod +x deploy/docker/entrypoint.sh
USER appuser

EXPOSE 8000
ENTRYPOINT ["deploy/docker/entrypoint.sh"]
