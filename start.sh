#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME_DIR="$PROJECT_ROOT/.runtime"
PID_FILE="$RUNTIME_DIR/dev-server.pid"
INSTALL=false

if [[ "${1:-}" == "--install" ]]; then
  INSTALL=true
fi

if command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON=python
else
  echo "未找到 Python 3.10+，请先安装 Python。" >&2
  exit 1
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "未找到 npm，请先安装 Node.js 18+。" >&2
  exit 1
fi

port_open() {
  "$PYTHON" - "$1" <<'PY'
import socket
import sys

sock = socket.socket()
sock.settimeout(0.2)
try:
    sock.connect(("127.0.0.1", int(sys.argv[1])))
    raise SystemExit(0)
except OSError:
    raise SystemExit(1)
finally:
    sock.close()
PY
}

backend_running=false
frontend_running=false
port_open 8000 && backend_running=true || true
port_open 5173 && frontend_running=true || true
if [[ "$backend_running" == true && "$frontend_running" == true ]]; then
  echo "项目已在运行：http://127.0.0.1:5173"
  exit 0
fi
if [[ "$backend_running" == true || "$frontend_running" == true ]]; then
  echo "检测到 8000 或 5173 端口已被占用，请先确认已有服务或运行 ./stop.sh。" >&2
  exit 1
fi

cd "$PROJECT_ROOT"
if [[ ! -f "$PROJECT_ROOT/backend/.env" ]]; then
  cp "$PROJECT_ROOT/backend/.env.example" "$PROJECT_ROOT/backend/.env"
  echo "已创建 backend/.env；未填写 AI 密钥时，本地题库等基础功能仍可使用。"
fi

if [[ "$INSTALL" == true || ! -d "$PROJECT_ROOT/node_modules/concurrently" ]]; then
  npm install
fi
if [[ "$INSTALL" == true || ! -d "$PROJECT_ROOT/frontend/node_modules" ]]; then
  npm --prefix frontend install
fi
if ! "$PYTHON" -c 'import fastapi, sqlalchemy, uvicorn, dotenv' >/dev/null 2>&1; then
  "$PYTHON" -m pip install -r "$PROJECT_ROOT/backend/requirements.txt"
fi

mkdir -p "$RUNTIME_DIR"
nohup npm run dev > "$RUNTIME_DIR/dev-server.log" 2>&1 &
echo $! > "$PID_FILE"

for _ in $(seq 1 30); do
  if port_open 8000 && port_open 5173; then
    echo "启动完成：前端 http://127.0.0.1:5173，接口文档 http://127.0.0.1:8000/docs"
    command -v xdg-open >/dev/null 2>&1 && xdg-open http://127.0.0.1:5173 >/dev/null 2>&1 || true
    exit 0
  fi
  sleep 1
done

echo "服务未在 30 秒内就绪，请查看 $RUNTIME_DIR/dev-server.log" >&2
exit 1
