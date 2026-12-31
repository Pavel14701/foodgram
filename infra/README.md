# infra

docker compose: nginx (SPA + прокси `/api/`, `/admin/` и статики на
backend), gunicorn backend, PostgreSQL, Redis, Garage (S3) +
storage-proxy, celery-worker (AVIF-конвертация картинок), mail-worker
(исходящая почта).

Два файла стека:

- `docker-compose.yml` - локальный стек (сборка из исходников) и
  основа для прод-варианта; поднимается так же, как корневой стек
  (`docker compose up -d --build` из каталога `infra/`), значения
  по умолчанию - для локальной демонстрации, демо-данные загружаются
  сами при старте backend;
- `docker-compose.production.yml` - прод-стек сервера: только образы
  из GHCR, порты на loopback, HTTPS завершает host nginx; свой
  обязательный `.env` живёт на сервере.

Хостовые порты меняются переменными (по умолчанию 80 и 3902):

```bash
FRONTEND_PORT=8088 STORAGE_PROXY_PORT=8089 docker compose up -d --build
```

Ключи S3 в `.env` не нужны: их выписывает `garage-bootstrap` в общий
volume `creds-share`, сервисы бэкенда читают файл при старте.

## AVIF-конвертация (celery-worker)

Загруженные картинки (аватары, обложки рецептов, image-блоки, элементы
галерей) бэкенд конвертирует в AVIF асинхронно: клиент PUT'ит оригинал
в Garage по presigned URL, после привязки ключа ставится задача
Celery; воркер (`celery-worker`, тот же образ, что backend) скачивает
оригинал, кодирует в AVIF (libavif внутри wheel'а Pillow) и заменяет
ключ в БД по compare-and-swap. URL объекта меняет расширение на
`.avif` через несколько секунд; оригинал удаляется с отсрочкой.
Поток: [docs/ARCHITECTURE.md §14](../docs/ARCHITECTURE.md).

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `CELERY_BROKER_URL` | `REDIS_URL` с db `/1` | Redis-брокер задач (кэш Django живёт в db `/0`) |
| `MEDIA_AVIF_MAX_EDGE` | `2400` | потолок длинной стороны картинки, px; больше - сжимается пропорционально, меньше - не увеличивается |
| `MEDIA_AVIF_QUALITY` | `60` | качество AVIF (1-100) |
| `MEDIA_AVIF_SPEED` | `6` | "скорость" кодировщика libavif (0-8; больше = быстрее и тяжелее файл) |
| `MEDIA_ORIGINAL_GRACE_SECONDS` | `600` | отсрочка удаления оригинала после замены ключа (сек) |

Существующие картинки (загруженные раньше этой обработки) догоняются
командой `python manage.py enqueue_media_conversions` - деплой-скрипт
вызывает её после сидов; повторный запуск безопасен (идемпотентность
обеспечивает сама задача). Здоровье воркера: `docker compose logs
celery-worker` (структурные логи `avif_converted` - ключ, модель,
размеры, секунды).

## Исходящая почта (mail-worker)

Сервис `mail-worker` (тот же образ, что и backend; без портов) циклично
забирает письма из transactional outbox
(`python manage.py send_outbox --loop --interval 30`) и отправляет их
через SMTP. Реквизиты - переменные `EMAIL_*` в `.env`
(плейсхолдеры - в `.env.example`; сами значения - секреты развёртывания,
в репозиторий не попадают):

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `EMAIL_HOST` | *(пусто)* | SMTP-хост; пусто - console-бэкенд (письма в лог `docker logs foodgram-mail-worker-1`) |
| `EMAIL_PORT` | `587` | порт SMTP |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | `true` / `false` | защита соединения (ровно одна включена) |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | *(пусто)* | реквизиты SMTP |
| `EMAIL_TIMEOUT` | `10` | таймаут SMTP-операций, сек |
| `EMAIL_FROM_ADDRESS` | `noreply@pavel-foodgram.duckdns.org` | адрес отправителя |
| `EMAIL_FROM_NAME` | `Foodgram` | имя отправителя |
| `EMAIL_SUBJECT_PREFIX` | *(пусто)* | префикс темы письма |
| `AUTH_EMAIL_ACTIVATION_REQUIRED` | `false` | `true` - вход запрещён до подтверждения email по ссылке из письма |
| `EMAIL_CONFIRM_TTL_MINUTES` | `4320` | TTL ссылки подтверждения email (72 ч) |
| `EMAIL_RESET_TTL_MINUTES` | `60` | TTL ссылки сброса пароля |
| `MAIL_OUTBOX_BATCH` | `50` | размер пачки воркера за один проход |
| `MAIL_OUTBOX_MAX_ATTEMPTS` | `5` | попытки отправки до статуса failed |
| `DIGEST_ENABLED` | `true` | еженедельный дайджест включён (`false` - не собирается) |
| `DIGEST_WEEKDAY` | `0` | день недели дайджеста: 0=понедельник ... 6=воскресенье |
| `DIGEST_HOUR` | `10` | час локального времени (`settings.TIME_ZONE`), когда воркер собирает дайджест |

Письмо не теряется: строка outbox создаётся в той же транзакции, что и
доменное изменение; неудачная отправка повторяется по бэкоффу
(1, 2, 4 ... 60 мин), после `MAIL_OUTBOX_MAX_ATTEMPTS` письмо получает
`status=failed`. Застрявшие письма - action "Повторить отправку" в
админке (Исходящие письма).

Воркер, помимо отправки очереди, каждую неделю (расписание `DIGEST_*` в
`TIME_ZONE`) собирает дайджест новых рецептов за 7 дней (максимум 12 в
письме; без новых рецептов письмо не ставится, период помечается в БД -
`DigestRun`). Проверить на проде вручную: `docker compose exec backend
python manage.py send_digest --force` (идемпотентность периода
сохраняется; отправка - той же очередью `send_outbox`). Транспорт
писем описан настройкой `MAILERS` (Django 6.1; env-переменные остались
`EMAIL_*`). Схема потока -
[docs/ARCHITECTURE.md §13](../docs/ARCHITECTURE.md).

## Админка и статика Django

В backend включена Django-админка (`/admin/`, staff-only). gunicorn
статические файлы не раздаёт, поэтому:

1. `collectstatic --noinput` включён в `command` сервиса backend в обоих
   compose-файлах: css/js админки собираются в volume `djstatic`
   (`STATIC_ROOT` = `/app/staticfiles`) при каждом старте;
2. `/static/` раздаёт шлюз из того же volume (location в nginx-конфиге
   образа frontend и в `gateway.prod.conf`), `/admin/` проксируется на
   backend (сервис с alias `web`);
3. реквизиты суперпользователя задаёт `bootstrap_admin` (включён в
   `command` backend локальных стеков): переменные
   `DJANGO_SUPERUSER_EMAIL`/`DJANGO_SUPERUSER_PASSWORD` из `.env`
   (плейсхолдеры - в `.env.example`, значения демо-стенда - в корневом
   README); без переменных команда пропускается.

В прод-стеке (`docker-compose.production.yml`) та же схема; если нужно
дополнительно закрыть `/admin/` внешним контуром - VPN или basic-auth
на host nginx: админка staff-only, но публичной поверхности лучше не
оставлять.
