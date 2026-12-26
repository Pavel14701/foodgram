"""Утилита управления Django (см. postman/clear_db.sh)."""

import os
import sys


def main() -> None:
    """Точка входа management-команд Django."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "foodgram.settings")
    # fail-fast: рабочие команды (в т.ч. migrate в compose) не стартуют
    # с заглушкой SECRET_KEY при DJANGO_DEBUG=0
    from foodgram.settings import DEBUG, SECRET_KEY, validate_secret_key

    validate_secret_key(debug=DEBUG, secret=SECRET_KEY)
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Не найден Django. Выполните `uv sync` в каталоге backend/.",
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
