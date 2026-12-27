"""Контрактная проверка API по живой OpenAPI-схеме через schemathesis.

Схему отдаёт сам бэкенд: DMR рендерит контракт на
``/api/docs/openapi.json/`` (тот же контракт, что потребляет codegen).
Скрипт загружает её с запущенного сервера и прогоняет все операции,
проверяя ответы на соответствие контракту.

Политика проверки (единая проверка ``contract_response_schema``):
- провал при 5xx (делегирование ``not_a_server_error``);
- провал при статусе вне документированных
  (делегирование ``status_code_conformance``);
- провал при теле ответа вне контракта
  (делегирование ``response_schema_conformance``);
- ожидаемый шум подавляется и только считается:
  1) 401 на защищённых эндпоинтах - скрипт ходит без токена,
     а мусорный заголовок Authorization даёт 401 даже там,
     где токен необязателен;
  2) Django-фолбэк 404 - HTML-страница вместо ErrorModel для путей,
     которые не сматчил URL-резолвер (``<int:...>`` не принимает
     нецелочисленные и отрицательные значения; известное допущение
     контракта).

Запуск (против уже поднятого сервера):

    python -m scripts.schema_check

Переменные окружения:
    SCHEMA_CHECK_BASE_URL - базовый URL API
        (по умолчанию ``http://127.0.0.1:8000``);
    SCHEMA_CHECK_MAX_TIME - лимит времени в секундах
        (по умолчанию 90).

Код возврата: 0 - без провалов и ошибок движка, 1 - иначе.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from typing import Any

import schemathesis
from schemathesis.checks import (
    CheckContext,
    not_a_server_error,
    response_schema_conformance,
    status_code_conformance,
)
from schemathesis.config import SchemathesisConfig
from schemathesis.core.failures import Failure
from schemathesis.core.transport import Response
from schemathesis.engine import Status, StopReason, events
from schemathesis.engine.recorder import ScenarioRecorder
from schemathesis.generation.case import Case
from schemathesis.schemas import APIOperation

# Строгая параметризация дженериков schemathesis для mypy strict.
ApiOperation = APIOperation[Any, Any, Any, Any]
CaseOf = Case[ApiOperation]

BASE_URL_ENV = "SCHEMA_CHECK_BASE_URL"
MAX_TIME_ENV = "SCHEMA_CHECK_MAX_TIME"
DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_MAX_TIME = 90
SCHEMA_PATH = "/api/docs/openapi.json/"
MAX_FAILURES = 10
WAIT_FOR_SCHEMA = 30.0
REQUEST_TIMEOUT = 10.0
JSON_CONTENT_TYPE = "application/json"
UNAUTHORIZED_STATUS = 401
NOT_FOUND_STATUS = 404
# Причины остановки, не считающиеся сбоем прогона.
ACCEPTED_STOP_REASONS = frozenset({StopReason.COMPLETED, StopReason.MAX_TIME})


@dataclass(slots=True)
class Suppression:
    """Счётчики подавленного ожидаемого шума.

    Проверки могут вызываться повторно при шринке Hypothesis, поэтому
    счётчики - оценка объёма шума, а не точное число запросов.
    """

    auth_401: int = 0
    fallback_404: int = 0


SUPPRESSED = Suppression()


@schemathesis.check
def contract_response_schema(
    ctx: CheckContext,
    response: Response,
    case: CaseOf,
) -> bool | None:
    """Проверки контракта с подавлением ожидаемого шума.

    Обёртка над тремя встроенными проверками: сначала отсеивается
    известный шум, затем ответ проверяется штатным образом.
    """
    if response.status_code == UNAUTHORIZED_STATUS:
        SUPPRESSED.auth_401 += 1
        return None
    if _is_fallback_404(response):
        SUPPRESSED.fallback_404 += 1
        return None
    not_a_server_error(ctx, response, case)
    status_code_conformance(ctx, response, case)
    return response_schema_conformance(ctx, response, case)


def _is_fallback_404(response: Response) -> bool:
    """Django-фолбэк 404: HTML-страница вместо ErrorModel."""
    if response.status_code != NOT_FOUND_STATUS:
        return False
    content_type = response.headers.get("content-type", "")
    return JSON_CONTENT_TYPE not in content_type


def _build_config(base_url: str, max_time: int) -> SchemathesisConfig:
    """Собирает конфиг schemathesis: набор проверок, фазы, лимит времени."""
    return SchemathesisConfig.from_dict(
        {
            "base-url": base_url,
            "max-time": max_time,
            "max-failures": MAX_FAILURES,
            "wait-for-schema": WAIT_FOR_SCHEMA,
            # Дев-сервер под параллельной нагрузкой отвечает дольше
            # секунды - таймаут транспорта не должен ронять прогон.
            "request-timeout": REQUEST_TIMEOUT,
            "checks": {
                # Включаем только единую обёртку над встроенными
                # проверками; остальной стандартный набор выключен.
                "enabled": False,
                "contract_response_schema": {"enabled": True},
            },
            "phases": {
                "examples": {"enabled": True},
                "coverage": {"enabled": True},
                "fuzzing": {"enabled": True},
                # Статических link'ов в контракте нет.
                "stateful": {"enabled": False},
            },
        },
    )


def _load_schema(base_url: str, max_time: int) -> schemathesis.BaseSchema:
    """Загружает живую OpenAPI-схему с сервера."""
    schema_url = base_url.rstrip("/") + SCHEMA_PATH
    return schemathesis.openapi.from_url(
        schema_url,
        config=_build_config(base_url, max_time),
        timeout=WAIT_FOR_SCHEMA,
        wait_for_schema=WAIT_FOR_SCHEMA,
    )


@dataclass(slots=True)
class RecordedFailure:
    """Провал проверки с curl-примером запроса-воспроизведения."""

    failure: Failure
    sample: str


@dataclass(slots=True)
class RunStats:
    """Накопленная статистика прогона."""

    scenarios: int = 0
    requests: int = 0
    checks_passed: int = 0
    checks_failed: int = 0
    failures: list[RecordedFailure] = field(default_factory=list)


def _count_checks(recorder: ScenarioRecorder, stats: RunStats) -> None:
    """Считает исходы всех проверок сценария и копит провалы."""
    for nodes in recorder.checks.values():
        for node in nodes:
            if node.status == Status.SUCCESS:
                stats.checks_passed += 1
            elif node.status == Status.FAILURE:
                stats.checks_failed += 1
                if node.failure_info is not None:
                    stats.failures.append(
                        RecordedFailure(
                            failure=node.failure_info.failure,
                            sample=node.failure_info.code_sample,
                        ),
                    )


def _print_scenario(event: events.ScenarioFinished) -> None:
    """Печатает одну строку по сценарию для логов CI."""
    phase = event.phase.value
    label = event.recorder.label
    print(f"  [{phase}] {label}: {event.status.value}", flush=True)
    if event.skip_reason:
        print(f"    пропущено: {event.skip_reason}", flush=True)


def _print_failures(stats: RunStats) -> None:
    """Печатает список провалов с операцией и сообщением."""
    print(f"Провалов: {len(stats.failures)}", flush=True)
    for recorded in stats.failures:
        failure = recorded.failure
        print(f"  - {failure.operation}: {failure.title}", flush=True)
        print(f"    {failure.message}", flush=True)
        if recorded.sample:
            print(f"    воспроизведение: {recorded.sample}", flush=True)


def _dedup_failures(stats: RunStats) -> None:
    """Убирает дубли провалов (шринк Hypothesis повторяет запись)."""
    unique: dict[tuple[str, str, str], RecordedFailure] = {}
    for recorded in stats.failures:
        failure = recorded.failure
        key = (str(failure.operation), failure.title, failure.message)
        unique.setdefault(key, recorded)
    stats.failures = list(unique.values())


def _report(stats: RunStats, stop_reason: StopReason | None) -> int:
    """Печатает итог и возвращает код возврата."""
    suppressed = SUPPRESSED
    print(
        f"\nИтог: сценариев {stats.scenarios}, запросов {stats.requests}, "
        f"проверок пройдено {stats.checks_passed}, "
        f"провалено {stats.checks_failed}, подавлено: "
        f"401={suppressed.auth_401}, "
        f"django-404={suppressed.fallback_404}",
        flush=True,
    )
    if stats.failures:
        _print_failures(stats)
    else:
        print("Провалов нет", flush=True)
    if stop_reason is not None and stop_reason not in ACCEPTED_STOP_REASONS:
        reason = stop_reason.value
        print(f"Движок остановился раньше времени: {reason}", flush=True)
        return 1
    if stats.scenarios == 0 or stats.requests == 0:
        print(
            "Ни одного запроса не проверено — сервер или схема недоступны",
            flush=True,
        )
        return 1
    return 1 if stats.failures else 0


def main() -> int:
    """Точка входа: прогон проверок и код возврата."""
    base_url = os.environ.get(BASE_URL_ENV, DEFAULT_BASE_URL)
    max_time = int(os.environ.get(MAX_TIME_ENV, str(DEFAULT_MAX_TIME)))
    schema = _load_schema(base_url, max_time)
    stats = RunStats()
    stop_reason: StopReason | None = None
    for event in schemathesis.engine.from_schema(schema).execute():
        if isinstance(event, events.ScenarioFinished):
            stats.scenarios += 1
            stats.requests += len(event.recorder.interactions)
            _count_checks(event.recorder, stats)
            _print_scenario(event)
        elif isinstance(event, events.NonFatalError):
            title = event.info.title
            message = event.info.message
            print(f"  [warn] {title}: {message}", flush=True)
        elif isinstance(event, events.FatalError):
            print(f"  [fatal] {event.exception}", flush=True)
            return 1
        elif isinstance(event, events.EngineFinished):
            # after-run-провалы class-based проверок; их не было -
            # все проверки функции, но на всякий случай копим и их.
            stats.failures.extend(
                RecordedFailure(failure=failure, sample="")
                for failure in event.failures
            )
            stop_reason = event.stop_reason
    _dedup_failures(stats)
    return _report(stats, stop_reason)


if __name__ == "__main__":
    sys.exit(main())
