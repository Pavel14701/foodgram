#!/usr/bin/env bash
set -Eeuo pipefail
IFS=$'\n\t'

die() { local IFS=' '; printf 'Ошибка: %s\n' "$*" >&2; exit 1; }
log() { local IFS=' '; printf '%s\n' "$*"; }

on_error() {
    local code=$?
    printf 'Сбой (код %d). Прерывание.\n' "$code" >&2
    exit "$code"
}
trap on_error ERR
trap 'printf "Прервано пользователем.\n" >&2; exit 130' INT
trap 'printf "Прервано сигналом TERM.\n" >&2; exit 143' TERM

# Аргументы
DRY_RUN=0
REPO_ROOT_OVERRIDE=""
while (( $# )); do
    case "$1" in
        --dry-run) DRY_RUN=1 ;;
        --repo-root)
            REPO_ROOT_OVERRIDE="${2:-}"
            [[ -n "$REPO_ROOT_OVERRIDE" ]] || die "--repo-root требует путь"
            shift ;;
        -h|--help)
            printf 'Использование: %s [--dry-run] [--repo-root DIR]\n' "$0"
            exit 0 ;;
        *) die "Неизвестный аргумент: $1" ;;
    esac
    shift
done

# Пути (с фолбэком, если realpath отсутствует)
if command -v realpath >/dev/null 2>&1; then
    SCRIPT_PATH="$(realpath -- "${BASH_SOURCE[0]}")"
else
    # Портативный фолбэк: резолвит каталог, но не симлинк самого скрипта.
    SCRIPT_PATH="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)/$(basename -- "${BASH_SOURCE[0]}")"
fi
SCRIPT_DIR="$(dirname -- "${SCRIPT_PATH}")"

if [[ -n "${REPO_ROOT_OVERRIDE}" ]]; then
    REPO_ROOT="$(cd -- "${REPO_ROOT_OVERRIDE}" && pwd)"
else
    REPO_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
fi
[[ -d "${REPO_ROOT}" ]] || die "REPO_ROOT не существует: ${REPO_ROOT}"

# Поиск manage.py (со проверкой статуса find)
MANAGE_RAW="$(
    find "${REPO_ROOT}" \
        \( -name ".venv" -o -name "venv" -o -name "env" \
           -o -name "node_modules" -o -name ".git" \) -prune \
        -o -name "manage.py" -type f -print
)" || die "find завершился с ошибкой"

[[ -n "${MANAGE_RAW}" ]] || die "manage.py не найден в ${REPO_ROOT}"

mapfile -t MANAGE_FILES <<<"${MANAGE_RAW}"
if (( ${#MANAGE_FILES[@]} != 1 )); then
    printf 'Найдено manage.py (%d):\n' "${#MANAGE_FILES[@]}" >&2
    printf '  %s\n' "${MANAGE_FILES[@]}" >&2
    die "Ожидался ровно один manage.py"
fi

MANAGE_FILE="${MANAGE_FILES[0]}"
[[ -r "${MANAGE_FILE}" ]] || die "manage.py недоступен для чтения: ${MANAGE_FILE}"
cd -- "$(dirname -- "${MANAGE_FILE}")"

# Проверка окружения
command -v uv >/dev/null 2>&1 || die "uv не установлен или не в PATH"
BACKEND_ROOT="${REPO_ROOT}/backend"
[[ -f "${BACKEND_ROOT}/uv.lock" ]] || die "uv.lock не найден в ${BACKEND_ROOT}"

# --locked строже, чем --frozen: падает, если lock рассинхронизирован с pyproject.toml.
UV_LOCK_FLAG="--locked"

# Очистка
DRY_RUN="${DRY_RUN}" uv run --project "${BACKEND_ROOT}" "${UV_LOCK_FLAG}" \
    python manage.py shell <<'PY'
import os
from django.contrib.auth import get_user_model

TEST_USERNAMES = (
    "vasya.ivanov",
    "second-user",
    "third-user-username",
    "NoEmail",
    "NoFirstName",
    "NoLastName",
    "NoPassword",
    "TooLongEmail",
    "the-username-that-is-150-characters-long-and-should-not-pass-validation-if-the-serializer-is-configured-correctly-otherwise-the-current-test-will-fail-",
    "TooLongFirstName",
    "TooLongLastName",
    "InvalidU$ername",
    "EmailInUse",
)

User = get_user_model()
qs = User.objects.filter(username__in=TEST_USERNAMES)

if os.environ.get("DRY_RUN") == "1":
    print(f"DRY-RUN: найдено пользователей к удалению: {qs.count()}")
    for name in qs.values_list("username", flat=True):
        print(f"  - {name}")
else:
    # delete() возвращает число строк включая каскады (рецепты, теги,
    # подписки, корзина и т.п.) — цифры с count() несопоставимы.
    deleted_rows, _ = qs.delete()
    print(f"База данных очищена (удалено строк включая каскады: {deleted_rows}).")
PY

log "Готово."