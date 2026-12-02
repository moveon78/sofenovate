#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$PROJECT_ROOT/.runtime/dev-server.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "未找到本项目的启动记录，无需停止。"
  exit 0
fi

ROOT_PID="$(cat "$PID_FILE")"
if kill -0 "$ROOT_PID" >/dev/null 2>&1; then
  pkill -TERM -P "$ROOT_PID" 2>/dev/null || true
  kill -TERM "$ROOT_PID" 2>/dev/null || true
fi
rm -f "$PID_FILE"
echo "已停止本项目启动的前后端服务。"
