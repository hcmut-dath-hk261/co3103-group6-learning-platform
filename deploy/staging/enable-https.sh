#!/usr/bin/env bash
# Lấy chứng chỉ Let's Encrypt cho staging, chạy một lần trước lần deploy đầu tiên có HTTPS (#63).
# Chạy ở gốc repo, trên máy đã az login:   bash deploy/staging/enable-https.sh
#
# Script mở cổng 443 trên NSG, cài certbot trên máy ảo rồi lấy chứng chỉ ở chế độ standalone:
# certbot tạm dừng container frontend để tự nghe cổng 80, xong thì bật lại. Staging gián đoạn
# chừng nửa phút, mỗi lần một ở bước lấy chứng chỉ và ở bước thử gia hạn. Chạy lại khi đã có
# chứng chỉ thì không lấy lại.
set -euo pipefail

RESOURCE_GROUP=rg-dath261-group6-staging
VM=vm-staging
NSG=vm-stagingNSG
HOST=dath261-group6.indonesiacentral.cloudapp.azure.com

if az network nsg rule show -g "$RESOURCE_GROUP" --nsg-name "$NSG" -n allow-https -o none 2>/dev/null; then
  echo "NSG đã có rule allow-https"
else
  echo "Mở cổng 443 trên NSG"
  az network nsg rule create -g "$RESOURCE_GROUP" --nsg-name "$NSG" -n allow-https \
    --priority 1020 --protocol Tcp --destination-port-ranges 443 \
    --source-address-prefixes Internet --access Allow -o none
fi

echo "Lấy chứng chỉ trên máy ảo"
# run-command báo thành công kể cả khi script lỗi, nên script tự in HTTPS_CERT_OK ở cuối.
output=$(az vm run-command invoke -g "$RESOURCE_GROUP" -n "$VM" --command-id RunShellScript \
  --query 'value[0].message' -o tsv --scripts "$(cat <<SCRIPT
set -eu
# || true: trên máy mới dựng lại chưa có app để dừng, certbot vẫn phải chạy tiếp.
# Hook bắt đầu bằng sh: certbot đòi từ đầu tiên của hook là một chương trình trong PATH, mà cd
# chỉ là lệnh có sẵn của shell.
start='sh -c "cd /home/dath/app && runuser -u dath -- docker compose start frontend </dev/null || true"'
stop='sh -c "cd /home/dath/app && runuser -u dath -- docker compose stop frontend </dev/null || true"'
if [ -f /etc/letsencrypt/live/$HOST/fullchain.pem ]; then
  echo 'Đã có chứng chỉ, không lấy lại'
else
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q >/dev/null
  apt-get install -yq -o DPkg::Lock::Timeout=300 certbot >/dev/null
  # Lỗi giữa chừng thì frontend vẫn phải chạy lại.
  trap "\$start" EXIT
  # Hai hook được certbot ghi vào /etc/letsencrypt/renewal, nên certbot.timer gia hạn cũng
  # dừng rồi bật lại frontend như lần này.
  certbot certonly --standalone --non-interactive --agree-tos --register-unsafely-without-email \
    -d $HOST --pre-hook "\$stop" --post-hook "\$start"
  certbot renew --dry-run --cert-name $HOST
fi
systemctl is-enabled certbot.timer
certbot certificates --cert-name $HOST 2>/dev/null | grep -E 'Domains|Expiry'
echo HTTPS_CERT_OK
SCRIPT
)")
echo "$output"
if ! grep -q '^HTTPS_CERT_OK' <<<"$output"; then
  echo "Chưa lấy được chứng chỉ. Staging vẫn chạy HTTP như cũ." >&2
  exit 1
fi
echo "Xong. Giờ chạy bash deploy/staging/deploy.sh để bật HTTPS."
