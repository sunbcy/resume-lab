#!/usr/bin/env bash
#
# Resume Generator 项目统一运行脚本
#
# 用法：
#   ./run.sh setup      安装前后端依赖（首次执行）
#   ./run.sh dev        同时启动后端(8000) + 前端(5173)
#   ./run.sh backend    只启动后端
#   ./run.sh frontend   只启动前端
#   ./run.sh build      前端类型检查 + 生产构建
#   ./run.sh stop       停止所有通过本脚本启动的服务
#   ./run.sh status     查看服务运行状态
#   ./run.sh restart    重启所有服务
#   ./run.sh logs       实时查看日志（Ctrl+C 退出）
#   ./run.sh monitor    实时观测后台数据看板（Ctrl+C 退出）
#   ./run.sh metrics    实时查看指标流水日志（Ctrl+C 退出）
#   ./run.sh dev --monitor  启动服务并立即进入实时观测看板
#   ./run.sh clean      清理 venv / node_modules / dist / 日志
#
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
LOG_DIR="$ROOT_DIR/.logs"
VENV_DIR="$BACKEND_DIR/.venv"

BACKEND_PORT=8000
FRONTEND_PORT=5173

BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"
BACKEND_PID="$LOG_DIR/backend.pid"
FRONTEND_PID="$LOG_DIR/frontend.pid"
METRICS_LOG="$LOG_DIR/metrics.log"
MONITOR_PID="$LOG_DIR/monitor.pid"

# ---------- 基础工具 ----------
if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_RED=$'\033[31m'; C_GREEN=$'\033[32m'
  C_YELLOW=$'\033[33m'; C_CYAN=$'\033[36m'; C_BOLD=$'\033[1m'
else
  C_RESET=''; C_RED=''; C_GREEN=''; C_YELLOW=''; C_CYAN=''; C_BOLD=''
fi

log()  { printf '%s[INFO]%s %s\n'    "$C_CYAN"   "$C_RESET" "$*"; }
ok()   { printf '%s[OK]%s   %s\n'    "$C_GREEN"  "$C_RESET" "$*"; }
warn() { printf '%s[WARN]%s %s\n'    "$C_YELLOW" "$C_RESET" "$*"; }
err()  { printf '%s[ERR]%s  %s\n'    "$C_RED"    "$C_RESET" "$*" >&2; }
title(){ printf '\n%s==> %s%s\n'     "$C_BOLD"   "$*"       "$C_RESET"; }

port_in_use() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

pid_alive() { [[ -f "$1" ]] && kill -0 "$(cat "$1")" 2>/dev/null; }

stop_one() {
  local name="$1" pidfile="$2" port="$3"
  if pid_alive "$pidfile"; then
    kill "$(cat "$pidfile")" 2>/dev/null || true
    sleep 1
    kill -9 "$(cat "$pidfile")" 2>/dev/null || true
  fi
  rm -f "$pidfile"
  # 兜底：按端口清理遗留进程
  local pids
  pids="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null || true)"
  if [[ -n "$pids" ]]; then
    warn "$name 端口 $port 仍被占用，尝试清理 PID: $(echo "$pids" | tr '\n' ' ')"
    echo "$pids" | xargs kill -9 2>/dev/null || true
  fi
  ok "$name 已停止"
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || { err "缺少命令：$1，请先安装后重试"; exit 1; }
}

ensure_log_dir() { mkdir -p "$LOG_DIR"; }

# 把 backend/.env 的 FREE_MODE 同步给前端（Vite 构建读 process.env）
sync_free_mode() {
  local v="${FREE_MODE:-}"
  if [[ -z "$v" && -f "$BACKEND_DIR/.env" ]]; then
    v="$(grep -E '^[[:space:]]*FREE_MODE[[:space:]]*=' "$BACKEND_DIR/.env" \
      | head -1 | cut -d= -f2- | tr -d '[:space:]')"
  fi
  case "$v" in
    1|true|TRUE|True|yes|YES|Yes)
      export FREE_MODE=true VITE_FREE_MODE=true
      ;;
    *)
      unset FREE_MODE VITE_FREE_MODE
      ;;
  esac
}

