#!/usr/bin/env bash
# Deploy một commit lên staging (#13). Chạy ở gốc repo, trên máy đã az login vào subscription
# Azure for Students của nhóm:
#   bash deploy/staging/deploy.sh             bản origin/main mới nhất
#   bash deploy/staging/deploy.sh <commit>    một commit cụ thể, ví dụ để quay về bản trước
#
# Code đi qua az vm run-command, không qua SSH: cổng 22 chỉ mở cho một IP mà mạng nhà đổi IP
# liên tục, còn org tắt deploy key nên máy ảo không tự kéo code từ GitHub được.
set -euo pipefail

RESOURCE_GROUP=rg-dath261-group6-staging
VM=vm-staging
HOST=dath261-group6.indonesiacentral.cloudapp.azure.com
APP_URL=https://$HOST
# run-command lặng lẽ bỏ qua script cỡ 200 KB. 500 dòng base64 chỉ khoảng 33 KB.
LINES_PER_PART=500

cd "$(dirname "$0")/../.."
git fetch -q origin
rev=$(git rev-parse --verify "${1:-origin/main}^{commit}")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git archive --format=tar.gz -o "$work/app.tar.gz" "$rev"
sum=$(shasum -a 256 "$work/app.tar.gz" | cut -d' ' -f1)
openssl base64 -in "$work/app.tar.gz" | split -l "$LINES_PER_PART" - "$work/part."

run() {
  az vm run-command invoke -g "$RESOURCE_GROUP" -n "$VM" --command-id RunShellScript \
    --scripts "$1" --query 'value[0].message' -o tsv
}

parts=("$work"/part.*)
echo "Gửi ${rev:0:7} lên máy ảo, ${#parts[@]} phần"
run 'rm -rf /tmp/deploy && mkdir -p /tmp/deploy' >/dev/null
for part in "${parts[@]}"; do
  run "cat >> /tmp/deploy/app.b64 <<'EOF'
$(cat "$part")
EOF" >/dev/null
  printf .
done
echo

# Override và nginx-https.conf lấy từ bản checkout đang chạy script này, không lấy từ commit được
# deploy, để deploy lại một commit cũ vẫn giữ cấu hình máy chủ hiện tại.
echo "Dựng và khởi động lại trên máy ảo"
# run-command báo thành công kể cả khi script trên máy ảo lỗi, nên script tự in DEPLOY_OK ở cuối.
output=$(run "$(cat <<SCRIPT
set -eu
# nginx-https.conf cần chứng chỉ; thiếu thì frontend không lên, nên dừng trước khi đụng bản đang chạy.
if [ ! -f /etc/letsencrypt/live/$HOST/fullchain.pem ]; then
  echo 'Máy ảo chưa có chứng chỉ HTTPS, chạy deploy/staging/enable-https.sh trước. Staging vẫn chạy bản cũ'
  exit 1
fi
base64 -d /tmp/deploy/app.b64 > /tmp/deploy/app.tar.gz
echo '$sum  /tmp/deploy/app.tar.gz' | sha256sum -c --quiet
cd /home/dath
rm -rf app.new && mkdir app.new && tar -xzf /tmp/deploy/app.tar.gz -C app.new
cp app/.env app.new/.env
cat > app.new/docker-compose.override.yml <<'EOF'
$(cat deploy/staging/docker-compose.override.yml)
EOF
cat > app.new/nginx-https.conf <<'EOF'
$(cat deploy/staging/nginx-https.conf)
EOF
echo $rev > app.new/DEPLOYED_REV
chown -R dath:dath app.new
echo "=== \$(date -u) deploy $rev" >> deploy.log
# Dựng image trước khi đổi thư mục, để build hỏng thì bản đang chạy vẫn nguyên.
if ! (cd app.new && runuser -u dath -- docker compose -p app build >> /home/dath/deploy.log 2>&1 </dev/null); then
  tail -30 deploy.log
  echo 'Build hỏng, staging vẫn chạy bản cũ'
  exit 1
fi
rm -rf app.old && mv app app.old && mv app.new app
cd app
runuser -u dath -- docker compose up -d --remove-orphans >> /home/dath/deploy.log 2>&1 </dev/null
# Gọi qua HTTPS ngay trên máy ảo: cổng 80 giờ chỉ trả 301, curl coi đó là thành công.
curl -fsS --retry 30 --retry-delay 2 --retry-all-errors --resolve $HOST:443:127.0.0.1 https://$HOST/api/health
echo
runuser -u dath -- docker compose exec -T backend python -m app.seed </dev/null
runuser -u dath -- docker image prune -f > /dev/null </dev/null
echo DEPLOY_OK
SCRIPT
)")
echo "$output"
if ! grep -q '^DEPLOY_OK' <<<"$output"; then
  echo "Deploy dừng giữa chừng. Log đầy đủ ở /home/dath/deploy.log trên máy ảo." >&2
  exit 1
fi

echo "Kiểm tra từ ngoài: $APP_URL/api/health"
curl -fsS --retry 5 --retry-delay 3 --retry-all-errors "$APP_URL/api/health"
echo
