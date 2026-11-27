#!/usr/bin/env bash
# 一键安装（仅 Linux + systemd，比如飞牛/Ubuntu/Debian/TrueNAS SCALE）
# 用法：sudo bash install.sh [端口]
set -e

PORT="${1:-8899}"
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$(command -v python3 || true)"
SVC_USER="${SUDO_USER:-$(id -un)}"

if [ -z "$PY" ]; then
  echo "❌ 没找到 python3，请先装：apt install -y python3"
  exit 1
fi

echo "→ python3: $PY"
echo "→ 目录:     $DIR"
echo "→ 用户:     $SVC_USER"
echo "→ 端口:     $PORT"

# 先把脚本跑一遍，确认能起来（前台 3 秒）
echo "→ 自检中..."
timeout 3 "$PY" "$DIR/migu_proxy.py" "$PORT" &
TEST_PID=$!
sleep 1
if ! kill -0 $TEST_PID 2>/dev/null; then
  echo "❌ 脚本启动失败，检查 Migu-orig.m3u 是否和脚本在同一目录"
  exit 1
fi
wait $TEST_PID 2>/dev/null || true
echo "→ 自检通过"

cat > /etc/systemd/system/migu-proxy.service <<EOF
[Unit]
Description=Migu Live TV Relay
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SVC_USER
WorkingDirectory=$DIR
ExecStart=$PY $DIR/migu_proxy.py $PORT
Restart=always
RestartSec=5
MemoryMax=256M

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now migu-proxy.service >/dev/null
sleep 1

echo
echo "✅ 装好了"
systemctl is-active migu-proxy.service | sed 's/^/   状态: /'
IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
echo "   播放器里填: http://${IP:-你的NAS地址}:${PORT}/migu.m3u"
echo
echo "常用命令："
echo "   systemctl status migu-proxy"
echo "   systemctl restart migu-proxy"
echo "   journalctl -u migu-proxy -n 50"
echo "   systemctl disable --now migu-proxy   # 卸载"