# 管理令牌：优先环境变量 ADMIN_TOKEN，其次读取 backend/.env
read_admin_token() {
  local token="${ADMIN_TOKEN:-}"
  if [[ -z "$token" && -f "$BACKEND_DIR/.env" ]]; then
    token="$(grep -E '^[[:space:]]*ADMIN_TOKEN[[:space:]]*=' "$BACKEND_DIR/.env" \
      | head -1 | cut -d= -f2- \
      | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' \
            -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'\$//")"
  fi
  printf '%s' "$token"
}

# ---------- 依赖安装 ----------
setup_backend() {
  title "安装后端依赖 (FastAPI)"
  require_cmd python3
  if [[ ! -d "$VENV_DIR" ]]; then
    log "创建虚拟环境 $VENV_DIR"
    python3 -m venv "$VENV_DIR"
  fi
  # shellcheck disable=SC1091
  source "$VENV_DIR/bin/activate"
  log "pip 安装 requirements.txt"
  python -m pip install --upgrade pip -q
  pip install -r "$BACKEND_DIR/requirements.txt"
  ok "后端依赖安装完成"
}

setup_frontend() {
  title "安装前端依赖 (Vue3 + Vite)"
  if ! command -v yarn >/dev/null 2>&1; then
    err "未找到 yarn，请先执行: npm i -g yarn"
    exit 1
  fi
  cd "$FRONTEND_DIR"
  # 避免 NODE_ENV=production 导致跳过 devDependencies
  log "yarn install（强制 NODE_ENV=development）"
  NODE_ENV=development yarn install --frozen-lockfile
  ok "前端依赖安装完成"
}

cmd_setup() {
  setup_backend
  setup_frontend
  ok "全部依赖安装完成，接下来执行: ./run.sh dev"
}

# ---------- 启动 ----------
start_backend() {
  title "启动后端 http://127.0.0.1:$BACKEND_PORT"
  if port_in_use "$BACKEND_PORT"; then
    warn "端口 $BACKEND_PORT 已被占用，跳过启动（可先执行 ./run.sh stop）"
    return 0
  fi
  [[ -d "$VENV_DIR" ]] || setup_backend
  # shellcheck disable=SC1091
  source "$VENV_DIR/bin/activate"
  cd "$BACKEND_DIR"
  nohup python -m uvicorn app.main:app --reload --host 127.0.0.1 --port "$BACKEND_PORT" \
    >"$BACKEND_LOG" 2>&1 &
  echo $! >"$BACKEND_PID"

  for _ in {1..30}; do
    if curl -fsS --noproxy '*' "http://127.0.0.1:$BACKEND_PORT/api/health" >/dev/null 2>&1; then
      ok "后端已就绪  http://127.0.0.1:$BACKEND_PORT  (PID $(cat "$BACKEND_PID"))"
      return 0
    fi
    sleep 1
  done
  err "后端启动超时，请查看日志: $BACKEND_LOG"
  tail -n 20 "$BACKEND_LOG" || true
  return 1
}

start_frontend() {
  title "启动前端 http://localhost:$FRONTEND_PORT"
  if port_in_use "$FRONTEND_PORT"; then
    warn "端口 $FRONTEND_PORT 已被占用，跳过启动（可先执行 ./run.sh stop）"
    return 0
  fi
  if [[ ! -x "$FRONTEND_DIR/node_modules/.bin/vite" ]]; then
    warn "未检测到 vite（devDependencies 可能缺失），重新安装前端依赖"
    setup_frontend
  fi
  cd "$FRONTEND_DIR"
  NODE_ENV=development nohup yarn dev >"$FRONTEND_LOG" 2>&1 &
  echo $! >"$FRONTEND_PID"

  for _ in {1..30}; do
    if curl -fsS --noproxy '*' "http://localhost:$FRONTEND_PORT" >/dev/null 2>&1; then
      ok "前端已就绪  http://localhost:$FRONTEND_PORT  (PID $(cat "$FRONTEND_PID"))"
      return 0
    fi
    sleep 1
  done
  err "前端启动超时，请查看日志: $FRONTEND_LOG"
  tail -n 20 "$FRONTEND_LOG" || true
  return 1
}

