#!/bin/sh
# Chạy MỘT LẦN sau khi clone kho mã:   sh scripts/setup.sh
set -e

cd "$(dirname "$0")/.."

git config core.hooksPath .githooks
chmod +x .githooks/* 2>/dev/null || true

echo ""
echo "  ✓ Đã bật git hook của nhóm."
echo ""
echo "    Từ giờ máy bạn sẽ:"
echo "      · chặn push thẳng vào main"
echo "      · từ chối commit message sai quy ước"
echo ""
echo "    Đọc CONTRIBUTING.md trước khi commit đầu tiên."
echo ""
