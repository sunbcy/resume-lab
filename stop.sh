#!/usr/bin/env bash
# ============================================================
# stop.sh — 停止 resume-lab 的后台服务
#
# 默认停止：后端 uvicorn(8000) + 前端 vite(5173)，并递归清理
#           uvicorn --reload 子进程、esbuild 子进程、孤儿进程。
# 不会触碰：Ollama 等系统或其他项目进程（除非显式 --ollama）。
#
# 用法：
#   ./stop.sh              停止前后端（先 TERM 优雅退出，超时后 KILL）
#   ./stop.sh --status     只查看相关进程，不停止
#   ./stop.sh --backend    只停后端
#   ./stop.sh --frontend   只停前端
#   ./stop.sh --force      直接 KILL，不等待优雅退出
#   ./stop.sh --ollama     额外停止本机 Ollama 服务（AI 分析将不可用）
#   ./stop.sh --help
#
# 可用环境变量覆盖端口：BACKEND_PORT / FRONTEND_PORT
# ============================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$ROOT/.logs"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
BACKEND_PID_FILE="$LOG_DIR/backend.pid"
FRONTEND_PID_FILE="$LOG_DIR/frontend.pid"

SELF_PID="$$"
PARENT_PID="$PPID"

ok()   { printf '[OK]   %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*"; }
err()  { printf '[ERR]  %s\n' "$*" >&2; }
info() { printf '       %s\n' "$*"; }

usage() {
  cat <<'EOF'
用法: ./stop.sh [选项]
  (无参数)     停止后端 + 前端
  --status     只列出相关进程，不停止
  --backend    只停后端
  --frontend   只停前端
  --force      跳过优雅退出，直接 KILL
  --ollama     额外停止本机 Ollama 服务
  -h, --help   显示帮助
EOF
}

MODE="all"
FORCE=0
STATUS_ONLY=0
WITH_OLLAMA=0
for arg in "$@"; do
  case "$arg" in
    --backend)  MODE="backend" ;;
    --frontend) MODE="frontend" ;;
    --status)   STATUS_ONLY=1 ;;
    -f|--force) FORCE=1 ;;
    --ollama)   WITH_OLLAMA=1 ;;
    -h|--help)  usage; exit 0 ;;
    *) err "未知参数: $arg"; usage; exit 1 ;;
  esac
done

# PID 集合用空格分隔的字符串保存（兼容 macOS 自带 bash 3.2，不用关联数组）
PIDS=" "
has_pid() { [[ "$PIDS" == *" $1 "* ]]; }
add_pid() {
  [[ "$1" =~ ^[0-9]+$ ]] || return 0
  # 绝不误杀脚本自身与其调用方 shell
  [[ "$1" == "$SELF_PID" || "$1" == "$PARENT_PID" ]] && return 0
  has_pid "$1" || PIDS="${PIDS}$1 "
}

add_from_pidfile() {
  local f="$1" p
  [[ -f "$f" ]] || return 0
  p="$(cat "$f" 2>/dev/null)"
  add_pid "$p"
}

add_from_port() {
  local p
  while IFS= read -r p; do add_pid "$p"; done \
    < <(lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null || true)
}

add_from_pattern() {
  local p
  while IFS= read -r p; do add_pid "$p"; done \
    < <(pgrep -f "$1" 2>/dev/null || true)
}

# 兜底：命令行含 "uvicorn app.main:app" 的进程，需校验 cwd 属于本项目 backend，
# 避免误杀其他项目里同名启动的服务。
add_uvicorn_checked() {
  local p cwd
  while IFS= read -r p; do
    [[ "$p" =~ ^[0-9]+$ ]] || continue
    cwd="$(lsof -a -p "$p" -d cwd -Fn 2>/dev/null | grep '^n' | head -1)"
    cwd="${cwd#n}"
    [[ "$cwd" == "$ROOT/backend"* ]] && add_pid "$p"
  done < <(pgrep -f "uvicorn app.main:app" 2>/dev/null || true)
}

