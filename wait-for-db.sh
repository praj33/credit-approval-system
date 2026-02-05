#!/bin/sh
set -eu

HOST="${1:-db}"
PORT="${2:-5432}"
shift 2 || true

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 host port -- command"
  exit 1
fi

if [ "$1" = "--" ]; then
  shift 1
fi

echo "Waiting for PostgreSQL at ${HOST}:${PORT}..."
while ! nc -z "${HOST}" "${PORT}"; do
  sleep 1
done

echo "PostgreSQL is available."
exec "$@"