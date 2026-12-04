#!/usr/bin/env bash
# ============================================================
# deploy-cloudflare.sh — 用 Cloudflare Tunnel 把 Free 版暴露到公网
#
# 原理：后端在部署模式下同时托管前端静态文件（SERVE_FRONTEND=true），
#       cloudflared 只需把公网流量转发到 127.0.0.1:8000 一个端口。
#
# 用法：
#   ./deploy-cloudflare.sh check              检查 cloudflared 与安全配置
#   ./deploy-cloudflare.sh quick              临时公网地址（无需 CF 账号，重启会变）
#   ./deploy-cloudflare.sh named <tunnel名>    固定域名（需先在 CF 控制台建好 Named Tunnel）
#   ./deploy-cloudflare.sh url                显示当前公网地址（写入 .logs/current-url.txt）
#   ./deploy-cloudflare.sh status             查看后端 / Tunnel 状态
#   ./deploy-cloudflare.sh stop               停止 Tunnel 与后端
#
# 公网安全默认值（可用环境变量覆盖 FREE_MODE_LIMIT）：
#   FREE_MODE=true          强制免费版（隐藏付费入口）
#   FREE_MODE_LIMIT=20      每身份 24h 最多 20 次分析；设 0 则不限次
#   AUTH_DEV_CODE=false     验证码不回显，必须配 SMTP 才能登录
#   TRUST_PROXY_HEADERS=true 经由 CF 反代后取真实 IP 做限流
# ============================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$ROOT/.logs"
TUNNEL_LOG="$LOG_DIR/cloudflared.log"
TUNNEL_PID="$LOG_DIR/cloudflared.pid"
CURRENT_URL_FILE="$LOG_DIR/current-url.txt"
BACKEND_PORT="${BACKEND_PORT:-8000}"

export FREE_MODE=true
export SERVE_FRONTEND=true
export AUTH_DEV_CODE=false
export TRUST_PROXY_HEADERS=true
export FREE_MODE_LIMIT="${FREE_MODE_LIMIT:-20}"

ok()   { printf '[OK]   %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*"; }
err()  { printf '[ERR]  %s\n' "$*" >&2; }
info() { printf '       %s\n' "$*"; }

pid_alive() { [[ -f "$1" ]] && kill -0 "$(cat "$1")" 2>/dev/null; }

require_cloudflared() {
  command -v cloudflared >/dev/null 2>&1 || {
    err "未找到 cloudflared，请先安装："
    info "macOS: brew install cloudflare/cloudflare/cloudflared"
    info "其他:  https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
    exit 1
  }
}

check_security() {
  local env="$ROOT/backend/.env"
  echo "--- 公网安全检查 ---"
  if grep -qE '^AUTH_DEV_CODE=true' "$env" 2>/dev/null; then
    warn "backend/.env 中 AUTH_DEV_CODE=true，但本脚本会强制覆盖为 false"
  fi
  if ! grep -qE '^SMTP_HOST=.+' "$env" 2>/dev/null; then
    warn "未配置 SMTP：验证码只会写进后端日志，外部用户无法收到登录验证码"
  fi
  if grep -qE '^ADMIN_TOKEN=.+' "$env" 2>/dev/null; then
    warn "已配置 ADMIN_TOKEN：请确认不会在公网暴露 /api/admin/* 管理接口"
  fi
  ok "FREE_MODE=true / FREE_MODE_LIMIT=$FREE_MODE_LIMIT / SERVE_FRONTEND=true"
}

prepare() {
  mkdir -p "$LOG_DIR"
  info "构建免费版前端..."
  (cd "$ROOT" && ./run.sh build >/dev/null)
  ok "前端已构建到 frontend/dist"
  info "启动后端（托管前端 + API）..."
  (cd "$ROOT" && ./run.sh backend)
}

wait_for_url() {
  local url=""
  for _ in {1..20}; do
    url="$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$TUNNEL_LOG" 2>/dev/null | head -1 || true)"
    [[ -n "$url" ]] && break
    sleep 1
  done
  if [[ -z "$url" ]]; then
    warn "暂未取到公网地址，请查看日志：$TUNNEL_LOG"
    tail -n 10 "$TUNNEL_LOG" 2>/dev/null || true
    return
  fi
  # 立刻落盘：即使健康检查还在同步，也能通过 ./deploy-cloudflare.sh url 查到当前地址
  printf '%s\n' "$url" >"$CURRENT_URL_FILE"
  ok "公网地址：$url"
  # 隧道刚建立时 Cloudflare 边缘还在同步路由，首个请求可能短暂 530；
  # 等到 /api/health 真正返回 200 再提示就绪。
  for _ in {1..20}; do
    # 本机代理对 *.trycloudflare.com 的 TLS 握手可能失败，健康检查走直连
    if curl -fsS --noproxy '*' --max-time 5 "$url/api/health" >/dev/null 2>&1; then
      ok "健康检查通过，隧道已就绪"
      return
    fi
    sleep 1
  done
  warn "隧道已分配地址但健康检查未通过（可能仍在同步）：$url"
}