cmd_dev() {
  local with_monitor=0 arg
  for arg in "$@"; do
    case "$arg" in
      --monitor|-m) with_monitor=1 ;;
    esac
  done
  ensure_log_dir
  require_cmd curl
  sync_free_mode
  start_backend
  start_frontend
  title "全部启动完成"
  printf '  前端  %shttp://localhost:%s%s\n' "$C_GREEN" "$FRONTEND_PORT" "$C_RESET"
  printf '  后端  %shttp://127.0.0.1:%s/api/health%s\n' "$C_GREEN" "$BACKEND_PORT" "$C_RESET"
  printf '  停止  %s./run.sh stop%s   日志  %s./run.sh logs%s\n' "$C_YELLOW" "$C_RESET" "$C_YELLOW" "$C_RESET"
  if [[ "${FREE_MODE:-}" == "true" ]]; then
    printf '  模式  %s免费版（付费入口已隐藏，AI 分析不限次）%s\n' "$C_GREEN" "$C_RESET"
  fi
  if [[ "$with_monitor" -eq 1 ]]; then
    start_monitor_daemon
    title "实时日志流（Ctrl+C 只退出日志，前后端服务继续在后台运行）"
    touch "$BACKEND_LOG" "$FRONTEND_LOG" "$METRICS_LOG"
    tail -f "$BACKEND_LOG" "$FRONTEND_LOG" "$METRICS_LOG"
  else
    printf '  看板  %s./run.sh monitor%s  实时观测后台数据\n' "$C_YELLOW" "$C_RESET"
  fi
}

# ---------- 构建 ----------
cmd_build() {
  title "前端生产构建"
  if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
    setup_frontend
  fi
  cd "$FRONTEND_DIR"
  sync_free_mode
  NODE_ENV=development yarn build
  ok "构建产物: $FRONTEND_DIR/dist"
}

# ---------- 停止 / 状态 / 日志 ----------
cmd_stop() {
  title "停止服务"
  stop_one "后端" "$BACKEND_PID" "$BACKEND_PORT"
  stop_one "前端" "$FRONTEND_PID" "$FRONTEND_PORT"
  stop_monitor_daemon
}

cmd_status() {
  if pid_alive "$BACKEND_PID"; then
    ok "后端运行中  PID $(cat "$BACKEND_PID")  http://127.0.0.1:$BACKEND_PORT"
  else
    warn "后端未运行"
  fi
  if pid_alive "$FRONTEND_PID"; then
    ok "前端运行中  PID $(cat "$FRONTEND_PID")  http://localhost:$FRONTEND_PORT"
  else
    warn "前端未运行"
  fi
  if pid_alive "$MONITOR_PID"; then
    ok "观测采集器运行中  PID $(cat "$MONITOR_PID")  → $METRICS_LOG"
  fi
}

cmd_restart() {
  cmd_stop
  cmd_dev
}

cmd_logs() {
  ensure_log_dir
  log "实时日志（Ctrl+C 退出）"
  touch "$BACKEND_LOG" "$FRONTEND_LOG"
  tail -f "$BACKEND_LOG" "$FRONTEND_LOG"
}

cmd_metrics() {
  ensure_log_dir
  log "指标流水日志（Ctrl+C 退出）"
  touch "$METRICS_LOG"
  tail -f "$METRICS_LOG"
}

