#!/usr/bin/env bash
# Render runs this on every deploy (see render.yaml).
set -o errexit  # stop the deploy if any step fails

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
