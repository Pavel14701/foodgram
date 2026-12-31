# ── Сборка: runtime-зависимости строго из uv.lock, кэш uv в BuildKit-кэше ──
FROM python:3.15-slim AS builder

# uv копируется готовым бинарником - pip в образ не устанавливается
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=/usr/local/bin/python3

WORKDIR /app

# Сначала только манифесты: слой кэшируется, пока зависимости не изменились.
# pyproject workspace-члена (tools/codegen) нужен uv'у для парсинга tool.uv.sources
COPY pyproject.toml uv.lock ./
COPY tools/codegen/pyproject.toml tools/codegen/pyproject.toml
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-dev

# Затем исходники и сборка самого проекта
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# ── Рантайм: чистый интерпретатор, без сборочных инструментов и dev-группы ──
FROM python:3.15-slim

RUN groupadd --system app && \
    useradd --system --gid app --home-dir /app --no-create-home app

COPY --from=builder /app /app

ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app

EXPOSE 8000

# Каталог статики админки (collectstatic в docker-compose пишет сюда;
# volume на этом пути должен принадлежать пользователю app)
RUN mkdir -p /app/staticfiles && chown app:app /app/staticfiles

# Продакшен-сервер (WSGI): manage.py runserver в образе не используется.
# --no-control-socket: gunicorn 27 по умолчанию держит unix-сокет управления
# в /app/.gunicorn - каталог принадлежит root, у пользователя app там нет
# прав (ERROR "Control server error" при каждом старте); интерфейс не используем.
CMD ["gunicorn", "foodgram.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "--access-logfile", "-", "--no-control-socket"]

USER app