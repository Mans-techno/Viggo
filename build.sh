#!/usr/bin/env bash
# Сборка на Render: зависимости, статика, миграции базы
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
