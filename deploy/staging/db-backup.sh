#!/usr/bin/env bash
# Backup database và file upload của staging (#63). enable-backup.sh cài file này vào
# /usr/local/bin/db-backup trên máy ảo, và db-backup.timer gọi nó mỗi ngày lúc 03:17 giờ Việt Nam.
#
#   db-backup                 tạo một bản backup, xoá các bản cũ hơn 14 ngày
#   db-backup check [file]    khôi phục thử một bản (mặc định bản mới nhất) vào database tạm rồi so
#                             số dòng từng bảng với database đang chạy, và so số file trong bản nén
#                             với volume đang chạy; không đụng dữ liệu thật
#   db-backup restore <file>  khôi phục thật: backup bản đang chạy trước, dừng backend, thay database
#                             và thay file upload bằng bản nén đi kèm
#
# Mỗi bản backup là một cặp cùng thời điểm: app-<giờ>.dump (pg_dump) và files-<giờ>.tar.gz (volume
# files mà backend gắn ở /data/files, #64). Database được dump trước, file nén sau: backend ghi file
# xong rồi mới commit dòng trỏ tới nó, nên file upload trong lúc backup không làm bản dump trỏ tới
# file thiếu. Chỉ file bị thay hay xoá đúng vài giây giữa hai bước mới có thể thiếu trong bản nén.
#
# pg_dump và pg_restore chạy trong container db, nên luôn cùng phiên bản với PostgreSQL đang chạy và
# không cần mật khẩu: container đã có sẵn POSTGRES_USER và POSTGRES_DB. File upload được đọc và ghi
# qua một container dùng một lần của image backend, nên vẫn chạy được khi backend đang dừng.
set -euo pipefail

# run-command chạy bằng root. Mọi việc làm dưới tên dath để file backup thuộc dath như thư mục app.
if [ "$(id -un)" != dath ]; then
  exec runuser -u dath -- "$0" "$@"
fi

DIR=/home/dath/backups
KEEP_DAYS=14
CHECK_DB=restore_check
umask 077
cd /home/dath/app

db() { docker compose exec -T db "$@"; }
files() { docker compose run --rm --no-deps -T backend "$@"; }

# Bản nén file upload đi cùng một bản dump: app-<giờ>.dump đi với files-<giờ>.tar.gz.
files_of() {
  local name
  name=$(basename "$1" .dump)
  echo "$(dirname "$1")/files-${name#app-}.tar.gz"
}

backup() {
  mkdir -p "$DIR"
  local file tmp=$DIR/.partial ftmp=$DIR/.partial-files
  file=$DIR/app-$(TZ=Asia/Ho_Chi_Minh date +%Y%m%d-%H%M%S).dump
  db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' >"$tmp" </dev/null
  # File phải đọc được mục lục thì mới được coi là một bản backup.
  db pg_restore --list <"$tmp" >/dev/null
  files tar -C /data/files -czf - . >"$ftmp" </dev/null
  # Bản nén phải đọc được trọn vẹn thì mới được giữ.
  readable "$ftmp"
  mv "$tmp" "$file"
  mv "$ftmp" "$(files_of "$file")"
  find "$DIR" \( -name 'app-*.dump' -o -name 'files-*.tar.gz' \) -mtime +"$KEEP_DAYS" -delete
  echo "Backup $file ($(size "$file")) và $(files_of "$file")" \
    "($(file_count_archive "$(files_of "$file")") file upload, $(size "$(files_of "$file")"))"
  LAST=$file
}

# Số dòng chính xác của từng bảng trong database $1, mỗi dòng "bảng số_dòng".
counts() {
  db sh -c 'psql -U "$POSTGRES_USER" -d "$1" -v ON_ERROR_STOP=1 -AtF " "' sh "$1" <<'SQL'
SELECT table_name,
       (xpath('/row/c/text()',
              query_to_xml(format('SELECT count(*) AS c FROM public.%I', table_name), false, true, '')))[1]
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY table_name;
SQL
}

size() { du -h "$1" | cut -f1 | tr -d ' '; }

readable() {
  if ! tar -tzf "$1" >/dev/null; then
    echo "Bản nén file upload hỏng, không đọc trọn được: $1" >&2
    exit 1
  fi
}

