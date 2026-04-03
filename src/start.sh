#!/bin/sh
set -e

echo "Running database migrations..."
alembic upgrade head

echo "Starting Task Notification Service..."
exec python -m main
