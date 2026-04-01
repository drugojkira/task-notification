FROM python:3.11-slim

WORKDIR /app

# Установка зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копирование кода
COPY alembic.ini .
COPY alembic ./alembic
COPY src ./src

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

EXPOSE 8001

# Делаем start.sh исполняемым
RUN chmod +x /app/src/start.sh

CMD ["/bin/sh", "-lc", "tr -d '\\r' < /app/src/start.sh | /bin/sh"]