cmd_url() {
  if [[ -f "$CURRENT_URL_FILE" ]]; then
    url="$(tr -d '\r\n' <"$CURRENT_URL_FILE")"
    if pid_alive "$TUNNEL_PID"; then
      ok "当前公网地址：$url"
    else
      warn "记录的地址已失效（Tunnel 未运行）：$url"
    fi
  else
    warn "暂无地址记录，请先运行 ./deploy-cloudflare.sh quick 或 named"
  fi
}

cmd_check() {
  check_security
  if command -v cloudflared >/dev/null 2>&1; then
    ok "cloudflared 已安装：$(cloudflared --version 2>/dev/null | head -1)"
  else
    warn "cloudflared 未安装（quick / named 命令会提示安装方法）"
  fi
}

cmd_quick() {
  require_cloudflared
  check_security
  prepare
  if pid_alive "$TUNNEL_PID"; then
    warn "Tunnel 已在运行 (PID $(cat "$TUNNEL_PID"))，跳过重复启动"
  else
    # 强制 http2：本机 QUIC/UDP 7844 常被限制，cloudflared 预检会失败并降级，
    # 期间首个请求会短暂 530；直接指定 http2 可跳过预检等待。
    nohup cloudflared tunnel --protocol http2 --url "http://127.0.0.1:$BACKEND_PORT" >"$TUNNEL_LOG" 2>&1 &
    echo $! >"$TUNNEL_PID"
    ok "Quick Tunnel 已启动 (PID $(cat "$TUNNEL_PID"))"
  fi
  info "等待 Cloudflare 分配公网地址..."
  wait_for_url
}

cmd_named() {
  local name="${1:-}"
  [[ -n "$name" ]] || { err "用法: ./deploy-cloudflare.sh named <tunnel名称>"; exit 1; }
  require_cloudflared
  check_security
  prepare
  if pid_alive "$TUNNEL_PID"; then
    warn "Tunnel 已在运行 (PID $(cat "$TUNNEL_PID"))，跳过重复启动"
  else
    nohup cloudflared tunnel run "$name" >"$TUNNEL_LOG" 2>&1 &
    echo $! >"$TUNNEL_PID"
    ok "Named Tunnel '$name' 已启动 (PID $(cat "$TUNNEL_PID"))"
  fi
  info "公网域名取决于 Cloudflare 控制台中该 Tunnel 的 Public Hostname 配置"
  info "实时日志：$TUNNEL_LOG"
}

cmd_status() {
  if pid_alive "$TUNNEL_PID"; then
    ok "Tunnel 运行中  PID $(cat "$TUNNEL_PID")  日志 $TUNNEL_LOG"
  else
    warn "Tunnel 未运行"
  fi
  (cd "$ROOT" && ./run.sh status)
}

cmd_stop() {
  if pid_alive "$TUNNEL_PID"; then
    kill "$(cat "$TUNNEL_PID")" 2>/dev/null || true
    sleep 1
    kill -9 "$(cat "$TUNNEL_PID")" 2>/dev/null || true
    ok "Tunnel 已停止"
  fi
  rm -f "$TUNNEL_PID" "$CURRENT_URL_FILE"
  (cd "$ROOT" && ./run.sh stop)
}

usage() {
  cat <<'EOF'
用法: ./deploy-cloudflare.sh <command>

  check              检查 cloudflared 与公网安全配置
  quick              临时公网地址（无需 CF 账号，地址每次重启会变）
  named <名称>        固定域名（需先在 CF 控制台建 Named Tunnel 并配 Public Hostname）
  url                显示当前公网地址（存于 .logs/current-url.txt）
  status             查看后端 / Tunnel 状态
  stop               停止 Tunnel 与后端

  默认安全参数：FREE_MODE=true, FREE_MODE_LIMIT=20, AUTH_DEV_CODE=false
  临时改限次：FREE_MODE_LIMIT=50 ./deploy-cloudflare.sh quick
EOF
}

case "${1:-}" in
  check)  cmd_check ;;
  quick)  cmd_quick ;;
  named)  shift; cmd_named "$@" ;;
  url)    cmd_url ;;
  status) cmd_status ;;
  stop)   cmd_stop ;;
  -h|--help|help) usage ;;
  *) err "未知命令: ${1:-}"; usage; exit 1 ;;
esac
