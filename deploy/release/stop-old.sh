#!/usr/bin/env bash
set -euo pipefail
# 仅关闭用户明确指定的systemd服务，绝不按端口批量杀进程。
OLD_SERVICE="${1:?用法: sudo bash stop-old.sh 旧服务名.service}"
[[ "$OLD_SERVICE" =~ ^[a-zA-Z0-9_.@-]+\.service$ ]] || { echo "服务名无效"; exit 1; }
case "$OLD_SERVICE" in docker.service|containerd.service|mysql.service|mysqld.service|mariadb.service|ssh.service|sshd.service|nginx.service) echo "拒绝关闭公共基础服务"; exit 1;; esac
curl --fail --silent http://127.0.0.1:8080/health | grep -q '"ok"'
systemctl cat "$OLD_SERVICE"
mkdir -p /var/backups/party-building
systemctl cat "$OLD_SERVICE" > "/var/backups/party-building/${OLD_SERVICE}.$(date +%Y%m%d%H%M%S).txt"
systemctl disable --now "$OLD_SERVICE"
echo "旧服务已停止；恢复命令: sudo systemctl enable --now $OLD_SERVICE"
