"""Расписание еженедельного дайджеста: чистая логика без Django.

Числа приходят параметрами (настройки DIGEST_* читает сервис), время
передаётся готовым ("локальным" в settings.TIME_ZONE) - политика
проверяется unit-тестами без стенда. Окно выбора рецептов - 7 дней,
считаем от переданного момента.
"""

import datetime as dt
from dataclasses import dataclass

#: Окно дайджеста: рецепты моложе этого срока (дней)
WINDOW_DAYS = 7

#: Максимум рецептов в одном письме (остальные - счётчиком "и ещё N")
MAX_RECIPES = 12


@dataclass(frozen=True, slots=True)
class DigestSchedule:
    """Расписание дайджеста (из env DIGEST_*)."""

    enabled: bool
    #: День недели 0=понедельник ... 6=воскресенье
    weekday: int
    #: Час локального времени, когда проверяется окно
    hour: int


def is_due(schedule: DigestSchedule, now_local: dt.datetime) -> bool:
    """Наступило ли время дайджеста в данном локальном моменте.

    Проверка точного часа (а не ">=") - воркер вызывается каждые
    ~30 сек, часовой проход закрывается записью DigestRun, поэтому
    повторные проходы в течение того же часа идемпотентны.
    """
    return (
        schedule.enabled
        and now_local.weekday() == schedule.weekday
        and now_local.hour == schedule.hour
    )


def period_key(now_local: dt.datetime) -> str:
    """Ключ периода (идемпотентности): дата-анкер "YYYY-MM-DD"."""
    return f"{now_local:%Y-%m-%d}"


def window_start(now_local: dt.datetime) -> dt.datetime:
    """Начало окна выбора рецептов: ``now - WINDOW_DAYS`` суток."""
    return now_local - dt.timedelta(days=WINDOW_DAYS)