# 观测器 Python 源码：前台看板与后台采集共用同一份逻辑
monitor_python_source() {
  cat <<'PY'
import os
import sys
import json
import time
import datetime
import urllib.request
import urllib.error

BASE = os.environ.get("BACKEND_URL", "http://127.0.0.1:8000")
TOKEN = os.environ.get("ADMIN_TOKEN", "")
INTERVAL = max(1, int(os.environ.get("MONITOR_INTERVAL", "3")))
DAYS = max(1, int(os.environ.get("MONITOR_DAYS", "1")))
LOGF = os.environ.get("METRICS_LOG", "")
QUIET = os.environ.get("MONITOR_QUIET", "") in ("1", "true", "yes", "on")


def fetch(path):
    headers = {"X-Admin-Token": TOKEN} if TOKEN else {}
    req = urllib.request.Request(BASE + path, headers=headers)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def num(v):
    try:
        return f"{int(v):,}"
    except Exception:
        return str(v if v is not None else 0)


def row(label, value):
    return f"  {label:<11}{value}"


def main():
    while True:
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        health_ok = True
        try:
            fetch("/api/health")
        except Exception:
            health_ok = False

        dash, dash_err = {}, ""
        try:
            dash = fetch("/api/admin/dashboard?days=%d" % DAYS)
        except urllib.error.HTTPError as exc:
            dash_err = "HTTP %d：请检查 ADMIN_TOKEN 是否与 backend/.env 一致" % exc.code
        except Exception as exc:
            dash_err = "无法连接后端：%s" % exc

        refunds = []
        try:
            refunds = fetch("/api/admin/refunds").get("refunds", []) or []
        except Exception:
            pass

        out = [
            "=" * 70,
            "  Resume Lab 实时观测    %s    刷新 %ds    窗口 %d 天" % (stamp, INTERVAL, DAYS),
            "=" * 70,
            row("后端", ("正常" if health_ok else "离线") + "   " + BASE),
        ]

        if not dash:
            out.append(row("管理数据", dash_err or "暂无数据"))
        else:
            usage = dash.get("usage") or {}
            orders = dash.get("orders") or {}
            invoices = dash.get("invoices") or {}
            subs = dash.get("subscriptions") or []
            trend = dash.get("trend") or []

            out.append("-" * 70)
            out.append("  [AI 调用 / 成本]")
            out.append(row("调用", "总 %s   成功 %s" % (num(usage.get("calls")), num(usage.get("okCalls")))))
            out.append(row("Token", "输入 %s   输出 %s" % (num(usage.get("inputTokens")), num(usage.get("outputTokens")))))
            out.append(row("成本", "$%.4f" % float(usage.get("costUsd") or 0)))
            for m in (usage.get("byModel") or [])[:5]:
                out.append(row("  · %s/%s" % (str(m.get("model", "?"))[:18], str(m.get("tier", "?"))[:8]),
                               "调用 %s   $%.4f" % (num(m.get("calls")), float(m.get("cost_usd") or 0))))

            out.append("  [订单 / 收入]")
            out.append(row("订单", "已付 %s   待付 %s" % (num(orders.get("paid")), num(orders.get("pending")))))
            out.append(row("收入", "¥%.2f" % float(orders.get("revenueCny") or 0)))
            out.append(row("活跃用户", num(dash.get("activeUsers"))))
            out.append(row("退款", "%d 笔" % len(refunds)))

            out.append("  [订阅 / 发票]")
            out.append(row("有效订阅", "  ".join("%s:%s" % (s.get("plan_id"), s.get("n")) for s in subs) or "无"))
            out.append(row("发票", "  ".join("%s:%s" % (k, v) for k, v in sorted(invoices.items())) or "无"))

            if trend:
                out.append("  [每日趋势 · 最近 7 天]")
                for t in trend[-7:]:
                    out.append(row("  " + str(t.get("day")), "调用 %s   成本 $%.4f" % (num(t.get("calls")), float(t.get("cost_usd") or 0))))

        out.append("-" * 70)
        out.append("  Ctrl+C 退出    另开终端: ./run.sh logs（原始日志） / ./run.sh metrics（指标流）")
        if not QUIET:
            sys.stdout.write("\033[2J\033[H" + "\n".join(out) + "\n")
            sys.stdout.flush()

        if LOGF and dash:
            usage = dash.get("usage") or {}
            orders = dash.get("orders") or {}
            record = " | ".join([
                stamp,
                "backend=" + ("ok" if health_ok else "down"),
                "ai=%s/%s" % (usage.get("calls", 0), usage.get("okCalls", 0)),
                "cost=$%.4f" % float(usage.get("costUsd") or 0),
                "orders=%s revenue=%s" % (orders.get("paid", 0), orders.get("revenueCny", 0)),
                "active=%s" % dash.get("activeUsers", 0),
                "refunds=%d" % len(refunds),
            ])
            try:
                with open(LOGF, "a", encoding="utf-8") as fh:
                    fh.write(record + "\n")
            except OSError:
                pass

        time.sleep(INTERVAL)


try:
    main()
except KeyboardInterrupt:
    if not QUIET:
        print("\n已退出实时观测")
PY
}

