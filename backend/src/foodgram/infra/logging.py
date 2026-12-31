"""Конфигурация логирования - единая точка (structlog поверх stdlib).

dev (`DEBUG=1`) - цветной консольный вывод; прод - JSON-строки для
`docker logs`. Request-id попадает в каждую запись через
`merge_contextvars` (bind - в `api/request_log.py`); сторонние логгеры
(`django.request`, `django_redis.cache`) проходят через
`ProcessorFormatter` с тем же `foreign_pre_chain` и получают тот же
формат. Вызывается из `settings.py` до инициализации django-логгеров.
"""

import logging.config

import structlog


def configure_logging(*, debug: bool) -> None:
    """Настраивает structlog и stdlib-логгеры (dictConfig внутри)."""
    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)
    shared_processors: list[structlog.typing.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        timestamper,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    renderer: structlog.typing.Processor = (
        structlog.dev.ConsoleRenderer(colors=True)
        if debug
        else structlog.processors.JSONRenderer()
    )

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=not debug,
    )

    formatter_config = {
        "()": structlog.stdlib.ProcessorFormatter,
        "processors": [
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
        "foreign_pre_chain": shared_processors,
    }
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"structlog": formatter_config},
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "structlog",
                },
            },
            "root": {
                "handlers": ("console",),
                "level": "DEBUG" if debug else "INFO",
            },
            "loggers": {
                "django": {"level": "INFO"},
            },
        },
    )
