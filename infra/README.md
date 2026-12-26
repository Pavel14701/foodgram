# infra

Прод-стек docker compose: nginx (SPA + прокси `/api/`), gunicorn backend,
PostgreSQL, Redis, Garage (S3) + storage-proxy. Запуск — см. корневой README.

## Админка и статика Django

В backend включена Django-админка (`/admin/`, staff-only). gunicorn статические
файлы не раздаёт, поэтому для prod-доступа к админке нужно:

1. `docker compose exec backend python manage.py collectstatic --noinput` —
   собирает css/js админки в `STATIC_ROOT` (`/app/staticfiles`). Каталог живёт
   в файловой системе контейнера: после обновления образа повторить
   (в прод-стеке это уже сделано: команда включена в `command` сервиса
   `backend` в `docker-compose.production.yml`).
2. Раздать `/static/` на шлюзе: в nginx-конфиг образа frontend добавить
   `location /static/ { alias /app/staticfiles/; }` и смонтировать каталог
   (или отдавать через отдельный сервис-раздачу).
3. Закрыть `/admin/` внешним контуром: VPN или basic-auth на шлюзе —
   админка staff-only, но публичная поверхность лишней быть не должно.

До шагов 1–2 HTML админки отдаётся, а её css/js возвращают 404 — осознанное
решение: API бесстатичен, `django.contrib.staticfiles` в проде инертен
(активен только `runserver` при `DEBUG=1`).
