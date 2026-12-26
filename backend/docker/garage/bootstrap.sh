#!/usr/bin/env bash
# Идемпотентный bootstrap Garage: layout, ключ, бакет, website-доступ
# и автоматическая выдача ключей приложению.
#
# Креды записываются в ${CREDS_FILE:-/credentials.env} (volume, монтируемый
# из каталога compose). Секрет ключа Garage показывается только в момент
# создания, поэтому при отсутствии фрагмента ключ пересоздаётся (ротация) —
# оба compose подключают файл к сервисам backend через env_file.
#
# CLI говорит с демоном netapp-протоколом по rpc_secret/rpc_public_addr
# из смонтированного garage.toml; node key берётся из read-only монтирования
# тома метаданных garage. HTTP admin-API не используется: 3903 —
# это netapp, он рвёт чужой HTTP (Connection reset).
set -Eeuo pipefail

g() { /garage "$@"; }

CREDS_FILE=${CREDS_FILE:-/credentials.env}

until g status >/dev/null 2>&1; do
    echo "Ждём garage..."
    sleep 2
done

# Node id первого (и единственного) узла
NODE_ID="$(g status | awk '/^[0-9a-f]{16}/ {print $1; exit}')"
if [[ -z "$NODE_ID" ]]; then
    echo "Не удалось определить node id" >&2
    exit 1
fi

# Layout: роль зоны dc1 с капом 1 GiB (идемпотентно)
g layout assign "$NODE_ID" -z dc1 -c 1GiB
g layout apply --version 1 || true

# Ключ: создаётся при отсутствии
if ! g key info local-key >/dev/null 2>&1; then
    g key create local-key
fi

# Креды приложения: секрет не восстанавливается из существующего ключа,
# поэтому без фрагмента (или при утере файла) ключ пересоздаётся — это
# одновременно и штатная ротация: удалил файл, перезапустил bootstrap.
if [ ! -s "$CREDS_FILE" ] || ! grep -q "STORAGE_ACCESS_KEY" "$CREDS_FILE"; then
    echo "Выдаю ключи приложения: пересоздаю local-key..."
    g bucket deny --read --write foodgram --key local-key >/dev/null 2>&1 || true
    g key delete --yes local-key >/dev/null 2>&1 || true
    CREATE_OUT=$(g key create local-key 2>/dev/null)
    ACCESS="$(sed -n 's/^Key ID: //p' <<< "$CREATE_OUT")"
    SECRET="$(sed -n 's/^Secret key: //p' <<< "$CREATE_OUT")"
    if [[ -z "$ACCESS" || -z "$SECRET" ]]; then
        echo "Не удалось разобрать ключи из вывода key create" >&2
        exit 1
    fi
    printf 'STORAGE_ACCESS_KEY=%s\nSTORAGE_SECRET_KEY=%s\n' "$ACCESS" "$SECRET" \
        > "$CREDS_FILE"
    chmod 600 "$CREDS_FILE" 2>/dev/null || true
    echo "Ключи записаны в $CREDS_FILE."
fi

# Бакет и права ключа (идемпотентно; после возможного пересоздания ключа)
if ! g bucket info foodgram >/dev/null 2>&1; then
    g bucket create foodgram
fi
g bucket allow --read --write foodgram --key local-key

# Website-доступ (публичные GET через s3_web по Host: foodgram.web.garage)
g bucket website --allow foodgram || true

echo "Garage bootstrap завершён."