# 后台采集器：静默轮询，只把指标摘要写入 metrics.log
start_monitor_daemon() {
  local interval="${1:-3}" days="${2:-1}" token
  ensure_log_dir
  if pid_alive "$MONITOR_PID"; then
    warn "后台观测采集器已在运行 (PID $(cat "$MONITOR_PID"))，跳过重复启动"
    return 0
  fi
  token="$(read_admin_token)"
  monitor_python_source | \
    MONITOR_QUIET=1 \
    BACKEND_URL="http://127.0.0.1:$BACKEND_PORT" \
    ADMIN_TOKEN="$token" \
    MONITOR_INTERVAL="$interval" \
    MONITOR_DAYS="$days" \
    METRICS_LOG="$METRICS_LOG" \
    python3 - >/dev/null 2>&1 &
  echo $! >"$MONITOR_PID"
  ok "后台观测采集器已启动 (PID $(cat "$MONITOR_PID")) → $METRICS_LOG"
}

stop_monitor_daemon() {
  if pid_alive "$MONITOR_PID"; then
    kill "$(cat "$MONITOR_PID")" 2>/dev/null || true
    ok "后台观测采集器已停止"
  fi
  rm -f "$MONITOR_PID"
}

cmd_monitor() {
  local interval="${1:-3}" days="${2:-1}"
  ensure_log_dir
  require_cmd curl
  require_cmd python3
  [[ "$interval" =~ ^[0-9]+$ ]] || { err "刷新间隔必须是正整数，如: ./run.sh monitor 5"; return 1; }
  [[ "$days" =~ ^[0-9]+$ ]] || { err "统计天数必须是正整数，如: ./run.sh monitor 3 7"; return 1; }

  sync_free_mode
  start_backend
  start_frontend

  local token
  token="$(read_admin_token)"
  if [[ -z "$token" ]]; then
    warn "未检测到 ADMIN_TOKEN，管理数据面板会返回 403；请检查 backend/.env"
  fi

  log "实时观测后台数据（Ctrl+C 退出）"
  monitor_python_source | \
    BACKEND_URL="http://127.0.0.1:$BACKEND_PORT" \
    ADMIN_TOKEN="$token" \
    MONITOR_INTERVAL="$interval" \
    MONITOR_DAYS="$days" \
    METRICS_LOG="$METRICS_LOG" \
    python3 -
}

cmd_clean() {
  title "清理本地产物"
  rm -rf "$VENV_DIR" "$FRONTEND_DIR/node_modules" "$FRONTEND_DIR/dist" "$LOG_DIR"
  find "$ROOT_DIR" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
  ok "已清理 venv / node_modules / dist / logs"
}

usage() {
  cat <<'EOF'
用法: ./run.sh <command>

  setup      安装前后端依赖
  dev        启动后端(8000) + 前端(5173)      [默认]
  backend    仅启动后端
  frontend   仅启动前端
  build      前端类型检查 + 生产构建
  stop       停止所有服务
  restart    重启所有服务
  status     查看运行状态
  logs       实时查看后端/前端日志
  monitor    实时观测后台数据看板（Ctrl+C 退出）
  metrics    实时查看指标流水日志（Ctrl+C 退出）
  clean      清理依赖与产物
  help       显示本帮助

  dev --monitor  一键启动前后端 + 后台采集指标 + 前台实时日志流（Ctrl+C 只退日志）
  monitor [秒] [天]  自动拉起服务并打开交互看板，例: ./run.sh monitor 5 7
EOF
}

main() {
  local cmd="${1:-dev}"
  case "$cmd" in
    setup)    ensure_log_dir; cmd_setup ;;
    dev)      shift; cmd_dev "$@" ;;
    backend)  ensure_log_dir; start_backend ;;
    frontend) ensure_log_dir; start_frontend ;;
    build)    cmd_build ;;
    stop)     cmd_stop ;;
    restart)  cmd_restart ;;
    status)   cmd_status ;;
    logs)     cmd_logs ;;
    monitor)  shift; cmd_monitor "$@" ;;
    metrics)  cmd_metrics ;;
    clean)    cmd_clean ;;
    help|-h|--help) usage ;;
    *)        err "未知命令: $cmd"; usage; exit 1 ;;
  esac
}

main "$@"
