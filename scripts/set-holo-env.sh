#!/usr/bin/env bash
# 交互式写入 backend/.env 的 HOLO_DATABASE_URL（Hologres 只读数据源）。
# 密码不回显、自动 URL 编码；文件已被 .gitignore 忽略，不会提交。
set -euo pipefail

ENV_FILE="$(cd "$(dirname "$0")/.." && pwd)/backend/.env"

echo "配置 Hologres 连接（写入 ${ENV_FILE}，不会提交到 git）"
read -r -p "地址 Host（如 xxx.hologres.aliyuncs.com）: " HOST
read -r -p "端口 Port（默认 80）: " PORT
PORT="${PORT:-80}"
read -r -p "数据库名（默认 postgres）: " DBNAME
DBNAME="${DBNAME:-postgres}"
read -r -p "账号（只读账号）: " USER_
read -r -s -p "密码（输入不回显）: " PASS
echo

# URL 编码密码，避免 @ : / # 等特殊字符破坏连接串
ENC_PASS="$(printf '%s' "$PASS" | python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.stdin.read(), safe=""))')"

umask 077
{
  echo "# Hologres 只读数据源（由 scripts/set-holo-env.sh 生成，勿提交）"
  echo "HOLO_DATABASE_URL=postgresql+psycopg://${USER_}:${ENC_PASS}@${HOST}:${PORT}/${DBNAME}"
} > "${ENV_FILE}"
unset PASS ENC_PASS

echo "已写入 ${ENV_FILE}："
sed -E 's#(://[^:]+:)[^@]+@#\1******@#' "${ENV_FILE}"