# Số file thường trong bản nén $1 và trong volume đang chạy.
file_count_archive() { tar -tvzf "$1" | grep -c '^-' || true; }
file_count_live() { files find /data/files -type f </dev/null | wc -l | tr -d ' '; }

check() {
  local file=${1:-} live archive
  if [ -z "$file" ]; then
    file=$(find "$DIR" -name 'app-*.dump' | sort | tail -1)
  fi
  if [ ! -f "$file" ]; then
    echo "Không có file backup để thử: ${file:-$DIR trống}" >&2
    exit 1
  fi
  live=$(db printenv POSTGRES_DB </dev/null)
  echo "Khôi phục thử $file vào database $CHECK_DB"
  db sh -c 'dropdb -U "$POSTGRES_USER" --if-exists "$1" && createdb -U "$POSTGRES_USER" "$1"' \
    sh "$CHECK_DB" </dev/null
  db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$1" --no-owner --exit-on-error' sh "$CHECK_DB" <"$file"
  counts "$live" >"$DIR/.counts-live"
  counts "$CHECK_DB" >"$DIR/.counts-restored"
  db sh -c 'dropdb -U "$POSTGRES_USER" "$1"' sh "$CHECK_DB" </dev/null
  if ! diff "$DIR/.counts-live" "$DIR/.counts-restored"; then
    echo "Số dòng ở trên khác database đang chạy (< đang chạy, > bản khôi phục)." \
      "Bình thường nếu bản backup cũ hơn những thay đổi gần nhất; thử lại với một bản vừa tạo." >&2
    exit 1
  fi
  awk '{ n++; s += $2 } END { printf "Khớp database đang chạy: %d bảng, %d dòng\n", n, s }' \
    "$DIR/.counts-restored"

  archive=$(files_of "$file")
  if [ ! -f "$archive" ]; then
    echo "Không có bản nén file upload đi kèm: $archive" >&2
    exit 1
  fi
  readable "$archive"
  local in_archive in_volume
  in_archive=$(file_count_archive "$archive")
  in_volume=$(file_count_live)
  if [ "$in_archive" != "$in_volume" ]; then
    echo "Bản nén có $in_archive file upload, volume đang chạy có $in_volume." \
      "Bình thường nếu bản backup cũ hơn những lần upload hay xoá gần nhất." >&2
    exit 1
  fi
  echo "Khớp volume file upload đang chạy: $in_archive file"
  echo RESTORE_CHECK_OK
}

restore() {
  local file=${1:-} live archive
  if [ ! -f "$file" ]; then
    echo "Cần đường dẫn một file backup có thật, ví dụ $DIR/app-20261108-031700.dump" >&2
    exit 1
  fi
  archive=$(files_of "$file")
  # Bản trước khi có phần file upload chỉ có .dump: khôi phục database, giữ nguyên file hiện có.
  if [ ! -f "$archive" ]; then
    echo "Không có $archive đi kèm: chỉ khôi phục database, file upload giữ nguyên." >&2
    archive=
  else
    readable "$archive"
  fi
  live=$(db printenv POSTGRES_DB </dev/null)
  echo "Backup database và file upload đang chạy trước khi thay"
  backup
  docker compose stop backend </dev/null
  # Backend phải chạy lại kể cả khi khôi phục lỗi giữa chừng; khi đó dữ liệu có thể dở dang.
  trap 'docker compose start backend </dev/null
    [ -n "${DONE:-}" ] || echo "Khôi phục lỗi, dữ liệu có thể dở dang. Quay về bản trước khi khôi phục: db-backup restore $LAST" >&2' EXIT
  db sh -c 'dropdb -U "$POSTGRES_USER" --force "$1" && createdb -U "$POSTGRES_USER" "$1"' \
    sh "$live" </dev/null
  db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$1" --no-owner --exit-on-error' sh "$live" <"$file"
  if [ -n "$archive" ]; then
    files sh -c 'find /data/files -mindepth 1 -delete && tar -C /data/files -xzf -' <"$archive"
  fi
  DONE=1
  echo "Đã khôi phục $file${archive:+ và $archive}"
  echo RESTORE_OK
}

case ${1:-backup} in
  backup) backup ;;
  check) check "${2:-}" ;;
  restore) restore "${2:-}" ;;
  *)
    echo "Dùng: db-backup [backup | check [file] | restore <file>]" >&2
    exit 2
    ;;
esac
