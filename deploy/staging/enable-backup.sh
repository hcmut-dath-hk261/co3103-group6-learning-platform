#!/usr/bin/env bash
# Cài backup hằng ngày cho staging (#63): database và volume file upload. Tạo ngay một bản và
# khôi phục thử bản đó.
# Chạy ở gốc repo, trên máy đã az login:   bash deploy/staging/enable-backup.sh
#
# Script chép db-backup.sh lên máy ảo thành /usr/local/bin/db-backup và cài systemd timer
# db-backup.timer chạy nó mỗi ngày lúc 03:17 giờ Việt Nam. Chạy lại sau khi sửa db-backup.sh để
# cập nhật bản trên máy ảo; mỗi lần chạy tạo thêm một bản backup. Staging không bị gián đoạn.
set -euo pipefail

RESOURCE_GROUP=rg-dath261-group6-staging
VM=vm-staging

cd "$(dirname "$0")/../.."

echo "Cài backup trên máy ảo, tạo một bản rồi khôi phục thử"
# run-command báo thành công kể cả khi script lỗi, nên script tự in BACKUP_OK ở cuối.
output=$(az vm run-command invoke -g "$RESOURCE_GROUP" -n "$VM" --command-id RunShellScript \
  --query 'value[0].message' -o tsv --scripts "$(cat <<SCRIPT
set -eu
cat > /usr/local/bin/db-backup <<'EOF'
$(cat deploy/staging/db-backup.sh)
EOF
chmod 755 /usr/local/bin/db-backup
cat > /etc/systemd/system/db-backup.service <<'EOF'
[Unit]
Description=Backup database và file upload của staging (#63)
After=docker.service

[Service]
Type=oneshot
User=dath
ExecStart=/usr/local/bin/db-backup
EOF
cat > /etc/systemd/system/db-backup.timer <<'EOF'
[Unit]
Description=Backup database staging mỗi ngày

[Timer]
OnCalendar=*-*-* 03:17:00 Asia/Ho_Chi_Minh
# Máy tắt đúng giờ chạy thì chạy bù ngay khi máy lên lại.
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now db-backup.timer
# Type=oneshot: lệnh này chờ bản backup xong mới trả về.
if ! systemctl start db-backup.service; then
  journalctl -u db-backup.service -n 20 --no-pager -o cat
  exit 1
fi
ls -lh /home/dath/backups
db-backup check
systemctl list-timers db-backup.timer --no-pager | head -2
echo BACKUP_OK
SCRIPT
)")
echo "$output"
if ! grep -q '^BACKUP_OK' <<<"$output"; then
  echo "Chưa cài xong backup hoặc khôi phục thử chưa khớp. Dữ liệu staging không bị đụng tới." >&2
  exit 1
fi
