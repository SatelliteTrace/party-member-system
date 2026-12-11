#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
docker compose version >/dev/null
if [[ ! -f .env ]]; then
  cp deploy/release/env.example .env
  chmod 600 .env
  echo "已创建.env。先编辑密码、密钥和访问地址，再重新运行本脚本。"
  exit 1
fi
if grep -q 'replace-with-' .env; then
  echo "请先替换.env里的示例密码和SECRET_KEY。"
  exit 1
fi
docker compose --env-file .env -f deploy/release/compose.yaml --project-directory . config --quiet
docker compose --env-file .env -f deploy/release/compose.yaml --project-directory . up -d --build --wait --wait-timeout 300
echo "新版已启动，默认 http://服务器IP:8080。先验收和迁移旧数据，再切换旧服务。"
