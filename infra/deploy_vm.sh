#!/bin/bash
# Выполняется на прод-сервере при деплое из CI
# (ssh ... 'bash -s' < infra/deploy_vm.sh). Обновляет код и перезапускает стек:
# миграции/collectstatic выполняются в command контейнера backend при старте.
set -e
PROJECT_DIR="${PROJECT_DIR:-/home/ubuntu/foodgram}"
cd "$HOME"
mkdir -p "$PROJECT_DIR"
tar xzf /tmp/deploy.tgz -C "$PROJECT_DIR"
rm -f /tmp/deploy.tgz
cd "$PROJECT_DIR/infra"
sudo docker compose -f docker-compose.production.yml pull
# Образ garage-bootstrap локальный (в GHCR не публикуется), на чистом
# сервере его нет. Собираем сразу после pull и до down: если сборка
# не удастся, работающий стек не будет остановлен.
sudo docker compose -f docker-compose.production.yml build garage-bootstrap
sudo docker compose -f docker-compose.production.yml down --remove-orphans
sudo docker compose -f docker-compose.production.yml up -d --no-build
sleep 20
# Скрипт приходит на stdin (ssh ... 'bash -s' < deploy_vm.sh): exec -T
# без перенаправления читает stdin и съедает остаток скрипта. Поэтому
# каждому exec закрываем stdin - < /dev/null.
sudo docker compose -f docker-compose.production.yml exec -T backend python manage.py migrate --noinput < /dev/null
sudo docker compose -f docker-compose.production.yml exec -T backend python manage.py collectstatic --noinput < /dev/null
sudo docker compose -f docker-compose.production.yml exec -T backend python manage.py seed_demo < /dev/null
sudo docker compose -f docker-compose.production.yml exec -T backend python manage.py seed_recipes < /dev/null
# AVIF-конвертация уже загруженных картинок (идемпотентно: задачи для
# не-.avif ключей; воркер celery-worker разбирает очередь)
sudo docker compose -f docker-compose.production.yml exec -T backend python manage.py enqueue_media_conversions < /dev/null
sudo docker image prune -f
sudo docker compose -f docker-compose.production.yml ps
curl -s -o /dev/null -w "gateway local: %{http_code}\n" http://127.0.0.1:8080/