# 递归收集所有后代进程（uvicorn --reload 子进程、esbuild 等）
expand_children() {
  local changed=1 pid ppid
  while [[ "$changed" -eq 1 ]]; do
    changed=0
    while read -r pid ppid; do
      pid="${pid// /}"
      ppid="${ppid// /}"
      if has_pid "$ppid" && ! has_pid "$pid"; then
        add_pid "$pid"
        changed=1
      fi
    done < <(ps -eo pid=,ppid= 2>/dev/null || true)
  done
}

if [[ "$MODE" == "all" || "$MODE" == "backend" ]]; then
  add_from_pidfile "$BACKEND_PID_FILE"
  add_from_port "$BACKEND_PORT"
  add_uvicorn_checked
fi

if [[ "$MODE" == "all" || "$MODE" == "frontend" ]]; then
  add_from_pidfile "$FRONTEND_PID_FILE"
  add_from_port "$FRONTEND_PORT"
  # 精确到本项目 node_modules，避免匹配到调用方 shell 的命令行
  add_from_pattern "$ROOT/frontend/node_modules"
fi

if [[ "$WITH_OLLAMA" -eq 1 ]]; then
  warn "将额外停止本机 Ollama 服务（AI 分析与模型服务将不可用）"
  add_from_pattern "/Applications/Ollama.app|ollama serve|/opt/homebrew/bin/ollama"
fi

expand_children

# 只保留仍然存活的 PID
ALIVE=()
for p in $PIDS; do
  kill -0 "$p" 2>/dev/null && ALIVE+=("$p")
done

if [[ "$STATUS_ONLY" -eq 1 ]]; then
  if [[ ${#ALIVE[@]} -eq 0 ]]; then
    ok "没有发现运行中的相关服务"
  else
    ok "发现 ${#ALIVE[@]} 个相关进程（仅查看，未停止）："
    for p in "${ALIVE[@]}"; do
      printf '  PID %-7s %s\n' "$p" "$(ps -p "$p" -o command= | cut -c1-120)"
    done
  fi
  exit 0
fi

if [[ ${#ALIVE[@]} -eq 0 ]]; then
  ok "没有需要停止的进程"
else
  info "待停止 PID: ${ALIVE[*]}"
  if [[ "$FORCE" -eq 0 ]]; then
    for p in "${ALIVE[@]}"; do kill -TERM "$p" 2>/dev/null || true; done
    for _ in 1 2 3 4 5 6 7 8 9 10; do
      still=0
      for p in "${ALIVE[@]}"; do kill -0 "$p" 2>/dev/null && still=1; done
      [[ "$still" -eq 0 ]] && break
      sleep 0.5
    done
  fi
  killed=0
  for p in "${ALIVE[@]}"; do
    if kill -0 "$p" 2>/dev/null; then
      kill -9 "$p" 2>/dev/null || true
      killed=$((killed + 1))
    fi
  done
  [[ "$killed" -gt 0 ]] && warn "已强制结束 $killed 个未自行退出的进程"
  ok "已停止 ${#ALIVE[@]} 个进程"
fi

# 清理 PID 文件
if [[ "$MODE" == "all" || "$MODE" == "backend" ]]; then
  rm -f "$BACKEND_PID_FILE"
fi
if [[ "$MODE" == "all" || "$MODE" == "frontend" ]]; then
  rm -f "$FRONTEND_PID_FILE"
fi

# 最终确认端口
for spec in "后端:$BACKEND_PORT" "前端:$FRONTEND_PORT"; do
  name="${spec%%:*}"
  port="${spec##*:}"
  if [[ ( "$MODE" == "all" ) || ( "$MODE" == "backend" && "$name" == "后端" ) || ( "$MODE" == "frontend" && "$name" == "前端" ) ]]; then
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
      warn "$name 端口 $port 仍被占用"
    else
      ok "$name 端口 $port 已释放"
    fi
  fi
done
